"""Runs the validator on every example file. Python standard library only: python tests/test_examples.py"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import validate  # noqa: E402

EXPECTED = {
    "run": set(),
    "refuse_to_compare": {"compare"},
    "refuse_to_publish": {"publish"},
    "accept_as_public": {"run"},
    "refuse_as_public": {"run", "public"},
}


def verdict(found):
    return {step for step, problems in found.items() if problems}


def matches(expect, found):
    if expect == "refuse":
        return bool(found["file"] or found["run"]) and not found["public"]
    return verdict(found) == EXPECTED[expect]


def main():
    index = json.loads((ROOT / "examples" / "index.json").read_text(encoding="utf-8"))
    listed = {item["file"] for item in index["files"]}
    present = {
        path.relative_to(ROOT / "examples").as_posix()
        for folder in ("valid", "refused")
        for path in (ROOT / "examples" / folder).glob("*.json")
    }
    wrong = sorted(listed ^ present)
    for item in index["files"]:
        case = json.loads((ROOT / "examples" / item["file"]).read_text(encoding="utf-8"))
        found = validate.check(case)
        if not matches(item["expect"], found):
            wrong.append(f"{item['file']}: expected {item['expect']}, found {found}")
    for line in wrong:
        print(f"FAIL  {line}")
    print(f"{len(listed)} files, {len(wrong)} failure(s)")
    return 1 if wrong or not listed else 0


if __name__ == "__main__":
    sys.exit(main())
