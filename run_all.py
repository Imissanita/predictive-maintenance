"""Run the whole project in order:  python run_all.py"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for script in ("load_data.py", "run_analysis.py", "train_model.py", "compare_schedules.py"):
    print(f"\n########## {script} ##########", flush=True)
    if subprocess.run([sys.executable, str(ROOT / "src" / script)]).returncode:
        sys.exit(f"\nStopped: {script} had an error. Read the message above.")
print("\nAll done. Open the dashboard with:  python -m streamlit run app.py")
