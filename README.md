# Open pilot case format

One JSON file that describes a robot pilot at one station: what the buyer measured, what is known about the robot and where each figure comes from, the stop rules agreed before the start, then the forecast and the pilot's own measurements, side by side and with the same definitions.

Created together by RoboSelect360 and [Nexus](https://github.com/raunitgrey7/nexus). Version 1.0.

## What it is for

- **Before the pilot**: write down the station, the robot's figures and the stop rules in one place.
- **During the pilot**: record each shift with the same metrics.
- **After the pilot**: compare what was forecast with what was measured.

Every figure says where it comes from: the buyer's needs sheet, an independent measurement, a manufacturer claim, an assumption, or not published. An assumption never passes for a fact.

## What it does not do

- It covers one task family for now: a robot at a fixed station that unloads totes or cartons from a conveyor.
- It does not rank robots or say which one to buy.
- It holds no real robot data. Every example is fictional.

## Check a file

Python 3.9 or later, nothing to install:

```
python validate.py examples/valid/fictional_case.json
```

To make a public file from one that holds licensed values, check twice:

```
python validate.py --publish my_case.json
python validate.py my_public_case.json
```

1. On the full file, `--publish` looks for the licensed values in your notes and names, and lists what must be removed.
2. Remove it, then check the public file on its own: a value, a seed or a payload margin left in it is refused.

`--publish` knows the usual ways of writing a figure, not all of them. It also stops on a bare figure equal to a licensed value ("page 5"): reword the text. A value written in letters, rounded or in an unusual way gets through, so read your texts too. It does not test how much a published forecast gives away about a hidden value: see section 3.2 of `FORMAT.md`.

## What is in here

| File | Content |
|---|---|
| `FORMAT.md` | The format, in full |
| `schema/pilot-case.schema.json` | JSON Schema: the shape of a file. `validate.py` reads its list of keys from it |
| `schema/registry.json` | The fields and the metrics, with their units and bounds |
| `validate.py` | The validator: the shape, and the rules that link several fields |
| `examples/` | 2 accepted files and 40 that break one rule each |
| `tests/` | The tests of the validator. `changes.json` lists one-line changes to the valid files, each with the answer a reader should give |

## Values by reference

A public file can point to a value without printing it. Whoever has access to the source fills it in. Values provided by RoboSelect360 are not in this repository and are not covered by its licence.

## Licence and citation

Apache License 2.0, see `LICENSE`. If you redistribute the format, keep the `NOTICE` file.

If you use it in a report or a product, please cite it: "Open pilot case format 1.0, by RoboSelect360 and Nexus". This is a request, not a condition.
