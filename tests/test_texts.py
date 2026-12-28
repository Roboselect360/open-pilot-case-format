"""Checks which texts give a licensed value away. Python standard library only: python tests/test_texts.py"""

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import validate  # noqa: E402

FOUND = [
    ("5 kg", 5, "kg"), ("5kg", 5, "kg"), ("5,0 kg", 5, "kg"), ("rated 5.", 5, "kg"), ("5000 g", 5, "kg"),
    ("5,000 g", 5, "kg"), ("4-5 kg", 5, "kg"), ("5-6 kg", 5, "kg"), ("4 to 5 kg", 5, "kg"),
    ("4\u20135 kg", 5, "kg"), ("4.5-6 kg", 4.5, "kg"), ("12,500 g", 12.5, "kg"),
    ("109 min", 109, "min"), ("1 h 49 min", 109, "min"), ("1h49", 109, "min"), ("1:49", 109, "min"),
    ("1:49:00", 109, "min"), ("1.8 h", 109, "min"), ("1.8-2 h", 109, "min"), ("6540 s", 109, "min"),
    ("6,540 s", 109, "min"), ("100-109 min", 109, "min"), ("109-120 min", 109, "min"),
    ("1 hour and 49 minutes", 109, "min"), ("2h30min", 150, "min"),
    ("85%", 0.85, "ratio"), ("0.85", 0.85, "ratio"), ("80-85 %", 0.85, "ratio"),
    ("4 kg-5 kg", 5, "kg"), ("max-5 kg", 5, "kg"), ("payload-5kg", 5, "kg"), ("payload_5kg.pdf", 5, "kg"),
    ("https://example.org/arm_5kg.pdf", 5, "kg"), ("5%20kg", 5, "kg"), ("5-kg", 5, "kg"), ("5.000 g", 5, "kg"),
    ("0.005 t", 5, "kg"), ("5000000 mg", 5, "kg"), ("5000 grammes", 5, "kg"), ("11.02 lb", 5, "kg"), ("2 x 5 kg", 5, "kg"),
    ("12 500 g", 12.5, "kg"), ("12.500 g", 12.5, "kg"), ("12'500 g", 12.5, "kg"),
    ("100 min-109 min", 109, "min"), ("1 h, 49 min", 109, "min"), ("1 h + 49 min", 109, "min"), ("1h-49min", 109, "min"),
    ("PT1H49M", 109, "min"), ("49 min and 1 h", 109, "min"), ("6 540 s", 109, "min"), ("1 heure 49", 109, "min"),
    ("2.5-hour autonomy", 150, "min"), ("2-hour 30-minute", 150, "min"), ("between 2.5 and 3 h", 150, "min"), ("1.5 days", 36, "h"),
    ("1h49-2h", 109, "min"), ("1 h 49 to 2 h", 109, "min"), ("1h49 to 2h10", 109, "min"), ("between 1h49 and 2h", 109, "min"),
    ("2h30-3h, handling", 150, "min"), ("tested 3 Oct, 5000 g", 5, "kg"), ("Oct 3, 6540 s of handling", 109, "min"),
    ("3 Oct, 2000 g", 2, "kg"), ("5 kg, 12 May 2026", 5, "kg"),
    (".85", 0.85, "ratio"), ("85 per cent", 0.85, "ratio"), ("8.5/10", 0.85, "ratio"),
    ("17 successes out of 20", 0.85, "ratio"), ("850 per 1000", 0.85, "ratio"),
    ("17 out of 20", 0.85, "ratio"), ("17/20", 0.85, "ratio"), ("17 of 20", 0.85, "ratio"),
]
NOT_FOUND = [
    ("5 min", 5, "kg"), ("5:00", 5, "kg"), ("EDU-5", 5, "kg"), ("obs-005", 5, "kg"), ("2026-10", 10, "kg"),
    ("2026-10-05", 5, "kg"), ("50 kg", 5, "kg"), ("15,000 g", 5, "kg"), ("6-7 kg", 5, "kg"),
    ("2 h 31 min", 150, "min"), ("4 h then 5 min", 245, "min"), ("1:49:30", 109, "min"),
    ("data sheet, 5 October 2026", 5, "kg"), ("October 5, 2026", 5, "kg"), ("5th Oct 2026", 5, "kg"), ("05/10/2026", 5, "kg"),
    ("2026/10/05", 5, "kg"), ("obs_005", 5, "kg"), ("15 kg", 5, "kg"), ("5 lb", 5, "kg"), ("EDU-5 rev-B", 5, "kg"), ("1 h, 50 min", 109, "min"),
    ("17/21", 0.85, "ratio"), ("17/20/2026", 0.85, "ratio"),
]


PLACES = [
    ("station", "cart_swap_s", "note"),
    ("robot", "robot_payload_kg", "ref", "source_id"),
    ("robot", "model_reference", "url"),
    ("variants", 0, "name"),
    ("results", 0, "producer", "site"),
    ("robot", "variant"),
    ("robot", "robot_payload_kg", "ref", "field"),
    ("results", 0, "producer", "version"),
]


def missed_places():
    case = json.loads((ROOT / "examples" / "valid" / "fictional_case.json").read_text(encoding="utf-8"))
    for place in PLACES:
        for text in ("rated 5 kg", ["rated 5 kg"], {"rated 5 kg": 5}):
            changed = copy.deepcopy(case)
            node = changed
            for key in place[:-1]:
                node = node[key]
            node[place[-1]] = text
            found = validate.check(changed)
            if not found["file"] and not found["publish"]:
                yield f"missed at {'.'.join(map(str, place))}: {text!r}"


def main():
    wrong = [f"missed: {t!r} for {v} {u}" for t, v, u in FOUND if not validate.repeats(t, v, u)]
    wrong += [f"false alarm: {t!r} for {v} {u}" for t, v, u in NOT_FOUND if validate.repeats(t, v, u)]
    wrong += missed_places()
    for line in wrong:
        print(f"FAIL  {line}")
    print(f"{len(FOUND) + len(NOT_FOUND)} texts, {len(PLACES)} places, {len(wrong)} failure(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
