# Contributing

Contributions come in under the project's licence, GPL-3.0-or-later, and are signed off
with the Developer Certificate of Origin: add `Signed-off-by: Your Name <you@example.com>`
to each commit (`git commit -s`). That line says you wrote the change, or have the right
to submit it under this licence (https://developercertificate.org).

- Every source file starts with two lines:
  `SPDX-License-Identifier: GPL-3.0-or-later` and `Copyright (C) 2026 Dennis Godowsky`
  (contributors keep their own copyright on their changes and may add a line).
- Run the tests before sending anything: `python -m pytest` (see [docs/TESTING.md](docs/TESTING.md)).
- A change to what a slider does is a change to every saved `.phph` file. Say so in
  [CHANGELOG.md](CHANGELOG.md), and don't make it casually. Old edits must keep their look.
- A new dependency needs its licence read and added to [THIRD-PARTY.md](THIRD-PARTY.md).
  It must be compatible with GPL-3.0-or-later (no GPL-2.0-only code, no "non-commercial" terms).
- Healing, filling and cloning need a patent check first. Say which paper or project a method
  comes from. Don't copy AGPL code. See [docs/LICENSING.md](docs/LICENSING.md).
- Record why, not only what, in [docs/DECISIONS.md](docs/DECISIONS.md) when you change a
  design decision.
