# Open pilot case format, version 1.0

All values in this document are fictional ("robot R1").

## 1. What a case file is

One JSON file describes **one robot at one fixed station**: the station as the buyer measures it, the robot's values with their origin, the pilot length, the stop rules, the what-if variants, and results blocks of one shape for the forecast and for the pilot measurements. RoboSelect360 values appear in a public file **by reference only**.

## 2. Top-level layout

```json
{
  "format_version": "1.0",
  "case_id": "fictional-carton-station-r1",
  "revision": 1,
  "name": "...",
  "station": { },
  "robot": { },
  "pilot": { },
  "stop_rules": [ ],
  "variants": [ ],
  "results": [ ]
}
```

`format_version`, `case_id`, `revision` and `name` are required. `revision` goes up by one at every change of an input; a results block always names the revision it was run on.

A reader refuses a `format_version` it does not know, so that a file is never half read. For the same reason it refuses a key this document does not define, and a key written twice in the same object: a value could otherwise sit in a file without anyone checking it.

## 3. One entry

Every input has the same shape:

| Key | Required | Meaning |
|---|---|---|
| `value` | yes, unless by reference (3.2); `null` when `not_published` (3.4) | The number |
| `unit` | yes | One string from the unit list (section 6), and the one the field registry gives for this field |
| `group` | yes | `needs_sheet`, `verified`, `manufacturer_claim`, `assumed`, `not_published`; `measured` in `measured_inputs` only (section 5) |
| `note` | no | Free text |
| `ref` | for `verified` and `manufacturer_claim` | Where the value comes from (3.1) |
| `low`, `high`, `assumed_by` | for `assumed` | Range and author of the assumption (3.3) |
| `assumption` | for `not_published` | The assumption the run uses (3.4) |

A key that belongs to one group is refused in an entry of another group. `verified` and `manufacturer_claim` are for the values of the `robot` block: the station and the pilot are the buyer's.

### 3.1 `ref`

