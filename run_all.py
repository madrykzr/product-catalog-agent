"""Tests, kit checks, eval and demos in one go. Everything is logged to docs/."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "docs" / "run_log.txt"
STEPS = [
    ("Offline tests", ["-m", "pytest", "-q", "-p", "no:cacheprovider"]),
    ("Kit checks", ["verify_catalog.py"]),
    ("Eval before and after", ["eval_search.py"]),
    ("Demos with Gemini", ["run_demos.py"]),
]

LOG.parent.mkdir(exist_ok=True)
env = {**os.environ, "PYTHONUTF8": "1"}
results = []
with LOG.open("w", encoding="utf-8") as log:
    for name, args in STEPS:
        header = f"\n######## {name}\n"
        print(header, flush=True)
        log.write(header)
        process = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace")
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
        results.append(f"{name}: {'OK' if process.wait() == 0 else 'FAILED'}")
    # Record the exact versions used, for reproducing the results later.
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"],
                            capture_output=True, text=True)
    (ROOT / "docs" / "pip_freeze.txt").write_text(freeze.stdout, encoding="utf-8")
    summary = "\n######## Summary\n" + "\n".join(results) + "\n"
    print(summary)
    log.write(summary)
