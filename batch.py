"""Ask the agent every question in questions.txt and print one line per run: trace id, empty search, runbook read, answer."""
import re
import subprocess
import sys
from pathlib import Path

QUESTIONS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "questions.txt"


def run(question: str) -> tuple[str, bool, bool, str]:
    out = subprocess.run([sys.executable, "agent.py", question], capture_output=True, text=True, check=False).stdout
    lines = out.splitlines()
    trace_id = next((l.split()[-1] for l in lines if l.startswith("trace id:")), "-")
    empty = any(re.match(r"tool: search_runbooks\(.*\) -> 0 chars$", l) for l in lines)
    read = any(re.match(r"tool: read_runbook\(.*\) -> [1-9]\d* chars$", l) for l in lines)
    answer = " ".join(l for l in lines if not l.startswith(("trace id:", "tool: ")))
    return trace_id, empty, read, answer


def main() -> None:
    for n, question in enumerate(QUESTIONS.read_text().splitlines(), 1):
        trace_id, empty, read, answer = run(question)
        print(f"{n}\t{trace_id}\tempty={int(empty)}\tread={int(read)}\t{answer[:90]}", flush=True)


if __name__ == "__main__":
    main()
