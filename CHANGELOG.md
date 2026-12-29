# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.5.5] — 2026-12-30

### Fixed
- **Shapes sit exactly on the matte.** Every imported shape drew half a pixel
  left of and half a pixel above the matte it was fitted to. The JSON counts
  from pixel centres and Nuke's Roto from pixel corners; flat and hierarchical
  imports, B-spline and Bezier, now allow for that. To correct an earlier
  import without re-importing, key the Roto root layer's translate at
  (0.5, -0.5).
- Curves cached by an earlier version are rebuilt.

## [0.5.4] — 2026-12-24

### Fixed
- **JSONs with thinned keys keep their outlines between keys.** A JSON marked
  `"key_interpolation": "linear"` was imported with Nuke's smooth in-betweens,
  which move the outline off the shape between keys. Its keys are now linear.
  It is always imported flat, because its in-betweens are straight on the
  plate, not inside moving camera / pelvis / bone layers. Curves cached for
  such a file by an earlier version are rebuilt. Other JSONs import as before.

## [0.5.3] — 2026-12-21

### Fixed
- **Imported shapes no longer look switched off.** Shapes are hidden outside
  their shot, so importing a shot that starts at 1087 with Nuke on frame 1
  showed nothing. The import now moves the playhead to the first frame with
  shapes when it is outside them, and prints the frame range. A playhead
  already on the shot isn't moved. `build_roto(set_frame_range=False)` leaves
  it alone too.
- A part with no frames no longer adds an empty shape (flat import).
- Curves cached by an earlier version are rebuilt.
- **No streak from a fast-moving shape's blur.** Nuke sizes the Roto node's
  bounding box from the unblurred shapes, so a shape moving fast across its
  edge blurs past the box, and Nuke repeats the cut-off edge row out to the
  frame edge in renders (a strip from a moving head to the top of the frame).
  Every import now adds a `BlackOutside` node after the Roto; connect
  downstream nodes to it.

## [0.5.2] — 2026-11-10

### Fixed
- **Imported shapes draw motion blur.** A new Roto node blurs nothing: its
  motion blur mode is "shape" and every shape's own motion blur is off. Every
  import (legacy, hierarchical and cached) now sets the Roto to global motion
  blur with 16 samples and a 0.5-frame centred shutter (global mode with the
  default 1 sample draws none). The shapes sit at mid-exposure on each frame,
  so a 180-degree centred shutter matches the plate. Set the mode back to
  "shape" to turn it off.

## [0.5.1] — 2026-10-30

### Fixed
- **A part that leaves the frame is hidden until it comes back.** When
  fingers (or any part) go out of frame mid-shot, the JSON has no entry for
  those frames, and the importer only keyed visibility on the frames it
  did have. Nuke holds a visibility key until the next one, so the shape
  stayed on through the gap, drifting between its last and next keys. Every
  missing frame is now keyed hidden, in both legacy and hierarchical
  imports. Undersampled imports are unaffected: undersampling drops
  keyframes but keeps the visibility record, so a thinned-out frame stays
  visible.
- Curves cached by an earlier version are rebuilt.

## [0.5.0] — 2026-10-29

### Added
- **The menu imports a v3 JSON's camera and person transforms.** A JSON with
  `camera` / `persons` data now comes in as a `camera_track → pelvis → body
  part` layer hierarchy, with each shape's knots in its bone's coordinates.
  Every import command does this, Bezier and undersampled ones included. A
  new **flat (no camera/person transforms)** command keeps the old
  plate-pixel import. `build_roto(mode="auto")` makes the same choice.
- Bezier shapes in hierarchical mode.

### Changed
- The hierarchical build runs on `rotobot_nuke.hierarchy.decompose`. The
  camera layer carries the exact homography on its extra matrix, perspective
  included, instead of a translate/rotate/scale approximation. A frame with a
  failed camera solve, missing hips or a missing bone holds the last good
  value instead of jumping to identity. A hierarchy that does not recompose
  the JSON to within 0.05 px falls back to the flat import, with a message.
