# story-and-shots

**Story and Shots** (skill name `story-and-shots`) — plan a video like a
production: beats, shot lists, storyboards, and review gates, with a
fast-track for simple jobs. Two planning modes: AI-generation planning, and
a **documentary mode** that locks each shot's visual source class (archive
still, data artifact, map, schema, generated illustration) from a locked
script before footage search begins.

The base skill is written in English; the documentary-mode reference
(`references/mode-dokumenter.md`) is written in Bahasa Indonesia.

## Provenance and license note

This repository is based on the `story-and-shots` skill from the MIT-licensed
[svenkatreddy/universal-video-skills](https://github.com/svenkatreddy/universal-video-skills)
bundle; the original MIT license is preserved in `LICENSE`.

The **documentary mode and its execution standards are our own additions on
top of that MIT base**: `references/mode-dokumenter.md` (documentary beat
types, the locked visual-class vocabulary, the honesty rules, and the
execution standards for maps — PETA and the PETA-GERAK motion treatment —
schemas — SKEMA and SKEMA-GERAK — and data delivery), the worked St. Helens
example (`references/contoh-st-helens.md` + `references/contoh-shot-plan-st-helens.json`),
and the plan linter (`scripts/rencana_cek.py`). Those additions were
developed and production-tested in December 2026 (Mount St. Helens v1/v2,
Peraliya 2004).

## Contents

- `SKILL.md` — the skill: the planning workflow, beats, shot lists,
  storyboards, review gates, fast-track rules.
- `references/beats-and-shot-lists.md` — beat writing and shot-list craft.
- `references/storyboard.md` — storyboard method.
- `references/quality-gates.md` — review gates for planned productions.
- `references/mode-dokumenter.md` — documentary mode: beat types
  (LOKASI/DATA/RANGKAIAN/ADEGAN/TOKOH/DOKUMEN), the visual class locked at
  plan time, recurring devices, the PETA / PETA-GERAK / SKEMA / SKEMA-GERAK
  execution standards, and the efficiency rules (the shot plan JSON is the
  single structured interface between pipeline stages).
- `references/contoh-st-helens.md` + `references/contoh-shot-plan-st-helens.json`
  — a complete worked documentary example.
- `scripts/rencana_cek.py` — stdlib-only shot-plan linter (`lint` + `skema`
  subcommands) for documentary-mode plans.

## Version history

- **1.0.0** (2026-12-03) — initial release of this repository: the MIT base
  skill plus our documentary mode with the PETA, PETA-GERAK, SKEMA, and
  SKEMA-GERAK execution standards, the worked example, and the plan linter.

## License

MIT for the base skill — see `LICENSE`. The documentary-mode additions are
released under the same MIT terms as the base they extend.
