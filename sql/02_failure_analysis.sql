-- Failure analysis queries. Each block starts with "-- name:".
-- AVG of a 0/1 column is the share of 1s, so AVG * 100 is a percentage.
-- Always read the rate together with total_readings: a rate from a
-- small group is not reliable.

-- name: overall
-- How many readings are there, and how many are failures?
SELECT COUNT(*)                             AS total_readings,
       SUM(machine_failure)                 AS failures,
       ROUND(100 * AVG(machine_failure), 2) AS failure_rate_pct
FROM readings;

-- name: by_machine_type
-- Does the failure rate differ between L, M and H?
SELECT machine_type,
       COUNT(*)                             AS total_readings,
       SUM(machine_failure)                 AS failures,
       ROUND(100 * AVG(machine_failure), 2) AS failure_rate_pct
FROM readings
GROUP BY machine_type
ORDER BY failure_rate_pct DESC;

-- name: by_tool_wear
-- Do older tools fail more? FLOOR groups the wear into 50-minute bands.
SELECT FLOOR(tool_wear_min / 50) * 50       AS wear_from_min,
       FLOOR(tool_wear_min / 50) * 50 + 49  AS wear_to_min,
       COUNT(*)                             AS total_readings,
       SUM(machine_failure)                 AS failures,
       ROUND(100 * AVG(machine_failure), 2) AS failure_rate_pct
FROM readings
GROUP BY wear_from_min, wear_to_min
ORDER BY wear_from_min;

-- name: by_torque
-- Is low or high torque riskier? Bands are 10 Nm wide
-- (from 20 means 20 up to, but not including, 30).
SELECT FLOOR(torque_nm / 10) * 10           AS torque_from_nm,
       COUNT(*)                             AS total_readings,
       SUM(machine_failure)                 AS failures,
       ROUND(100 * AVG(machine_failure), 2) AS failure_rate_pct
FROM readings
GROUP BY torque_from_nm
ORDER BY torque_from_nm;

-- name: by_speed
-- Is slow or fast running riskier? Bands are 250 rpm wide.
SELECT FLOOR(speed_rpm / 250) * 250         AS speed_from_rpm,
       COUNT(*)                             AS total_readings,
       SUM(machine_failure)                 AS failures,
       ROUND(100 * AVG(machine_failure), 2) AS failure_rate_pct
FROM readings
GROUP BY speed_from_rpm
ORDER BY speed_from_rpm;

-- name: by_temperature_gap
-- A small gap between process and air temperature means heat escapes
-- slowly. Bands are 1 kelvin wide.
SELECT FLOOR(process_temp_k - air_temp_k)   AS temp_gap_from_k,
       COUNT(*)                             AS total_readings,
       SUM(machine_failure)                 AS failures,
       ROUND(100 * AVG(machine_failure), 2) AS failure_rate_pct
FROM readings
GROUP BY temp_gap_from_k
ORDER BY temp_gap_from_k;

-- name: type_and_wear
-- Two conditions together: which type is riskiest once a tool is worn?
-- 200 minutes is our own cut-off, chosen for this report.
SELECT machine_type,
       CASE WHEN tool_wear_min >= 200 THEN 'worn (200+ min)'
            ELSE 'under 200 min' END        AS tool_state,
       COUNT(*)                             AS total_readings,
       SUM(machine_failure)                 AS failures,
       ROUND(100 * AVG(machine_failure), 2) AS failure_rate_pct
FROM readings
GROUP BY machine_type, tool_state
ORDER BY machine_type, tool_state;

-- name: failure_reasons
-- What causes the failures? One failure can have more than one reason,
-- so these numbers can add up to more than the number of failures.
SELECT SUM(f.twf) AS tool_wear,
       SUM(f.hdf) AS heat,
       SUM(f.pwf) AS power,
       SUM(f.osf) AS overstrain,
       SUM(f.rnf) AS random_failure
FROM readings r
JOIN failure_modes f ON f.udi = r.udi
WHERE r.machine_failure = 1;

-- name: label_check
-- Data quality: rows where the outcome and the reasons disagree.
SELECT COALESCE(SUM(r.machine_failure = 1
           AND f.twf + f.hdf + f.pwf + f.osf + f.rnf = 0), 0) AS failed_without_reason,
       COALESCE(SUM(r.machine_failure = 0
           AND f.twf + f.hdf + f.pwf + f.osf + f.rnf > 0), 0) AS reason_without_failure
FROM readings r
JOIN failure_modes f ON f.udi = r.udi;
