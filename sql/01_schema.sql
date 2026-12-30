-- Table 1: what a sensor or operator can see, plus the final outcome.
CREATE TABLE IF NOT EXISTS readings (
    udi               INT PRIMARY KEY,           -- unique row number
    product_id        VARCHAR(20) NOT NULL,
    machine_type      CHAR(1) NOT NULL,          -- product quality: L, M or H
    air_temp_k        DECIMAL(6,2) NOT NULL,     -- kelvin
    process_temp_k    DECIMAL(6,2) NOT NULL,     -- kelvin
    speed_rpm         INT NOT NULL,
    torque_nm         DECIMAL(6,2) NOT NULL,
    tool_wear_min     INT NOT NULL,
    machine_failure   TINYINT NOT NULL,          -- 1 = failed, 0 = did not fail
    INDEX idx_type (machine_type)
);

-- Table 2: the reason for a failure. Kept apart on purpose.
-- These columns are only known AFTER a failure, so the prediction model
-- in Step 2 must never use them as inputs.
CREATE TABLE IF NOT EXISTS failure_modes (
    udi  INT PRIMARY KEY,
    twf  TINYINT NOT NULL,   -- tool wear failure
    hdf  TINYINT NOT NULL,   -- heat dissipation failure
    pwf  TINYINT NOT NULL,   -- power failure
    osf  TINYINT NOT NULL,   -- overstrain failure
    rnf  TINYINT NOT NULL,   -- random failure
    FOREIGN KEY (udi) REFERENCES readings (udi)
);
