"""Checks a pilot case file against the open pilot case format. Python standard library only.

python validate.py case.json              can the file run, or is it a sound public file?
python validate.py --publish case.json    may a public file be made from this file, and what must go first?

Exit code 0: accepted. 1: refused. 2: the file could not be read.
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
REGISTRY = json.loads((HERE / "schema" / "registry.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((HERE / "schema" / "pilot-case.schema.json").read_text(encoding="utf-8"))
VERSION = REGISTRY["format_version"]
FIELDS = REGISTRY["fields"]
METRICS = REGISTRY["metrics"]
BLOCKS = ("station", "robot", "pilot")
ACTIVITIES = ("idle", "walking", "handling", "mixed")
GROUPS = ("needs_sheet", "verified", "manufacturer_claim", "assumed", "not_published")
PROOF = {"verified": "evidence_id", "manufacturer_claim": "source_id"}
GROUP_KEYS = {
    "low": ("assumed",), "high": ("assumed",), "assumed_by": ("assumed",), "assumption": ("not_published",),
    "ref": tuple(PROOF), "value_status": tuple(PROOF), "by_activity": tuple(PROOF),
}
NAME_KEYS = {"robot_id", "variant", "field", "dataset_version", "version"}
MAX_BYTES = 2_000_000
MIN_PUBLIC_SEEDS = 20
SCALES = {
    "time": {
        "ms": 0.001, "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1, "seconde": 1, "secondes": 1,
        "m": 60, "mn": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60,
        "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600, "heure": 3600, "heures": 3600,
        "day": 86400, "days": 86400,
    },
    "mass": {
        "mg": 0.000001, "g": 0.001, "gram": 0.001, "grams": 0.001, "gramme": 0.001, "grammes": 0.001,
        "kg": 1, "kgs": 1, "kilo": 1, "kilos": 1, "kilogram": 1, "kilograms": 1, "kilogramme": 1, "kilogrammes": 1,
        "t": 1000, "tonne": 1000, "tonnes": 1000,
        "lb": 0.45359237, "lbs": 0.45359237, "pound": 0.45359237, "pounds": 0.45359237,
        "oz": 0.028349523125, "ounce": 0.028349523125, "ounces": 0.028349523125,
    },
    "ratio": {"%": 0.01, "percent": 0.01, "pct": 0.01},
}
UNIT_KIND = {"s": "time", "min": "time", "h": "time", "kg": "mass", "ratio": "ratio"}
WORDS = "|".join(sorted((re.escape(w) for scale in SCALES.values() for w in scale), key=len, reverse=True))
FIGURE = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)*)"
START = r"(?<![\w.,])(?<![A-Za-z]-)"
NUMBER = re.compile(START + FIGURE + r"\s*(%|[A-Za-z]+)?")
RANGE = re.compile(START + r"(\d+(?:[.,]\d+)?)\s*(?:-|\u2013|\u2014|to|and)\s*(\d+(?:[.,]\d+)?)\s*(%|[A-Za-z]+)")
SHARE = re.compile(
    r"(?<![\w.,/])(\d{1,9}(?:\.\d{1,9})?)\s*(?:[a-z]+\s+)?(?:/|out of|in|of|per)\s*(\d{1,9})(?![\w/]|[.,]\d)",
    re.IGNORECASE,
)
MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
)
YEAR = rf"(?:19|20)\d{{2}}(?!\s*(?:{WORDS})(?![A-Za-z]))"
DATE = re.compile(
    rf"\b{YEAR}-\d{{2}}(?:-\d{{2}})?\b|\b{YEAR}/\d{{2}}/\d{{2}}\b|\b\d{{2}}/\d{{2}}/{YEAR}\b"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)? {MONTH},? {YEAR}\b|\b{MONTH} \d{{1,2}},? {YEAR}\b",
    re.IGNORECASE,
)
CLOCK = re.compile(r"(?<![\w:])(\d{1,6}):(\d{2})(?::(\d{2}))?(?![\w:])")
GLUED = re.compile(r"(\d)(h|hr|min|mn|m)(?=\d)", re.IGNORECASE)
ATTACHED = re.compile(rf"(?<=[A-Za-z])[-_]*(?=\d[\d.,]{{0,20}}[\s_-]{{0,3}}(?:{WORDS})(?![A-Za-z]))", re.IGNORECASE)
HYPHEN_UNIT = re.compile(rf"(?<=\d)[-_](?=(?:{WORDS})(?![A-Za-z]))", re.IGNORECASE)
SPACED = re.compile(r"(?<![\w.,])\d{1,3}(?:[ '\u2019\u00a0\u2009\u202f]\d{3})+(?!\d)")
JOINERS = {"", "and", ",", ", and", "+", "&", "et"}


COMPARED = r"results\[\d+\]\.(?:hardware_revision|measured_inputs\.\w+\.(?:group|unit))"


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e300


def is_whole(x):
    return is_number(x) and x == int(x)


def is_text(x):
    return isinstance(x, str) and bool(x.strip())


def as_dict(x):
    return x if isinstance(x, dict) else {}


def as_list(x):
    return x if isinstance(x, list) else []


def dicts(x):
    return [item for item in as_list(x) if isinstance(item, dict)]


def one_of(x, allowed):
    return isinstance(x, str) and x in allowed


def same(a, b):
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def entries(case):
    for block in BLOCKS:
        for name, entry in as_dict(case.get(block)).items():
            if isinstance(entry, dict) and name in FIELDS:
                yield name, entry


def hidden_fields(case):
    return {
        name for name, entry in entries(case)
        if entry.get("value_status") == "by_reference" and one_of(entry.get("group"), PROOF)
    }


def check_keys(node, shape, problems, path=""):
    shape = SCHEMA["$defs"]["assumption"] if "$ref" in shape or "allOf" in shape and "type" not in shape else shape
    if isinstance(node, list):
        for n, item in enumerate(node):
            check_keys(item, shape.get("items", {}), problems, f"{path}[{n}]")
    elif isinstance(node, dict):
        known = shape.get("properties", {})
        others = shape.get("additionalProperties")
        for key, item in node.items():
            here = f"{path}.{key}" if path else key
            if key in known:
                check_keys(item, known[key], problems, here)
                if key in ("note", "site", "version") and not isinstance(item, str):
                    problems.append(f"{here}: must be a text")
            elif isinstance(others, dict):
                check_keys(item, others, problems, here)
            else:
                problems.append(f"{here}: the format has no such key")


def check_leaves(node, shape, problems, path=""):
    if "allOf" in shape and "type" not in shape:
        shape = SCHEMA["$defs"]["assumption"]
    kinds = shape.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    fits = {
        "string": isinstance(node, str) and len(node) >= shape.get("minLength", 0),
        "number": is_number(node), "integer": is_whole(node), "null": node is None,
        "object": isinstance(node, dict), "array": isinstance(node, list),
    }
    if kinds and not any(fits[kind] for kind in kinds):
        article = "an" if kinds[0][0] in "aio" else "a"
        problems.append(f"{path}: {node!r} is not {article} {' or '.join(kinds)}")
    elif "enum" in shape and node not in shape["enum"] or "const" in shape and node != shape["const"]:
        problems.append(f"{path}: {node!r} is not allowed here")
    elif isinstance(node, dict):
        for key, item in node.items():
            inner = shape.get("properties", {}).get(key) or shape.get("additionalProperties")
            if isinstance(inner, dict) and not re.fullmatch(COMPARED, f"{path}.{key}"):
                check_leaves(item, inner, problems, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for n, item in enumerate(node):
            check_leaves(item, shape.get("items", {}), problems, f"{path}[{n}]")


def check_number(name, value, problems):
    field = FIELDS[name]
    if not is_number(value):
        return
    if "minimum" in field and value < field["minimum"]:
        problems.append(f"{name}: {value} is below {field['minimum']}")
    if "above" in field and value <= field["above"]:
        problems.append(f"{name}: {value} must be above {field['above']}")
    if "maximum" in field and value > field["maximum"]:
        problems.append(f"{name}: {value} is over {field['maximum']}")
    if field.get("whole") and not is_whole(value):
        problems.append(f"{name}: {value} is not a whole number")


def check_range(name, entry, problems, at=""):
    value, low, high = (entry.get(k) for k in ("value", "low", "high"))
    if not all(map(is_number, (value, low, high))) or not is_text(entry.get("assumed_by")):
        problems.append(f"{name}{at}: an assumption needs value, low, high and assumed_by")
    elif not low <= value <= high:
        problems.append(f"{name}{at}: {value} is outside its range {low} to {high}")
    for figure in (low, high):
        check_number(name, figure, problems)


def check_ref(name, entry, problems):
    group = entry.get("group")
    ref = as_dict(entry.get("ref"))
    needed = ["robot_id", "variant", "field", "dataset_version", PROOF[group]]
    problems += [f"{name}: {group} without ref.{key}" for key in needed if not is_text(ref.get(key))]
    if name == "battery_autonomy_min" and not one_of(ref.get("activity"), ACTIVITIES):
        problems.append(f"{name}: ref.activity must be one of {', '.join(ACTIVITIES)}")


def check_activities(name, entry, problems):
    if "by_activity" not in entry:
        return
    listed = entry["by_activity"]
    if not isinstance(listed, list) or not listed or len(dicts(listed)) != len(listed):
        problems.append(f"{name}: by_activity must be a list of measurements")
        return
    hidden = entry.get("value_status") == "by_reference"
    proof = PROOF.get(entry.get("group")) if is_text(entry.get("group")) else None
    named = as_dict(entry.get("ref")).get("activity")
    seen = set()
    for item in listed:
        activity = item.get("activity")
        if not one_of(activity, ACTIVITIES) or activity in seen:
            problems.append(f"{name}: by_activity holds an unknown or repeated activity {activity!r}")
            continue
        seen.add(activity)
        if proof and not is_text(item.get(proof)):
            problems.append(f"{name}: the {activity} measurement has no {proof}")
        if hidden:
            continue
        check_number(name, item.get("value"), problems)
        if not is_number(item.get("value")):
            problems.append(f"{name}: the {activity} measurement has no number")
        elif activity == named and is_number(entry.get("value")) and not same(item["value"], entry["value"]):
            problems.append(f"{name}: value differs from its {activity} measurement")
    if is_text(named) and named not in seen:
        problems.append(f"{name}: by_activity has no {named} measurement")


def check_entry(name, entry, problems, unresolved):
    if not isinstance(entry, dict):
        problems.append(f"{name}: missing")
        return
    if entry.get("unit") != FIELDS[name]["unit"]:
        problems.append(f"{name}: unit {entry.get('unit')!r}, the registry gives {FIELDS[name]['unit']!r}")
    group = entry.get("group")
    if not one_of(group, GROUPS):
        extra = " (measured is allowed in measured_inputs only)" if group == "measured" else ""
        problems.append(f"{name}: unknown group {group!r}{extra}")
        return
    for key in GROUP_KEYS:
        if key in entry and group not in GROUP_KEYS[key]:
            problems.append(f"{name}: {key} does not go with the group {group}")
    if group in PROOF:
        if FIELDS[name]["block"] != "robot":
            problems.append(f"{name}: {group} is for the robot's values only")
        check_ref(name, entry, problems)
    if "value_status" in entry and entry["value_status"] != "by_reference":
        problems.append(f"{name}: unknown value_status {entry['value_status']!r}")
    if name == "battery_autonomy_min":
        check_activities(name, entry, problems)
    if entry.get("value_status") == "by_reference":
        unresolved.append(name)
        return
    if name == "arrival_profile":
        if group not in ("needs_sheet", "assumed"):
            problems.append(f"{name}: the group must be needs_sheet or assumed")
        if group == "assumed" and not is_text(entry.get("assumed_by")):
            problems.append(f"{name}: an assumption needs assumed_by")
        return
    if name == "shift_hours":
        fixed = group == "assumed" and entry.get("low") == entry.get("value") == entry.get("high")
        if group != "needs_sheet" and not fixed:
            problems.append(f"{name}: must be needs_sheet, or assumed with no range: the slots are written for it")
    if group == "not_published":
        if entry.get("value", 0) is not None:
            problems.append(f"{name}: not published, its value must be null")
        check_range(name, as_dict(entry.get("assumption")), problems, ", assumption")
        check_number(name, as_dict(entry.get("assumption")).get("value"), problems)
    elif not is_number(entry.get("value")):
        problems.append(f"{name}: value {entry.get('value')!r} is not a number")
    elif group == "assumed":
        check_range(name, entry, problems)
    check_number(name, entry.get("value"), problems)


def check_mass(mass, problems, at=""):
    low, high = mass.get("min"), mass.get("max")
    if not is_number(low) or not is_number(high):
        problems.append(f"{at}object_mass_kg: needs min and max")
        return
    check_number("object_mass_kg", low, problems)
    value = mass.get("value") if is_number(mass.get("value")) else as_dict(mass.get("assumption")).get("value")
    if low > high or is_number(value) and not low <= value <= high:
        problems.append(f"{at}object_mass_kg: value is outside min to max")


def check_slots(slots, shift, problems, at=""):
    if not isinstance(slots, list) or not slots:
        problems.append(f"{at}arrival_profile: needs slots")
        return
    edge = 0
    for slot in slots:
        values = [as_dict(slot).get(key) for key in ("from_h", "to_h", "per_hour")]
        if not all(map(is_number, values)):
            problems.append(f"{at}arrival_profile: a slot needs from_h, to_h and per_hour")
            return
        start, end, rate = values
        if not same(start, edge) or end <= start or rate < 0:
            problems.append(f"{at}arrival_profile: slot {start} to {end} h leaves a gap, overlaps or is negative")
        edge = end
    if is_number(shift) and not same(edge, shift):
        problems.append(f"{at}arrival_profile: ends at {edge} h, the shift lasts {shift} h")


def check_station(station, problems):
    if station.get("task_family") != "conveyor_unloading":
        problems.append(f"task_family: {station.get('task_family')!r} is unknown")
    if not one_of(station.get("object_type"), ("tote", "carton")):
        problems.append(f"object_type: {station.get('object_type')!r} is unknown")
    check_mass(as_dict(station.get("object_mass_kg")), problems)
    shift = as_dict(station.get("shift_hours")).get("value")
    check_slots(as_dict(station.get("arrival_profile")).get("slots"), shift, problems)


def check_robot(robot, problems):
    for key in ("robot_id", "variant"):
        if not is_text(robot.get(key)):
            problems.append(f"robot.{key}: missing")
    if "hardware_revision" in robot and not is_text(robot["hardware_revision"]):
        problems.append("robot.hardware_revision: must be a name")
    if "model_reference" in robot:
        model = as_dict(robot["model_reference"])
        if not is_text(model.get("url")) or not is_text(model.get("commit")):
            problems.append("robot.model_reference: needs url and commit")


def check_rules(case, problems):
    if "stop_rules" in case and not isinstance(case["stop_rules"], list):
        problems.append("stop_rules: must be a list")
    for rule in as_list(case.get("stop_rules")):
        rule = as_dict(rule)
        at = f"stop rule on {rule.get('metric')!r}"
        if not one_of(rule.get("metric"), METRICS):
            problems.append(f"{at}: unknown metric")
        if not one_of(rule.get("op"), ("<", "<=", ">", ">=")):
            problems.append(f"{at}: unknown op {rule.get('op')!r}")
        if not one_of(rule.get("window"), ("shift", "day", "pilot")):
            problems.append(f"{at}: unknown window {rule.get('window')!r}")
        if not one_of(rule.get("group", "assumed"), ("needs_sheet", "assumed")):
            problems.append(f"{at}: unknown group {rule.get('group')!r}")
        if not is_number(rule.get("threshold")):
            problems.append(f"{at}: the threshold is not a number")


def check_variants(case, problems):
    if "variants" in case and not isinstance(case["variants"], list):
        problems.append("variants: must be a list")
    taken = runs({**case, "variants": []})
    for variant in as_list(case.get("variants")):
        variant = as_dict(variant)
        overrides = variant.get("overrides")
        if not is_text(variant.get("name")) or not isinstance(overrides, dict) or not overrides:
            problems.append("variant: needs a name and overrides")
            continue
        if variant["name"] in taken:
            problems.append(f"variant {variant['name']!r}: another run has this name")
        taken.add(variant["name"])
        for field, value in overrides.items():
            if field not in FIELDS or field in ("arrival_profile", "shift_hours"):
                problems.append(f"variant {variant['name']!r}: cannot override {field!r}")
            elif not is_number(value):
                problems.append(f"variant {variant['name']!r}: {field} is not a number")
            else:
                check_number(field, value, problems)


def check_metrics(at, metrics, problems, summary=False):
    if not isinstance(metrics, dict) or not metrics:
        problems.append(f"{at}: needs metrics")
        return
    for name, value in metrics.items():
        if name not in METRICS:
            problems.append(f"{at}: unknown metric {name!r}")
        elif not summary and not is_number(value):
            problems.append(f"{at}: {name} is not a number")
        elif summary:
            figures = [as_dict(value).get(key) for key in ("mean", "low", "high")]
            if not all(map(is_number, figures)):
                problems.append(f"{at}: {name} needs mean, low and high")
            elif not figures[1] <= figures[0] <= figures[2]:
                problems.append(f"{at}: {name} has a mean outside low to high")


def check_fired(at, case, block, summary, problems):
    def terms(rule):
        return [rule.get(key) for key in ("metric", "op", "threshold", "window")]

    told = as_list(summary.get("stop_rules"))
    current = block.get("case_revision") == case.get("revision")
    if "stop_rules" in summary and not isinstance(summary["stop_rules"], list):
        problems.append(f"{at}: summary.stop_rules must be a list")
    if current and [terms(as_dict(rule)) for rule in told] != [terms(as_dict(rule)) for rule in as_list(case.get("stop_rules"))]:
        problems.append(f"{at}: summary.stop_rules must repeat the stop rules of the case, in the same order")
    for rule in told:
        fired = as_dict(rule).get("seeds_fired")
        if not is_number(as_dict(rule).get("threshold")):
            problems.append(f"{at}: a threshold is not a number")
        if not is_whole(fired) or not is_number(summary.get("seeds")) or not 0 <= fired <= summary["seeds"]:
            problems.append(f"{at}: seeds_fired must be a whole number from 0 to seeds")


def check_summary(at, case, block, names, problems):
    summary = as_dict(block["summary"])
    check_metrics(at, summary.get("metrics"), problems, summary=True)
    for key in ("seeds", "shifts_per_seed"):
        if not is_whole(summary.get(key)) or summary[key] < 1:
            problems.append(f"{at}: summary.{key} must be a whole number, 1 or more")
    if "seed_values" in summary:
        seeds = summary["seed_values"]
        if not isinstance(seeds, list) or not all(map(is_whole, seeds)) or len(seeds) != summary.get("seeds"):
            problems.append(f"{at}: seed_values must hold one whole number per seed")
    if "against" in summary:
        against = as_dict(summary["against"])
        if not one_of(against.get("run"), names):
            problems.append(f"{at}: against names no run of the case")
        check_metrics(at, against.get("metrics"), problems, summary=True)
    if block.get("kind") == "forecast":
        check_fired(at, case, block, summary, problems)


def check_results(case, problems):
    if "results" in case and not isinstance(case["results"], list):
        problems.append("results: must be a list")
    names = runs(case)
    for n, block in enumerate(as_list(case.get("results"))):
        at = f"results[{n}]"
        block = as_dict(block)
        if not one_of(block.get("kind"), ("forecast", "measured")):
            problems.append(f"{at}: unknown kind {block.get('kind')!r}")
        if not isinstance(block.get("case_revision"), int) or isinstance(block.get("case_revision"), bool):
            problems.append(f"{at}: needs a case_revision")
        if not is_text(block.get("run")):
            problems.append(f"{at}: needs a run")
        elif block.get("kind") == "forecast" and block.get("case_revision") == case.get("revision"):
            if block["run"] not in names:
                problems.append(f"{at}: {block['run']!r} is not a run of the case")
        if block.get("kind") == "forecast" and "hardware_revision" in block and not is_text(block["hardware_revision"]):
            problems.append(f"{at}: hardware_revision must be a name")
        if block.get("kind") == "forecast" and "measured_inputs" in block:
            problems.append(f"{at}: a forecast has no measured_inputs")
        producer = as_dict(block.get("producer"))
        if not is_text(producer.get("name")):
            problems.append(f"{at}: needs a producer with a name")
        if "seed" in producer and not is_whole(producer["seed"]):
            problems.append(f"{at}: producer.seed must be a whole number")
        if "per_shift" not in block and "summary" not in block:
            problems.append(f"{at}: needs per_shift or summary")
        if "per_shift" in block:
            if not isinstance(block["per_shift"], list) or not block["per_shift"]:
                problems.append(f"{at}: per_shift must be a list of shifts")
            for shift in as_list(block["per_shift"]):
                if not is_whole(as_dict(shift).get("shift")):
                    problems.append(f"{at}: a shift needs its number")
                check_metrics(at, as_dict(shift).get("metrics"), problems)
        if "summary" in block:
            check_summary(at, case, block, names, problems)


def runs(case):
    names = {"base case"}
    names |= {v["name"] for v in dicts(case.get("variants")) if is_text(v.get("name"))}
    for name, entry in entries(case):
        if one_of(entry.get("group"), ("assumed", "not_published")) and name not in ("arrival_profile", "shift_hours"):
            names |= {f"{name} low", f"{name} high"}
    return names


def check_comparison(case):
    problems = []
    revision = as_dict(case.get("robot")).get("hardware_revision")
    station = as_dict(case.get("station"))
    names = runs(case)
    for n, block in enumerate(as_list(case.get("results"))):
        block = as_dict(block)
        if block.get("kind") != "measured":
            continue
        at = f"results[{n}]"
        if block.get("case_revision") != case.get("revision"):
            problems.append(f"{at}: measured on another revision of the case")
        if not one_of(block.get("run"), names):
            problems.append(f"{at}: {block.get('run')!r} is not a run of the case")
        if "hardware_revision" in block and not is_text(block["hardware_revision"]):
            problems.append(f"{at}: hardware_revision must be a name")
        elif revision and "hardware_revision" in block and block["hardware_revision"] != revision:
            problems.append(f"{at}: measured on another hardware revision")
        measured = block.get("measured_inputs", {})
        if not isinstance(measured, dict):
            problems.append(f"{at}: measured_inputs must be an object")
            continue
        for name, entry in measured.items():
            entry = as_dict(entry)
            if name not in FIELDS:
                continue
            if entry.get("group") != "measured":
                problems.append(f"{at}: {name} must have the group measured")
            if entry.get("unit") != FIELDS[name]["unit"]:
                problems.append(f"{at}: {name} must be in {FIELDS[name]['unit']}")
            if name != "arrival_profile" and not is_number(entry.get("value")):
                problems.append(f"{at}: {name} is not a number")
            check_number(name, entry.get("value"), problems)
            if name == "object_mass_kg":
                check_mass(entry, problems, f"{at}: ")
            if name == "battery_autonomy_min" and not one_of(entry.get("activity"), ACTIVITIES):
                problems.append(f"{at}: {name} must name its activity")
        if "arrival_profile" in measured or "shift_hours" in measured:
            slots, shift = (
                as_dict(measured.get(name, station.get(name))).get(key)
                for name, key in (("arrival_profile", "slots"), ("shift_hours", "value"))
            )
            check_slots(slots, shift, problems, f"{at}: ")
    return problems


def check_public_shape(case, hidden):
    problems = []
    if not hidden:
        return problems
    for name, entry in entries(case):
        if not one_of(entry.get("group"), PROOF):
            continue
        listed = [item.get("value") for item in dicts(entry.get("by_activity"))]
        if any(value is not None for value in [entry.get("value"), *listed]):
            problems.append(f"{name}: its value is printed, a public file gives it by reference")
    for n, block in enumerate(as_list(case.get("results"))):
        at = f"results[{n}]"
        block = as_dict(block)
        summary = as_dict(block.get("summary"))
        shown = set(as_dict(summary.get("metrics")))
        shown |= set(as_dict(as_dict(summary.get("against")).get("metrics")))
        for shift in dicts(block.get("per_shift")):
            shown |= set(as_dict(shift.get("metrics")))
        if "robot_payload_kg" in hidden and "payload_margin_kg" in shown:
            problems.append(f"{at}: payload_margin_kg gives the hidden payload back")
        for name, entry in as_dict(block.get("measured_inputs")).items():
            entry = as_dict(entry)
            if entry.get("group") != "measured" or entry.get("unit") != as_dict(FIELDS.get(name)).get("unit"):
                problems.append(f"{at}: {name} is not given as a measurement, a public file cannot print it")
        if not isinstance(block.get("hardware_revision", ""), str):
            problems.append(f"{at}: hardware_revision is not a text")
        if "seed" in as_dict(block.get("producer")):
            problems.append(f"{at}: a public file names no seed")
        for key in ("seed_values", "against"):
            if key in summary:
                problems.append(f"{at}: {key} is never public")
        if block.get("kind") == "measured":
            continue
        if "per_shift" in block:
            problems.append(f"{at}: a public forecast has no per_shift")
        if not is_number(summary.get("seeds")) or summary["seeds"] < MIN_PUBLIC_SEEDS:
            problems.append(f"{at}: a public forecast covers at least {MIN_PUBLIC_SEEDS} seeds")
    return problems


def texts(node, path="", key=""):
    if isinstance(node, dict):
        for name, item in node.items():
            yield from texts(item, f"{path}.{name}" if path else name, name)
    elif isinstance(node, list):
        for n, item in enumerate(node):
            yield from texts(item, f"{path}[{n}]", key)
    elif isinstance(node, str) and key != "format_version":
        if not (key == "commit" and re.fullmatch(r"[0-9a-f]{7,40}", node)):
            yield path, key, node


def readings(digits):
    told = [digits]
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", digits):
        told = [digits.replace(",", "")]
        if digits.count(",") == 1 and "." not in digits:
            told.append(digits.replace(",", "."))
    elif re.fullmatch(r"[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?", digits):
        told = [digits.replace(".", "").replace(",", ".")]
        if digits.count(".") == 1 and "," not in digits:
            told.append(digits)
    else:
        told = [digits.replace(",", ".")]
    return [x for x in told if x.count(".") <= 1 and len(x) <= 30]


def repeats(text, value, unit, bare=True):
    text = re.sub(r"per\s+cent", "percent", unquote(text), flags=re.IGNORECASE)
    joined = SPACED.sub(lambda m: re.sub(r"\D", "", m[0]), text)
    return any(repeats_once(t, value, unit, bare) for t in dict.fromkeys((text, joined)))


def repeats_once(text, value, unit, bare):
    kind = UNIT_KIND.get(unit)
    target = value * SCALES[kind].get(unit, 1) if kind else value
    text = re.sub(r"(?<![\w.,])\.(?=\d)", "0.", DATE.sub(" ", text))
    text = HYPHEN_UNIT.sub(" ", ATTACHED.sub(" ", GLUED.sub(r"\1 \2 ", text)))
    if kind == "time":
        for a, b, c in CLOCK.findall(text):
            told = [int(a) * 3600 + int(b) * 60 + int(c or 0)] + ([] if c else [int(a) * 60 + int(b)])
            if any(same(x, target) for x in told):
                return True
    text = CLOCK.sub(" ", text)
    if kind == "ratio" and any(int(b) and same(float(a) / int(b), value) for a, b in SHARE.findall(text)):
        return True
    spread = RANGE.sub(r"\1 \3 ; \2 \3", text)
    return any(repeats_figure(t, value, target, kind, bare) for t in dict.fromkeys((text, spread)))


def repeats_figure(text, value, target, kind, bare):
    span, span_end, span_scale = 0, None, None
    for match in NUMBER.finditer(text):
        told = readings(match[1])
        if not told:
            span_end = None
            continue
        figure = float(told[0])
        word = (match[2] or "").lower()
        found = next((k for k, scale in SCALES.items() if word in scale), None)
        between = text[span_end:match.start()].strip().lower() if span_end is not None else None
        if found is None:
            if bare and any(same(float(x), value) for x in told):
                return True
            if kind == "time" and between == "" and span_scale in (3600, 60):
                if same(span + figure * span_scale / 60, target):
                    return True
            span_end = None
            continue
        if found != kind:
            span_end = None
            continue
        scale = SCALES[kind][word]
        for reading in told:
            decimals = len(reading.partition(".")[2])
            margin = 0.5 * 10**-decimals * scale if decimals else 0
            if same(float(reading) * scale, target) or abs(float(reading) * scale - target) < margin:
                return True
        if kind != "time":
            continue
        if between in JOINERS and span_scale != scale:
            span += figure * scale
            if same(span, target):
                return True
        else:
            span = figure * scale
        span_end, span_scale = match.end(), scale
    return False


def licensed_values(case):
    secrets = {}
    for name, entry in entries(case):
        if one_of(entry.get("group"), PROOF):
            listed = [item.get("value") for item in dicts(entry.get("by_activity"))]
            secrets[name] = {v for v in [entry.get("value"), *listed] if is_number(v)}
    return secrets


def check_before_publishing(case):
    problems = []
    secrets = licensed_values(case)
    for where, key, text in texts(case):
        for name, values in secrets.items():
            if any(repeats(text, value, FIELDS[name]["unit"], key not in NAME_KEYS) for value in values):
                problems.append(f"{where}: repeats a value of {name}")
    for variant in dicts(case.get("variants")):
        for field, value in as_dict(variant.get("overrides")).items():
            if is_number(value) and any(same(value, secret) for secret in secrets.get(field, [])):
                problems.append(f"variant {variant.get('name')!r}: sets {field} to a referenced value")
    return problems


def measured_alike(case):
    secrets = licensed_values(case)
    for n, block in enumerate(dicts(case.get("results"))):
        for name, entry in as_dict(block.get("measured_inputs")).items():
            value = as_dict(entry).get("value")
            if is_number(value) and any(same(value, secret) for secret in secrets.get(name, ())):
                yield f"results[{n}]: the measured {name} equals the referenced value; keep it only if it was measured"


def check(case):
    """Returns what is wrong: in the file, for a run, for the comparison, in its public shape, to publish."""
    if not isinstance(case, dict):
        return {"file": ["the file is not a JSON object"], "run": [], "compare": [], "public": [], "publish": []}
    if case.get("format_version") != VERSION:
        wrong = f"format_version {case.get('format_version')!r}, this validator knows {VERSION!r}"
        return {"file": [wrong], "run": [], "compare": [], "public": [], "publish": []}
    problems, unresolved = [], []
    check_keys(case, SCHEMA, problems)
    for key in ("case_id", "name"):
        if not is_text(case.get(key)):
            problems.append(f"{key}: missing")
    if not isinstance(case.get("revision"), int) or isinstance(case.get("revision"), bool):
        problems.append("revision: must be a whole number")
    for name, field in FIELDS.items():
        check_entry(name, as_dict(case.get(field["block"])).get(name), problems, unresolved)
    check_station(as_dict(case.get("station")), problems)
    check_robot(as_dict(case.get("robot")), problems)
    check_rules(case, problems)
    check_variants(case, problems)
    check_results(case, problems)
    if not problems:
        check_leaves(case, SCHEMA, problems)
    return {
        "file": problems,
        "run": [f"{name}: by reference, resolve it before a run" for name in unresolved],
        "compare": check_comparison(case),
        "public": check_public_shape(case, hidden_fields(case)),
        "publish": [] if problems else check_before_publishing(case),
    }


class NotAllowed(ValueError):
    pass


def once(pairs):
    seen = dict(pairs)
    if len(seen) != len(pairs):
        names = [key for key, _ in pairs]
        raise NotAllowed(f"the key {next(key for key in names if names.count(key) > 1)!r} is written twice")
    return seen


def no_constant(name):
    raise NotAllowed(f"{name} is not a JSON number")


def read(path):
    with open(path, "rb") as file:
        data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"larger than {MAX_BYTES} bytes")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=once, parse_constant=no_constant)


def say(line):
    print("".join(c if c.isprintable() else ascii(c)[1:-1] for c in line))


def report(case, publish):
    found = check(case)
    public_shape = isinstance(case, dict) and bool(hidden_fields(case))
    refused = found["file"] + found["public"] + (found["publish"] if publish else [])
    if publish and public_shape:
        refused.append("--publish needs the file with its values: some are by reference, so they cannot be checked")
    for problem in refused:
        say(f"REFUSED  {problem}")
    for problem in found["compare"]:
        say(f"NO COMPARISON  {problem}")
    if refused:
        return 1
    if public_shape:
        say(f"OK  sound public file; {len(found['run'])} value(s) to resolve with a key before a run")
        say("Its texts cannot be checked without the values: that is what --publish does, on the full file.")
        for variant in dicts(case.get("variants")):
            for name in sorted(hidden_fields(case) & set(as_dict(variant.get("overrides")))):
                say(f"READ  variant {variant['name']!r} sets {name}, given by reference: it must not be the hidden value")
        return 0
    say("OK  the file is complete and can run")
    if publish:
        for line in measured_alike(case):
            say(f"READ  {line}")
        for line in check_public_shape(case, set(licensed_values(case))):
            say(f"TO REMOVE  {line}")
        say("No referenced value found in the usual ways of writing a figure. Letters, rounded values and unusual")
        say("ways of writing are not detected: read the texts too.")
        if licensed_values(case):
            say("This file still holds its values: do not publish it as it is. Make the public file, then check that one.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Checks an open pilot case file.")
    parser.add_argument("file")
    parser.add_argument("--publish", action="store_true", help="check a file with its values before publishing it")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        return report(read(args.file), args.publish)
    except NotAllowed as error:
        say(f"REFUSED  {error}")
        return 1
    except (OSError, ValueError, RecursionError) as error:
        say(f"Cannot read the file: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
