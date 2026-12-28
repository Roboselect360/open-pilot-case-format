# Contributing

Open an issue first: say what your case needs and what the format cannot express today.

- **A change to the format needs the agreement of both authors**, RoboSelect360 and Raunit Kumar Thakur (Nexus). Typing errors and bug fixes that do not change the meaning of a file are quicker.
- A new field or metric means a new minor version, with its definition and its unit in the registry.
- A new rule comes with a case that breaks it: a line in `tests/changes.json`, or an example file listed in `examples/index.json`.
- **Never send real pilot data, a customer's name or licensed values.** Examples are fictional.
- Run the four files `tests/test_*.py` before you send a change.

Contributions are accepted under the Apache License 2.0. Sign off each commit (`git commit -s`) to certify that you have the right to give it, under the [Developer Certificate of Origin 1.1](https://developercertificate.org/).
