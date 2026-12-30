"""Score the extractor. Run from backend: python -m evals.run_eval [limit]"""
import json
import logging
import os
import sys
import time
from datetime import date
from pathlib import Path

from app.extraction import MODEL, PROMPT_VERSION, extract, missing_fields

FIELDS = ["intent", "dates", "start", "end", "people", "budget", "missing"]
SENT_ON = date(2026, 12, 30)
HERE = Path(__file__).parent


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("extraction").setLevel(logging.INFO)
    lines = (HERE / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    cases = [json.loads(line) for line in lines if line.strip()]
    if len(sys.argv) > 1:
        cases = cases[: int(sys.argv[1])]
    delay = float(os.getenv("EVAL_DELAY_SECONDS", "7"))

    correct = dict.fromkeys(FIELDS, 0)
    failures, errors, exact = [], 0, 0
    for case in cases:
        try:
            enquiry = extract(case["message"], SENT_ON)
            got = enquiry.model_dump() | {"missing": missing_fields(enquiry)}
        except Exception as error:  # count it and carry on with the other cases
            errors += 1
            failures.append({"id": case["id"], "error": str(error)[:200]})
            got = {}
        wrong = {
            f: {"expected": case["expected"][f], "got": got.get(f)}
            for f in FIELDS
            if f not in got or got[f] != case["expected"][f]
        }
        for f in FIELDS:
            correct[f] += f not in wrong
        exact += not wrong
        if wrong and got:
            failures.append({"id": case["id"], "wrong": wrong})
        time.sleep(delay)

    report = {
        "model": MODEL,
        "prompt_version": PROMPT_VERSION,
        "cases": len(cases),
        "errors": errors,
        "exact_match": exact,
        "correct_per_field": correct,
        "failures": failures,
    }
    out = HERE / f"report_{PROMPT_VERSION}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"{exact}/{len(cases)} exact, {errors} errors")
    print(correct)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
