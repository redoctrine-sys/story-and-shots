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
developed in December 2026 and first exercised in the Mount St. Helens
v1/v2 and Peraliya 2004 productions. Status note: the documentary mode
itself ran end-to-end in those productions, but the rhythm-and-motion
standards added in 1.1.0 — the PETA-GERAK and SKEMA-GERAK motion
treatments and the §3a rhythm rules — are marked **[T]** in the skill:
derived from production findings, not yet proven in a full production
run.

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
  subcommands) for documentary-mode plans, including the schema-2 rhythm
  and asset-repetition checks.
- `scripts/peta_gerak.py` — deterministic PETA-GERAK map-motion renderer:
  renders a moving map from one structured spec JSON over real geographic
  data (Natural Earth + OpenStreetMap), with a per-series locked theme;
  motion is interpolation over the spec's `beats` array (fly-to, route
  draw-on from real route geometry, fly-along, spotlight dimming, marker
  drop, label callouts).

## Version history

- **1.2.0** (2026-12-05) — documentary-mode standards items 4–8, hardened by the Peraliya v2 production and its human-gate rounds: (4) a radius/zone schema must mark and label its centre point; (5) the wide→close zoom order is checked on *every* map shot, not only the first; (6) a procedural schema must pass the read test — a viewer seeing only the diagram can state what it depicts; (7) neighbouring labels on range/comparison graphics must be staggered, with the OCR gate's stacked-text blind spot stated honestly and an eye check kept mandatory; (8) a satellite base (Sentinel-2 cloudless by EOX, CC BY 4.0, credit always on screen) is the default for location beats and map shots, with a route-contrast sub-rule (bright red-orange route lines with a dark halo over satellite texture). The full map-motion reference ships as `references/peta-gerak.md` with a worked spec example, and the satellite pipeline lands in the scripts (`peta_gerak.py` satellite base + `siapkan_satelit.py`); `rencana_cek.py` and the St. Helens example are updated to match.
- **1.1.0** (2026-12-03) — documentary-mode second round, from a
  three-lens review of the family's own productions: new §3a rhythm &
  motion planning (`gerak` / `peran_ritme` plan columns, bimodal rhythm
  targets [T], PETA/SKEMA default to `bangun` — a still map or schema now
  needs a written reason; new `rencana_cek.py` lint codes for
  `versi_skema: 2`, and the St. Helens example is upgraded to schema 2);
  card/map text hygiene (safe-margin standard, internal codes banned from
  viewer-facing text); asset repetition budget fields (`aset_ref` /
  `crop_detail`, `aset-ulang` lint); a 10-point ILUSTRASI execution
  standard [T]; reference-band targets (`pita-acuan-<kanal>.json`) as a
  target source; and the new `scripts/peta_gerak.py` map-motion renderer.
  The PETA-GERAK / SKEMA-GERAK motion treatments are marked [T]: not yet
  proven in a full production.
- **1.0.0** (2026-12-03) — initial release of this repository: the MIT base
  skill plus our documentary mode with the PETA, PETA-GERAK, SKEMA, and
  SKEMA-GERAK execution standards, the worked example, and the plan linter.

## License

MIT for the base skill — see `LICENSE`. The documentary-mode additions are
released under the same MIT terms as the base they extend.
