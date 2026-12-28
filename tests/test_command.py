"""Runs validate.py as a command, on sound and hostile files. Python standard library only: python tests/test_command.py"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FULL = (ROOT / "examples" / "valid" / "fictional_case.json").read_text(encoding="utf-8")
PUBLIC = (ROOT / "examples" / "valid" / "fictional_case_public.json").read_text(encoding="utf-8")


def edit(text, old, new):
    if old not in text:
        raise SystemExit(f"the example no longer holds {old!r}")
    return text.replace(old, new, 1)


def with_name(name):
    return json.dumps({**json.loads(FULL), "name": name})


CASES = [
    ("full file", FULL, [], 0, "can run"),
    ("full file, to publish", FULL, ["--publish"], 0, "do not publish it as it is"),
    ("full file, what to remove", FULL, ["--publish"], 0, "TO REMOVE  robot_payload_kg"),
    ("public file", PUBLIC, [], 0, "sound public file"),
    ("public file, to publish", PUBLIC, ["--publish"], 1, "--publish needs the file with its values"),
    ("licensed value in the name", with_name("arm of 5 kg"), ["--publish"], 1, "name: repeats a value"),
    ("licensed value in the name, not to publish", with_name("arm of 5 kg"), [], 0, "can run"),
    ("measured value equal to the referenced one", edit(FULL, '"value": 135', '"value": 150'), ["--publish"], 0, "READ  "),
    ("variant on a hidden field", edit(PUBLIC, '"recharge_min": 5', '"robot_payload_kg": 6'), [], 0, "READ  variant"),
    ("key written twice", edit(FULL, '"revision": 1', '"revision": 2, "revision": 1'), [], 1, "written twice"),
    ("NaN", edit(FULL, '"revision": 1', '"revision": NaN'), [], 1, "not a JSON number"),
    ("another version", edit(FULL, '"1.0"', '"9.9"'), [], 1, "this validator knows"),
    ("not an object", "[]", [], 1, "not a JSON object"),
    ("empty", "", [], 2, "Cannot read"),
    ("deep nesting", edit(FULL, '"revision": 1', '"revision": ' + "[" * 900 + "]" * 900), [], None, ""),
    ("very deep nesting", "[" * 200000, [], 2, "Cannot read"),
    ("huge whole number", edit(FULL, '"value": 30', '"value": ' + "9" * 400), [], 1, "cart_capacity"),
    ("huge figures in a text", with_name("9" * 5000 + ":00 " + "9" * 400 + "/3"), ["--publish"], 0, "can run"),
    ("other alphabet", edit(FULL, '"run": "base case"', '"run": "\u591c\u73ed"'), [], 0, "NO COMPARISON"),
    ("terminal codes", json.dumps({**json.loads(FULL), "\x1b[2J": 1}), [], 1, "\\x1b[2J"),
    ("too large", " " * 2_000_001, [], 2, "larger than"),
]


def main():
    wrong = 0
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "case.json"
        for name, text, options, code, says in CASES:
            path.write_text(text, encoding="utf-8")
            command = [sys.executable, str(ROOT / "validate.py"), *options, str(path)]
            done = subprocess.run(command, capture_output=True, timeout=60)
            out = done.stdout.decode("utf-8", "replace")
            expected = done.returncode == code if code is not None else done.returncode in (1, 2)
            if not expected or says not in out or done.stderr or "\x1b" in out:
                wrong += 1
                print(f"FAIL  {name}: code {done.returncode}, {out[-300:]!r} {done.stderr[-300:]!r}")
    print(f"{len(CASES)} commands, {wrong} failure(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