- Hierarchical imports cached by an earlier version are rebuilt.

## [0.4.2] — 2026-10-29

### Fixed
- `import rotobot_nuke.menu` no longer fails in terminal sessions
  (`nuke -t`, render farm) with `RuntimeError: not in GUI mode`. Outside the
  GUI the module skips menu registration, so an import left in `init.py`
  does not break command-line Nuke. `menu.py` is still the place for it.

## [0.4.1] — 2026-10-27

### Fixed
- **Keys land on the plate's own frame numbers.** JSON frames are numbered
  1..N, and a JSON that records `frame_start` says which plate frame JSON
  frame 1 is. The importer ignored it, so a shot read from `shot.1001.exr`
  was keyed on 1..N with a hide key on frame 0, and had to be shifted by hand
  in the Dope Sheet. Every key now lands on `JSON frame + frame_start - 1`:
  shape knots and Bezier tangents, visibility (the hide keys sit on
  `frame_start - 1` and one past the end), and in `mode="hierarchical"` the
  camera, pelvis and body-part transform keys. The undersampled import keys
  the same way.
- **The project range follows the shot.** When the JSON records
  `frame_start`, `build_roto` sets the project's `last_frame` and then
  `first_frame` to `frame_start .. frame_start + N - 1`. Pass
  `set_frame_range=False` to leave the project alone. A JSON without
  `frame_start` keys 1..N and never touches the range, exactly as before.
- A missing or malformed `frame_start` (a string, a fraction, a negative
  number, a bool, an infinity or a NaN) is treated as absent.
- The import cache key includes `frame_start`, so curves cached on one frame
  numbering are never reused for another.
- **B-spline imports pass through the shape.** Nuke's rotopaint `bspline` is a closed uniform cubic
  B-spline whose control points are not on the curve. Writing the JSON's on-curve points as B-spline
  points pulled every shape inside the matte, up to 10.4 px on real shapes (measured through
  `shape.evaluate`, Nuke 16). In `bspline` mode the importer now writes the control points whose curve
  passes through the points. For shapes the engine fitted as B-splines, that recovers their control
  points exactly.
- **No root offset.** A historical (+1, −1) px root translation put every shape about 1.4 px off.
- The import cache key carries the new curve revision, so earlier cached curves are not reused.

### Added
- `LozengeDoc.frame_start`, plus `rotobot_nuke.reader.json_frame_start` and
  `rotobot_nuke.reader.source_frame_offset`.

## [0.4.0] — 2026-10-09

### Fixed

