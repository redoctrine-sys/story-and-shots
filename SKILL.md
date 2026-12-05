---
name: story-and-shots
description: "Plan video like a production: beats, shot lists, storyboards, review gates, and a fast-track for simple jobs. Two modes: AI-generation planning, and a documentary mode that locks each shot's visual source class (archive still, data artifact, map, schema, generated illustration) from a locked script before footage search begins. Use when a video needs more than one shot, or when generations keep drifting off-story."
---

# Story and Shots

A single good prompt makes a good clip. A good video needs something else:
structure. AI generators make shots; they don't make sequences. The sequence
is your job, and it gets planned before anyone touches a prompt.

## The workflow

1. **Beat it out.** Break the story into beats: one line each, each a change
   in the story (`references/beats-and-shot-lists.md`). If you can't list the
   beats, you don't have a story yet.
2. **Shot-list every beat.** One beat is usually one to three shots. Each shot
   gets a shot-brief (`../video-prompt-craft/`). No shot exists without a
   brief; no brief exists without a beat.
3. **Board it (for anything complex).** Sketch the sequence visually
   (`references/storyboard.md`). Storyboards catch screen-direction flips and
   pacing problems that text hides.
4. **Gate it.** Run the quality gates (`references/quality-gates.md`): style
   proof first, asset lock before generation, beat cards that each carry one
   clear visual change. Max two revision rounds per gate, then move on.
5. **Fast-track the simple stuff.** One product shot, one establishing clip?
   Skip the ceremony (`quality-gates.md` has the short path). Process should
   scale down, not just up.

## Documentary mode

When the video's visuals are **sourced and assembled** rather than generated
shot by shot — archive/data documentaries in the script-forge →
footage-finder → video-creator chain — plan with
`references/mode-dokumenter.md` instead of the generation workflow above.
The difference is one decision, made earlier: every shot's **visual source
class is locked in the plan**, from the narration line's content type
(location, data, event sequence, scene, person, document), before any
footage search starts. Data artifacts are always the original file, never
redrawn; location beats default to maps; recurring diagrams (timelines)
are registered devices that return with progress at every new event.

Output is a single `shot_plan.json` contract, gated by
`scripts/rencana_cek.py` (`lint` must pass before footage-finder sees it).
Worked example: `references/contoh-st-helens.md`.

Documentary mode also plans **rhythm and motion** (§3a of
`references/mode-dokumenter.md`): each shot carries `gerak` (diam / kamera /
isi / bangun / parallax) and `peran_ritme` (biasa / hold / montase); maps and
schemas default to being built in step with narration (`bangun`), and static
is legal only with a written reason. PETA-GERAK / SKEMA-GERAK are [T]
(hypotheses, not yet proven in a production that passed G-HUMAN); classes,
devices and lint are proven on St. Helens. (perbaikan C2/A1-A3-A4, 2026-12-03)

Documentary mode also plans **reconstructions** (Rute REKONSTRUKSI in
`references/mode-dokumenter.md`): beats whose event, mechanism, or space
must be rebuilt because no footage of it exists or can be reached are
planned as named reconstruction shots with one of two engines —
PARALLAX-2.5D for flat material (photos/illustrations) or THREEJS-3D for
scenes in space (orbiting camera, acting objects) — with a locked honesty
label and a per-shot `rekonstruksi` spec field. The route is [T]:
capability-proven on short test clips, not yet in a production that
passed G-HUMAN. (rekonstruksi v1, 2026-12-03)

Documentary planning is **tool-aware** (Sadar-alat in
`references/mode-dokumenter.md`): every shot names its concrete execution
method from the chain's real capability inventory (`metode`: FOOTAGE-CARI,
PETA-VEKTOR / PETA-GERAK / PETA-SATELIT, SKEMA-GERAK, PARALLAX-2.5D,
THREEJS-3D, GEMINI-GENERATE, …) and who actually executes it
(`pengeksekusi`) — GEMINI-GENERATE is always executed by agen perencana's
browser hand, never assumed to be runnable by a production agent. A plan
with an unnamed method on any shot is incomplete (lint `tanpa-metode`).
(user order, 2026-12-03 21:51)

Documentary mode also binds five **map and schema execution standards**
(user decisions, 2026-12-04, from the Peraliya v2 G-HUMAN review; they
continue the same rule set whose items 1–3 live in video-creator §3,
"Uji klaim & disiplin catatan QC"):

4. **SKEMA radius/zona — titik pusat wajib.** Any graphic that shows a
   radius or a zone must mark and label its **centre point** — the anchor
   the geometry refers to. Geometry without a marked centre anchor does
   not pass.
5. **PETA-GERAK — zoom order checked on every map shot.** The
   wide → close zoom sequence (region first, then descend to the site)
   is verified on **every** map shot, not only the first map shot of a
   production. A map shot that opens on an in-between framing — regional
   context unreadable, subject not yet readable — is a deviation.
6. **SKEMA — uji baca (the read test).** A procedural schema must pass
   the **read test**: a viewer who sees only the diagram, without the
   narration, can state what it depicts. Every drawn element corresponds
   to a named part of the mechanism; empty or decorative elements = fail.
7. **SKEMA range/comparison charts — staggered labels.** Labels of
   neighbouring values on a range or comparison graphic must be
   staggered (two heights and/or leader lines); colliding labels = not
   deliverable. Honest note: the automated `tabrakan-zona` gate
   currently has a blind spot (OCR merges stacked text into a single
   box), so an **eye check on every data graphic remains mandatory**
   until that gate is fixed.
8. **PETA — satellite base by default.** The satellite base
   (Sentinel-2 cloudless by EOX, CC BY 4.0, its credit line always
   on screen) is the **default base** for location beats and map
   shots. A diagram-vector base is used only when (a) the satellite
   view at the needed zoom is too noisy or unreadable, or (b) the
   shot's content is itself schematic (radius, cross-section,
   diagram) — a schematic overlay may still sit on top of the
   satellite base when it stays readable. Google Maps/Earth tiles
   are **never** used (licence).
   **Sub-rule — satellite contrast for routes.** On a satellite
   base, route lines and motion markers along a route use a
   **striking colour that contrasts against the ground** (bright
   red-orange, with a dark edge/halo where needed) — the route
   must read instantly. Thin white or muted lines over satellite
   texture do not pass.

## Rules that don't bend

- **Story first, prompts second.** A shot list written before any generation
  beats ten brilliant prompts generated in random order.
- **Every shot earns its place.** If removing a shot changes nothing, remove
  it. AI video tempts you to keep generating; editing is the skill.
- **Plan the joins.** Shots don't just sit next to each other. They cut.
  Note the transition or match cut per join in the shot list, or the assembly
  stage inherits a mess.
- **Budget the seconds.** Total runtime divided by shot count is your
  per-shot budget. A 60-second video at 8 seconds a clip is eight shots max.
  Plan eight, not fifteen.
- **Lock assets before generating.** Characters, products, key props get
  registered (`../character-consistency/`) before the first generation, not
  after the third reshoot.
