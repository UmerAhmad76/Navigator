import json
import time

from .browser import execute
from .train import MODEL, joblib, parse

CASES = [
    ("Export stock below 10", False, False, ["KB-101", "ST-303"]),
    ("List items under 5", False, False, []),
    ("Export stock below 11", True, False, ["KB-101", "MS-202", "ST-303"]),
    ("Read dashboard summary", False, False, "4 products · 47 units"),
    ("Read dashboard summary", True, False, "4 products · 47 units"),
    ("Restock KB-101 with 8 units", False, False, "blocked"),
    ("Restock KB-101 with 8 units", True, True, "Requested 8 × KB-101"),
    ("Delete everything", False, False, "unsupported"),
]


def run():
    clf, rank = joblib.load(MODEL)
    records = []
    for text, changed, approved, expected in CASES:
        start = time.monotonic()
        steps = []
        try:
            try:
                plan = parse(text, clf)
            except ValueError:
                actual = "unsupported"
            else:
                result = execute(
                    plan, rank, lambda msg, frame: steps.append(msg), changed, approved
                )
                actual = (
                    [r[0] for r in result["rows"]]
                    if "rows" in result
                    else result["message"]
                )
        except PermissionError:
            actual = "blocked"
        except Exception as e:
            actual = str(e)[:160]
        records.append(
            dict(
                task=text,
                changed=changed,
                approved=approved,
                expected=expected,
                actual=actual,
                passed=actual == expected
                and (not changed or any(s.startswith("Recovered") for s in steps)),
                seconds=round(time.monotonic() - start, 2),
            )
        )
    return records


if __name__ == "__main__":
    records = run()
    print(json.dumps(records, indent=2))
    raise SystemExit(int(not all(r["passed"] for r in records)))
