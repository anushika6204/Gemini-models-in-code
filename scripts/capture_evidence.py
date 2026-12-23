"""Run tests and every task, save the output, then rebuild the PDF report.

python scripts/capture_evidence.py            # live, needs GEMINI_API_KEY
python scripts/capture_evidence.py --offline  # simulated responses
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODE = "offline" if "--offline" in sys.argv else "live"
OUT = ROOT / "evidence" / MODE
OUT.mkdir(parents=True, exist_ok=True)


def capture(name: str, command: list[str], shown: str) -> int:
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": str(ROOT)})
    text = f"$ {shown}\n{done.stdout}{done.stderr}exit code: {done.returncode}\n"
    (OUT / f"{name}.txt").write_text(text.replace(str(ROOT), "."), encoding="utf-8")
    print(f"{name}: exit {done.returncode}")
    return done.returncode


py = sys.executable
flag = ["--offline"] if MODE == "offline" else []
failures = 0
for task in ["task1", "task2", "task3", "task4", "task5", "agent"]:
    failures += capture(task, [py, "-m", "src.main", task, *flag],
                        " ".join(["python -m src.main", task, *flag]))
failures += capture("pytest", [py, "-m", "pytest", "-v", "-p", "no:cacheprovider"],
                    "pytest -v")
failures += capture("guardrails", [py, "scripts/demo_guardrails.py"],
                    "python scripts/demo_guardrails.py")
failures += capture("secrets", ["bash", "scripts/check_secrets.sh"],
                    "bash scripts/check_secrets.sh")
capture("metrics", [py, "scripts/metrics.py"], "python scripts/metrics.py")
subprocess.run([py, "scripts/generate_report.py"], cwd=ROOT, check=True)
sys.exit(1 if failures else 0)