- **The undersampler's tolerance now actually governs the reduction.** Two
  defects in the articulation metric meant the `fine` / `balanced` / `coarse`
  presets produced *identical* output on the most common motion in roto, and
  the tolerance had no effect at all (#16).

  `rdp_reduction` measured perpendicular distance to the start→end chord *in
  state space*, with no time axis — ignoring that the samples are one per
  video frame and that a host reconstructs a linear ramp *in time* between two
  keyframes. Motion driven by a single time-varying scalar traces a 1-D segment
  back and forth, so every interior sample projected onto the chord with zero
  distance and read as stationary. A rigid forearm swinging ±30° over 48 frames
  varies only in its bone-angle component: it kept 6 keyframes — the two ends
  and the four turning points — at *every* tolerance from 0.5 to 25,
  reconstructing 20.8px out at the wrist on a 4K plate. Pure translation and
  pure uniform deformation failed identically. Monotonic motion was always
  correct, and motion mixing two or more independent modes was fine, which is
  why the real-plate sweep looked healthy.

  Separately, the articulation state vector divided every spatial term by the
  person's body radius to get a dimensionless fraction but left rotation in
  **degrees**. A 1° bone rotation is `0.017` in radians — inside every preset —
  but `1.0` in degrees, ten times outside the coarsest, and whichever component
  is largest governs the vector. Rotation is now carried in radians on the
  hierarchical path, which is commensurate: radians × body radius *is* the arc
  displacement at the body's edge.

### Changed

- **Reduction output changes for anyone already using the presets.** This is a
  behaviour change, not just a bug fix: clips that previously collapsed to
  their extrema now retain the keyframes the tolerance asks for. On the rigid
  ±30° swing: 32 / 14 / 12 keyframes across fine / balanced / coarse, where all
  three previously kept 6. Re-check any saved preset choice.
- The legacy single-tolerance path is deliberately unchanged — its rotation
  term stays in degrees, behind an explicit `angle_radians=False` default,
  because the `TOLERANCE_*` constants (2 / 5 / 10 / 25) were tuned against it.
- The version is now read from `rotobot_nuke.__version__` rather than being
  duplicated in `pyproject.toml`.

### Known issues

- The 4-clip retention figures in `benchmarks/real_results_cross_clip.md` and
  in the `PRESET_*` comments (98.1% / 89.4% / 72.6%) were measured against the
  metric this release replaces and are **stale** — marked as such in both
  places. The sweep needs re-running on the same four plates before those
  percentages are quoted again. The preset *ordering* holds.
- The tolerance bounds the bone-local state vector, while hosts interpolate
  control points in screen space. On a fast rotation the kept keys satisfy the
  angle tolerance exactly, yet the host joins them with a straight line that
  cuts the chord of the arc — on the ±30° swing at `fine`, 2.3px of
  angle-attributable error and a further 10.4px of chord error, matching
  `r*(1-cos(dθ/2))`. So `fine` is not pixel-fine where a limb moves quickly.


## [0.3.0] — 2026-10-08

First PyPI release. Bundles all the work shipped since the v0.1.0
scaffold: the `.nk` curves-knob import cache, the hierarchical
three-transform cascade import mode (issue #279), the v3 reader
(camera + persons blocks) and composed-tolerance undersampler, retuned
`PRESET_*` triples, body-local articulation metric, and the
`rotobot-undersample` CLI with per-level tolerance flags. Full details
below.
### Added — host-agnostic hierarchy core (`rotobot_nuke.hierarchy`, #279)
- `decompose(doc)` splits every knot of a v3 document into
  `plate = T1(T2(T3(local)))`: T1 the camera as the **exact** ECC
  homography (not reduced to an affine — on a real 4K clip the affine
  reduction was off by up to 236 px at the plate corners), T2 the person's
  pelvis in stabilised pixels, T3 the body part (bone pt0 relative to the
  pelvis, plus the bone angle, unwrapped), and the knots and tangent
  handles in bone-local pixels.
- No `nuke` import: the After Effects and Silhouette converters use it.
- Missing or bad data is held at the last good value, never replaced by
  identity or the origin: `ecc-failed` cameras, `identity` cameras after
  the track has started, absent camera/person frames, `pelvis_px == [0,0]`
  and frames without a bone. Holds are listed in `Hierarchy.held`.
- T1 and T2 are keyed on every frame of the range, so a host never
  interpolates a value the knots were not computed with.
- `round_trip_error(doc, hier)` re-composes the hierarchy and reports the
  worst plate-pixel error; writers emit only within
  `ROUND_TRIP_TOLERANCE_PX` (0.05). `corner_pin(H, w, h)` gives the four
  corners that reproduce H in a host's corner-pin transform.
- New fixture `tests/fixtures/v3_real_cut.json`, cut from a real v0.10.0
  run (projective camera, real pelvis track).
- Not yet used by this package's own Nuke importer, whose hierarchical
  mode still uses the affine reduction and treats missing frames as
  identity; moving it onto this core is a follow-up.

### Added — `.nk` curves-knob import cache
- New `rotobot_nuke.cache` module. When `build_roto(..., cache_path=...)`
  is called, the roto's `curves` knob text is written under
  `$XDG_CACHE_HOME/rotobot_nuke/` (default `~/.cache/rotobot_nuke/`) on
  first import; subsequent imports of the same JSON (same mtime, mode,
  curve_type, undersample_tolerance) reload via
  `curves.fromScript(text)` — a measured **188× speedup** on a dense
  323-object UHD plate (82.87s Python-API build → 0.44s cache-load).
- The slow per-knot `Shape.append(AnimControlPoint)` path (where ≥95%
  of build time is spent on dense plates) runs once per unique JSON;
  later imports skip it entirely.
- Any build-parameter or mtime change invalidates automatically.
  Public helpers: `make_key`, `get`, `put`, `invalidate`, `cache_stats`.
- `cache_path` is opt-in; omitting it preserves the pre-cache behaviour
  (no file reads, no file writes).

### Added — v3 reader + hierarchical undersampler (issue #279)
- `rotobot_nuke.reader` now parses the `lozenge_bezier_anim` v3
  additions: top-level `camera` → `CameraFrame` and `persons` → nested
  `PersonFrame`. Both are optional; v2 JSONs still parse with
  `doc.camera is None` and `doc.persons is None`.
- `undersample_doc` grows a hierarchical composed-tolerance path. Pass
  any of `camera_tolerance`, `person_tolerance`, `articulation_tolerance`
  (default to `PRESET_BALANCED` individually) and the function runs
  three sequential RDP passes (camera, person root, articulation) and
  keeps the union of their retained frames per object. The legacy
  single-pass `tolerance=` kwarg still works and is still the default
  when no hierarchical kwarg is passed.
- `TolerancePreset` named-tuple + `PRESET_COARSE` / `PRESET_BALANCED` /
  `PRESET_FINE` ready-made triples. Unpack with `**PRESET_BALANCED._asdict()`.
- Articulation state vector now subtracts the person's pelvis pixel
  position before measuring, so the per-object RDP sees articulation
  only — bone-origin drift from whole-body translation no longer
  dominates.

### Added — v0.1 undersampler (initial)
- `rotobot_nuke.undersample` — RDP keyframe reduction on bone-local
  state vectors. Public API: `undersample_doc(doc, tolerance)`,
  `undersample_object(obj, tolerance)`, `undersample_json(in, out,
  tolerance)`, `rdp_reduction(points, tolerance)`.
- `build_roto(doc, undersample_tolerance=5.0)` kwarg — reduce
  keyframes inline during Nuke import.
- `rotobot-undersample` console script for file-to-file batch use.
- Tolerance preset constants `TOLERANCE_CONSERVATIVE`,
  `TOLERANCE_BALANCED` (default), `TOLERANCE_AGGRESSIVE`,
  `TOLERANCE_VERY_AGGRESSIVE`, picked from a wedge sweep across four
  real UHD/HD production JSONs.
- Nuke menu entries for the balanced + aggressive presets and a
  "prompt for tolerance" variant.

Algorithm ported from the `key_reduction` branch of
[`tokgan_silhouette_import`](https://github.com/samhodge-aiml/tokgan_silhouette_import/tree/key_reduction)
(MIT); re-shaped to operate on `LozengeDoc` in memory rather than
file-to-file.

## [0.1.0] — 2026-10-07

### Added
- `rotobot_nuke.reader.load_json(path, *, resolution=None)` — pure Python parser
  for the `lozenge_bezier_anim` schema (v1 + v2). No `nuke` import; testable
  without a Nuke license.
- `rotobot_nuke.importer.build_roto(doc, *, roto_name, curve_type, set_project_fps)`
  — turns a parsed `LozengeDoc` into a Nuke `Roto` node with proper hierarchy
  (person → body → side → part, with per-finger grouping for hands).
- `rotobot_nuke.menu` — Nuke menu hook `File → Import → Rotobot JSON…`.
- `MissingResolutionError` raised when a v1 JSON (no `resolution`/`width`/`height`
  fields) is loaded without an explicit `resolution=(w, h)` kwarg. **The importer
  no longer silently falls back to Nuke's project `format`** — the artist's
  project settings do not have to match the plate.

### Fixed
- Y-flip resolution policy now never silently uses the wrong value (prior
  behaviour fell through to `nuke.root()["format"].value().height()` and, if
  that missed, produced `None` with no error).
- Duplicate `shape.name = …; part_layer.append(shape)` emission that attached
  every shape twice to its parent layer.
