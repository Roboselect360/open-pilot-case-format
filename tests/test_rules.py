"""Changes one thing at a time in a valid file and checks the answer. Python standard library only: python tests/test_rules.py"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import validate  # noqa: E402
from test_examples import matches, verdict  # noqa: E402


BOTH = {
    "refuse_as_public_and_to_compare": {"run", "public", "compare"},
    "refuse_to_publish_or_compare": {"publish", "compare"},
}


def answers(expect, found):
    return verdict(found) == BOTH[expect] if expect in BOTH else matches(expect, found)


def changed(change):
    case = json.loads((ROOT / "examples" / "valid" / change["base"]).read_text(encoding="utf-8"))
    node = case
    for key in change["path"][:-1]:
        node = node[key]
    if "value" in change:
        node[change["path"][-1]] = change["value"]
    else:
        del node[change["path"][-1]]
    return case


def main():
    changes = json.loads((ROOT / "tests" / "changes.json").read_text(encoding="utf-8"))
    wrong = 0
    for change in changes:
        found = validate.check(changed(change))
        told = [problem for problems in found.values() for problem in problems]
        if not answers(change["expect"], found) or change["says"] and not any(change["says"] in x for x in told):
            wrong += 1
            print(f"FAIL  {json.dumps(change)}: found {found}")
    print(f"{len(changes)} changes, {wrong} failure(s)")
    return 1 if wrong or not changes else 0


if __name__ == "__main__":
    sys.exit(main())