| Key | `verified` | `manufacturer_claim` |
|---|---|---|
| `robot_id`, `variant`, `field`, `dataset_version` | required | required |
| `evidence_id` (an observation or measurement) | required | not used |
| `source_id` (the maker's document, with its date) | optional | required |
| `activity` | required for `battery_autonomy_min` | required for `battery_autonomy_min` |

A manufacturer claim has no observation behind it, only a document: it carries a `source_id`, not an `evidence_id`.

**`activity`** is one of `idle`, `walking`, `handling`, `mixed`. A value measured while handling makes a simulator that drains at one rate pessimistic when the robot waits a lot; a value measured standing makes it optimistic. When the data holds several measurements, `battery_autonomy_min` may carry `by_activity`:

```json
"by_activity": [
  { "activity": "handling", "value": 150, "evidence_id": "obs-xxxx" },
  { "activity": "idle", "value": 240, "evidence_id": "obs-yyyy" }
]
```

Each item carries its own `evidence_id` (`verified`) or `source_id` (`manufacturer_claim`), and there is one item per activity. The entry's `value` equals the item of the activity named in `ref`. A simulator that drains at two rates uses `handling` during a cycle and `idle` while the robot waits. A simulator that drains at one rate uses the item whose `activity` it is told to use, and says which in its report.

### 3.2 Values by reference

In a public file, every `verified` and `manufacturer_claim` entry keeps `ref`, drops `value` and carries `"value_status": "by_reference"`: a file that hides one of these values hides them all. The items of `by_activity` drop their `value` too. Whoever holds a key resolves it. A simulator refuses to run while one reference is unresolved, and names each one. The resolver is not part of the format.

**"By reference" means "not printed", not "cannot be estimated".** When the model is open and the other inputs are printed, trying values until the results match gives a range for the hidden one. A public file or report therefore follows these rules:

- No value that came by reference is printed, in any output, notes included. Every `note`, every name and every text that identifies a source or the machine (`source_id`, `evidence_id`, `hardware_revision`, `model_reference`, and `site` in a `producer`) is printed as written: whoever writes them keeps out **any** value that comes from licensed access, not only the entry's own, in whatever form (`5.0 kg`, `1 h 49 min`). A reader's automatic check helps, it does not replace the writer's care.
- A reader that holds a key refuses to make a public output when one of these texts repeats a referenced value in figures. It cannot catch a value written in letters or rounded.
- A metric that is a referenced value minus a public one is withheld with it: `payload_margin_kg` when `robot_payload_kg` is by reference. This holds in every table, the comparison of the forecast with the pilot and the pilot's own `per_shift` included.
- A stop rule on a withheld metric may still be judged and its outcome shown. The outcome gives a bound on the hidden value: whoever publishes the file decides whether to keep the rule.
- Forecast results are given as a `summary` only (section 5), over at least 20 seeds, with no `per_shift`. Pilot measurements keep their `per_shift`. No block holds a seed, `seed_values` or `against`.
- The seeds behind a public summary cannot be guessed. The first one is drawn at random over a wide range (up to 2^53, so that every JSON reader keeps it exact), never a simulator's default, and it stays with the producer. With known seeds, trying values can give the hidden one exactly.

How much a summary gives away depends on the case: the range is wide where the result hardly follows the hidden value, and narrow where it does. **Whoever publishes a file tests that file first**, by trying values of the hidden input against the summary.

### 3.3 Assumptions

`"group": "assumed"`, with `low <= value <= high` and `assumed_by`. A run with sensitivity tries each assumption at its `low` and its `high`, one at a time.

### 3.4 Not published

```json
"recharge_min": {
  "value": null, "unit": "min", "group": "not_published",
  "assumption": { "value": 60, "low": 45, "high": 120, "assumed_by": "Nexus", "note": "..." }
}
```

The run uses the assumption and the report files it under assumed. The field is also listed as a **question for the seller**. A `not_published` entry without an `assumption` cannot run.

### 3.5 Variants

A variant overrides inputs of a base case that is already complete. An overridden value is reported as `assumed`. A variant on a field outside the registry (6.1) is refused. So is one on `arrival_profile` or `shift_hours`, which go together (section 4).

Each variant has its own name, and no variant takes the name of another run of the case (section 5): a results block must point to one run only.

- **Object mass.** A variant or a sensitivity run that changes `object_mass_kg` moves `min` and `max` by the same amount as `value`, so the payload margin follows.
- **Public file.** A variant never carries a value that came by reference, in its `overrides` or in its `name`. A simulator refuses a public run where an override sets a hidden input to one of its referenced values.

## 4. The blocks

**`station`** (buyer's needs sheet): `task_family` (`conveyor_unloading`), `object_type` (`tote`, `carton`), `arrival_profile`, `object_mass_kg`, `shifts_per_day`, `shift_hours`, `buffer_capacity`, `cart_capacity`, `cart_swap_s`, `human_s_per_object`, `retries_before_help`, `intervention_min`.

**`robot`**: `robot_id`, `variant`, then `robot_payload_kg`, `battery_autonomy_min`, `recharge_min`, `cycle_time_mean_s`, `cycle_time_sd_s`, `pick_success_rate`, `mtbf_hours`, `repair_min`. Two optional keys identify the machine:

- `hardware_revision`: the hardware revision the case describes, as the maker names it.
- `model_reference`: the maker's official model of the robot, as `{ "url", "commit" }`. The format does not describe the robot's body, it points to it. A simulator that does not read the model only carries the reference through, and does not claim more.

**`pilot`**: `days`. A day is `shifts_per_day` consecutive shifts.

**`arrival_profile`**: an entry whose value is a list.

```json
"arrival_profile": {
  "unit": "objects/h", "group": "needs_sheet", "note": "...",
  "slots": [ {"from_h": 0, "to_h": 2, "per_hour": 80}, {"from_h": 2, "to_h": 4, "per_hour": 140}, {"from_h": 4, "to_h": 8, "per_hour": 90} ]
}
```

Slots start at 0, leave no gap, do not overlap and end at `shift_hours`. The group is `needs_sheet`, or `assumed` with `assumed_by` and no range. Because the slots are written for one shift length, `shift_hours` is `needs_sheet`, or `assumed` with `low`, `value` and `high` equal: it may be an assumption, it is not varied.

**`object_mass_kg`**: `value`, `min`, `max`, with `min <= value <= max` (the value of the `assumption` when it is `not_published`). `value` is the most common object; the payload margin is taken on `max`.

**`stop_rules`**: `metric` (from the registry), `op` (`<`, `<=`, `>`, `>=`), `threshold`, `window` (`shift`, `day`, `pilot`), `group` (`needs_sheet` or `assumed`, default `assumed`), `note`. A rule is judged on the values **as written**, that is after rounding, so that anyone can check it from `per_shift`. A `summary` holds no single shift, so it carries the outcome of each rule instead (5.1).

## 5. Results

```json
{
  "kind": "forecast",
  "case_revision": 1,
  "run": "base case",
  "producer": { "name": "Nexus", "version": "x.y", "seed": 42 },
  "per_shift": [ { "shift": 1, "metrics": { "robot_per_hour": 68.8, "interventions": 10 } } ]
}
```

- `kind`: `forecast` or `measured`.
- `run`: `base case`, a variant's name, or `<field> low` / `<field> high` for a sensitivity run on an `assumed` or `not_published` field other than `arrival_profile` and `shift_hours`. A forecast made on the current revision names one of these runs.
- `per_shift`: the metrics of each shift. A block carries `per_shift`, `summary`, or both.
- Values are rounded as the registry says (section 6).

### 5.1 Several seeds

One seed is one draw: a small gap between two runs may be chance. A forecast repeated over several seeds carries a `summary`:

```json
{
  "kind": "forecast", "case_revision": 1, "run": "base case",
  "producer": { "name": "Nexus", "version": "x.y" },
  "summary": {
    "seeds": 20, "shifts_per_seed": 10,
    "metrics": { "robot_per_hour": { "mean": 69.1, "low": 68.0, "high": 70.1 } },
    "stop_rules": [
      { "metric": "robot_share", "op": "<", "threshold": 0.8, "window": "day", "seeds_fired": 20 }
    ]
  }
}
```

- **`metrics`**: each seed gives one figure, its mean per shift. `mean`, `low` and `high` are the mean, the lowest and the highest of those figures. Every metric the registry writes as an integer, objects included, is written here with one decimal; the others as in the registry.
- **`stop_rules`**: one item per rule of the case, in the same order, with its `metric`, `op`, `threshold` and `window`. `seeds_fired` is the number of seeds in which the rule fired at least once. A rule that never fired is listed with 0.

### 5.1.1 Kept with a key

Two more keys are allowed in a `summary`, and never in a public file (3.2):

```json
"summary": {
  "seeds": 20, "shifts_per_seed": 10,
  "seed_values": [42, 43, "..."],
  "metrics": { "robot_per_hour": { "mean": 68.3, "low": 67.3, "high": 69.2 } },
  "against": {
    "run": "base case",
    "metrics": { "robot_per_hour": { "mean": -0.8, "low": -1.0, "high": -0.7, "lower": 20, "higher": 0 } }
  }
}
```

- **`seed_values`**: the seeds the summary covers, one per seed. When the block also carries `per_shift`, that is the run of `producer.seed`, and `producer.seed` is one of them.
- **`against`**: this run minus another run of the same case, seed by seed. Both runs use the same seeds. `mean`, `low` and `high` are those of the differences; `lower` and `higher` count the seeds in which this run came out below and above the other, before rounding. Overlapping ranges in two summaries do not show that two runs are equal; `against` does the comparison.

### 5.1.2 What a reader can check

| The reader has | What can be checked |
|---|---|
| The public file | The block against itself, for example `robot_share` = `robot_objects` / `objects_arrived`, to one unit of the last decimal since each figure is rounded on its own |
| A key | A re-run on other seeds, which agrees with the summary within what chance moves |
| A key, and the seeds given by the producer | The same figures, exactly |

A producer keeps the block with `per_shift` and the seeds, and may give it to a key holder who asks. Whoever receives the seeds does not publish them.

### 5.2 Pilot measurements

`producer` names the pilot (site anonymised), and `measured_inputs` carries the inputs measured on site, each an entry of group `measured` with its unit. This group is refused anywhere else, and a forecast has no `measured_inputs`. A measured `object_mass_kg` gives `min` and `max` too, and a measured `arrival_profile` gives its `slots`, which end at the measured `shift_hours` when there is one.

```json
{
  "kind": "measured", "case_revision": 1, "run": "base case",
  "hardware_revision": "rev-B",
  "producer": { "name": "pilot", "site": "anonymised" },
  "measured_inputs": {
    "pick_success_rate": { "value": 0.82, "unit": "ratio", "group": "measured" },
    "battery_autonomy_min": { "value": 135, "unit": "min", "group": "measured", "activity": "handling" }
  },
  "per_shift": [ { "shift": 1, "metrics": { "robot_per_hour": 59.0, "interventions": 26 } } ]
}
```

- A measured `battery_autonomy_min` names its `activity` on the entry itself. It replaces that rate only; any other rate keeps the forecast's value and is reported as not measured.
- `run` names a run of the case (section 5). On any other name the comparison is refused: there is nothing to compare with.
- `hardware_revision` is optional. When it is given, it is a name: an empty one is refused. When the block and the case both name one and they differ, the comparison is refused, as it is for another `case_revision`.
- Re-running the forecast on the measured inputs splits the gap: what the inputs explain, and what they do not. The second part is set against the spread of the re-run over as many shifts as the pilot measured, since chance alone moves it.

### 5.3 What the simulator takes for granted

A report lists the simulator's own rules that change the result and are not in the file. For the battery, it says at which rate it drains during a cart swap, an intervention and a repair.

### 5.4 What a reader refuses

The example files name what a reader is expected to do with each of them:

| Word | What the reader does |
|---|---|
| `run` | Reads the file, runs it, and compares its forecast with the pilot block it carries |
| `refuse` | Refuses to run the file |
| `refuse_to_compare` | Runs the file, and refuses to compare its forecast with the pilot block |
| `refuse_to_publish` | Runs the file with a key, and refuses to make a public output of it |
| `accept_as_public` | Accepts the file as a sound public file; it cannot run it until the references are resolved |
| `refuse_as_public` | Refuses the file as a public file, because it holds what a public file may not hold (3.2). This needs no key |

A file is in its public shape when at least one value is given by reference only.

## 6. Registry

The registry fixes, for every field and every metric, **one unit**, and for every metric **its aggregation over a day or the pilot** and **its rounding**. A file whose unit differs from the registry is refused; nothing is converted. Field names keep their unit suffix; the registry is what counts.

**Unit list (closed):** `ratio`, `count`, `objects`, `objects/h`, `s`, `min`, `h`, `kg`.

### 6.1 Inputs

| Field | Block | Unit |
|---|---|---|
| `object_mass_kg` | station | kg |
| `shifts_per_day` | station | count |
| `shift_hours` | station | h |
| `buffer_capacity` | station | objects |
| `cart_capacity` | station | objects |
| `cart_swap_s` | station | s |
| `human_s_per_object` | station | s |
| `retries_before_help` | station | count |
| `intervention_min` | station | min |
| `arrival_profile` | station | objects/h |
| `robot_payload_kg` | robot | kg |
| `battery_autonomy_min` | robot | min |
| `recharge_min` | robot | min |
| `cycle_time_mean_s` | robot | s |
| `cycle_time_sd_s` | robot | s |
| `pick_success_rate` | robot | ratio |
| `mtbf_hours` | robot | h |
| `repair_min` | robot | min |
| `days` | pilot | count |

Bounds, for every figure given for a field (value, range, assumption, variant, measurement):

- `days`, `shifts_per_day` and `cart_capacity` are at least 1. `days` and `shifts_per_day` because below that there is no shift to run.
- `object_mass_kg`, `shift_hours`, `robot_payload_kg`, `battery_autonomy_min`, `cycle_time_mean_s` and `mtbf_hours` are above 0. The other fields are 0 or more.
- `pick_success_rate` is at most 1: 90% is written 0.9.
- `days`, `shifts_per_day`, `buffer_capacity`, `cart_capacity` and `retries_before_help` are whole numbers.

### 6.2 Metrics

| Metric | Definition | Unit | Over a day or the pilot | Rounding |
|---|---|---|---|---|
| `objects_arrived` | Objects arrived during the shift | objects | sum | integer |
| `robot_objects` | Objects taken successfully by the robot | objects | sum | integer |
| `human_objects` | Objects handled by a person: after the retries, buffer overflow, objects still waiting at shift end | objects | sum | integer |
| `robot_share` | `robot_objects` / `objects_arrived` | ratio | recomputed from the sums | 3 decimals |
| `robot_per_hour` | `robot_objects` / `shift_hours` | objects/h | recomputed from the sums | 1 decimal |
| `target_per_hour` | Mean arrivals per hour over the shift, from the arrival profile | objects/h | recomputed from the sums | 1 decimal |
| `interventions` | Calls for help; a breakdown counts as one | count | sum | integer |
| `breakdowns` | Breakdowns | count | sum | integer |
| `recharges` | Stops to recharge or swap the battery | count | sum | integer |
| `cart_swaps` | Output cart swaps | count | sum | integer |
| `conveyor_stops` | Times the buffer became full | count | sum | integer |
| `human_minutes` | Human time: retries, repairs, cart swaps, overflow | min | sum | 1 decimal |
| `payload_margin_kg` | Robot payload minus the heaviest object (`object_mass_kg.max`) | kg | constant | 2 decimals |

The same registry, for programs: `schema/registry.json`. A new field or metric means a new minor version of the format.

## 7. Not in 1.0

- One task family, one robot, one fixed station.
- No RoboSelect360 value in a published file: references only, and no resolver in the public repository.
- No ranking or verdict on a robot.
- No distributions on the inputs beyond `low` / `high`.
- No description of the robot's body.

## 8. Licence

This specification, its schema, metric registry, validator and example files are licensed under the Apache License 2.0. Values resolved by reference are not part of this repository and are not covered by this licence: they are provided by RoboSelect360 under its own access terms. The names RoboSelect360 and Nexus are not licensed.

## 9. Changes to the format

The format was created together by RoboSelect360 and Nexus, and a change to it needs both. `CHANGELOG.md` lists every change and who made it. How to propose one: `CONTRIBUTING.md`.
