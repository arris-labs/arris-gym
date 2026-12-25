# Architecture decision records

One file per decision, numbered `NNNN-<slug>.md`, never edited after
acceptance — a change of mind is a new ADR that supersedes the old one.
Format: Context, Decision, Consequences, Alternatives considered. An ADR
whose design was informed by CadQuery's source names the file or module read,
so provenance is auditable (`PROVENANCE.md`, SEED.md §8).

The decisions taken at kickoff live in `SEED.md` §9 and are not repeated
here; the first ADR is the first decision taken *after* the seed. Open at
kickoff, each closed by an ADR (SEED.md §10.8): the C2 fidelity target;
mesh-based vs. exact IoU as the default until `classify_points` lands; the
reward weights and τ; how CadQuery's string selectors map onto arris's
selection when they are ambiguous on curved faces; whether B-Rep descriptions
for the own benchmark are exact or quantised; which open base model the
training cycle starts from.

| # | Title | Status |
|---|---|---|
| [0001](0001-a-program-runs-on-a-fresh-model-in-a-forked-process.md) | A program runs on a fresh model in a forked process | accepted |
| [0002](0002-the-program-worker-is-pid-1-of-its-own-namespaces-under-a-warden.md) | The program worker is PID 1 of its own namespaces, under a warden | accepted |
| [0003](0003-the-census-parses-a-program-and-counts-what-it-writes.md) | The census parses a program and counts what it writes | accepted |
| [0004](0004-the-oracle-worker-execs-the-oracle-interpreter-inside-a-program-worker.md) | The oracle worker execs the oracle's interpreter inside a program worker | accepted |
| [0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md) | The agreement tolerance is set from a calibration set held to closed forms | accepted |
| [0006](0006-a-fidelity-row-is-classed-by-its-statuses-or-by-a-verdict.md) | A fidelity row is classed by its two statuses, or by a verdict | accepted |
| [0007](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md) | A `cq` Workplane is a frozen stack over `arris.build`, its result one solid | accepted |
| [0008](0008-the-iou-is-exact-where-the-kernel-answers-and-sampled-on-a-jittered-grid-elsewhere.md) | The IoU is exact where the kernel answers, and sampled on a jittered grid elsewhere | accepted |
| [0009](0009-the-surface-term-is-a-seeded-nearest-sample-distance-under-a-tau-five-times-its-noise-floor.md) | The surface term is a seeded nearest-sample distance, under a τ five times its noise floor | accepted |
| [0010](0010-the-field-metrics-agree-with-benchcads-scorer-within-a-floor-and-a-tenth.md) | The field metrics agree with BenchCAD's scorer within a voxel tolerance of 0.04, and a Chamfer floor of 2.0 plus a tenth | accepted |
| [0011](0011-a-target-is-the-oracles-step-read-in-a-step-worker-and-committed.md) | A target is the oracle's STEP, read in a step worker and committed | accepted |
| [0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md) | Reach is decided statically from the subset's declarations | accepted |
| [0013](0013-an-oracle-zygote-imports-cadquery-once-and-wards-a-child-per-program.md) | An oracle zygote imports CadQuery once and wards a child per program | accepted |
| [0014](0014-the-fidelity-target-is-a-reach-of-85-percent-on-benchcad-and-all-of-cad-recode.md) | The fidelity target is a reach of 85% on BenchCAD and all of CAD-Recode | accepted |
| [0015](0015-a-cq-result-is-the-last-shown-value-then-result-then-r.md) | A `cq` result is the last shown value, then `result`, then `r` | accepted |
| [0016](0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md) | A `cq` compound is one solid whose body holds a shell per piece | accepted |
| [0017](0017-a-cq-axis-selector-ranks-faces-by-their-centre-of-mass-and-places-a-plane-only-on-a-planar-face.md) | A `cq` axis selector ranks faces by their centre of mass, and places a plane only on a planar face | accepted |
| [0018](0018-a-cq-bore-cuts-cadquerys-pieces-at-every-point-in-one-call.md) | A `cq` bore cuts CadQuery's pieces at every point, in one call | accepted |
| [0019](0019-a-cq-array-stacks-cadquerys-points-and-a-blind-cut-extrudes-the-pending-sketch-and-cuts-it-in-one-call.md) | A `cq` array stacks CadQuery's points, and a blind cut extrudes the pending sketch and cuts it in one call | accepted |
| [0020](0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md) | A `cq` edge selection ranks edges by their centre of mass, and a blend passes over seams in one call | accepted |
| [0021](0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md) | An arris bump moves the recorded arris version, not the reward's | accepted |
| [0022](0022-a-cq-face-key-is-arriss-centre-of-mass-and-faces-of-one-surface-that-share-an-edge-are-one-face.md) | A `cq` face key is arris's centre of mass, and faces of one surface that share an edge are one face | accepted |
| [0023](0023-a-cq-sketch-extrudes-as-an-ordered-fold-of-prisms.md) | A `cq` sketch extrudes as an ordered fold of prisms | accepted |
| [0024](0024-a-cq-through-cut-sweeps-placed-profiles-past-the-stock.md) | A `cq` through cut sweeps placed profiles past the stock | accepted |
| [0025](0025-a-vertex-blends-corner-patch-is-each-kernels-own.md) | A vertex blend's corner patch is each kernel's own | accepted |
| [0026](0026-a-cq-loft-pairs-world-placed-sections-before-smoothing.md) | A `cq` loft pairs world-placed sections before smoothing | accepted |
| [0027](0027-a-cq-draft-uses-slant-length-and-offset-sections.md) | A `cq` draft uses slant length and offset sections | accepted |
| [0028](0028-a-cq-mirror-joins-a-half-outline-in-its-drawing-plane.md) | A `cq` mirror joins a half outline in its drawing plane | accepted |
| [0029](0029-a-cq-shell-uses-sharp-offsets-where-arc-joins-stay-sharp.md) | A `cq` shell uses sharp offsets where arc joins stay sharp | accepted |
| [0030](0030-c2-fidelity-replays-committed-oracle-reports.md) | C2 fidelity replays committed oracle reports | accepted |
| [0031](0031-calibrate-the-benchcad-slice-score-deadline.md) | Calibrate the BenchCAD slice score deadline | accepted |
| [0032](0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md) | Freeze BenchCAD Vision2Code targets from the pinned regrader's export helper | accepted |
| [0033](0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md) | Capture matched Vision2Code predictions with stateless API calls | accepted |
| [0034](0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md) | Aggregate matched Vision2Code grades over frozen inputs | accepted |
| [0035](0035-expand-the-matched-benchcad-vision2code-comparison.md) | Expand the matched BenchCAD Vision2Code comparison | accepted |
| [0036](0036-compare-two-prompts-on-the-pinned-qwen-model.md) | Compare two prompts on the pinned Qwen model | accepted |
| [0037](0037-cq-translate-moves-the-current-solid-in-world-coordinates.md) | `cq` translate moves the current solid in world coordinates | accepted |
| [0038](0038-cq-box-centering-uses-the-local-workplane-axes.md) | `cq` box centering uses the local workplane axes | accepted |
| [0039](0039-cq-solid-cylinders-are-placed-in-world-coordinates.md) | `cq.Solid` cylinders are placed in world coordinates | accepted |
| [0040](0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md) | `cq.Workplane.clean` unifies selection on the current solid | accepted |
| [0041](0041-cq-val-reads-the-current-solid-and-bounds-are-in-world-coordinates.md) | `cq` val reads the current solid and bounds are in world coordinates | accepted |
| [0042](0042-cq-solid-scale-copies-about-the-world-origin.md) | `cq` solid scale copies about the world origin | accepted |
| [0043](0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md) | `cq.Workplane.rotate` turns the current solid about a world line | accepted |
| [0044](0044-cq-plane-sets-an-explicit-drawing-plane.md) | `cq.Plane` sets an explicit drawing plane | accepted |
| [0045](0045-cq-solid-cones-revolve-a-world-space-profile.md) | `cq.Solid` cones revolve a world-space profile | accepted |
| [0046](0046-cq-solid-clean-unifies-edge-selection-when-wrapped.md) | `cq.Solid.clean` unifies edge selection when wrapped | accepted |
| [0047](0047-cq-standalone-polygon-wires-are-closed-in-xz.md) | `cq` standalone polygon wires are closed in XZ | accepted |
| [0048](0048-admit-verified-compound-step-targets.md) | Admit verified compound STEP targets | accepted |
| [0049](0049-calibrate-the-benchcad-compound-target-replay-deadline.md) | Calibrate the BenchCAD compound target replay deadline | accepted |
| [0050](0050-checker-failures-preserve-the-diagnostic-body.md) | Checker failures preserve the diagnostic body | accepted |
| [0051](0051-freeze-complete-cad-recode-references-and-seeded-clouds.md) | Freeze complete CAD-Recode references and seeded clouds | accepted |
| [0052](0052-calibrate-the-cad-recode-reference-replay-deadline.md) | Calibrate the CAD-Recode reference replay deadline | accepted |
| [0053](0053-grade-cad-recode-predictions-in-the-reference-frame.md) | Grade CAD-Recode predictions in the reference frame | accepted |
| [0054](0054-reduce-cad-recode-mesh-volumes-exactly.md) | Reduce CAD-Recode mesh volumes exactly | accepted |
| [0055](0055-calibrate-the-cad-recode-model-replay-deadlines.md) | Calibrate the CAD-Recode model replay deadlines | accepted |
| [0056](0056-split-the-offline-gate-into-fixed-pytest-groups.md) | Split the offline gate into fixed pytest groups | accepted |
| [0057](0057-bound-and-replay-benchcad-vision2code-retries.md) | Bound and replay BenchCAD Vision2Code retries | accepted |
| [0058](0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md) | Freeze Cadrille clouds and grade in the reference frame | accepted |
| [0059](0059-calibrate-the-cadrille-replay-deadlines.md) | Pin the Cadrille replay deadlines and Manifold build | accepted |
| [0060](0060-preserve-binary64-reconstruction-parameters.md) | Preserve binary64 reconstruction parameters | accepted |
| [0061](0061-grade-proven-reconstruction-boundary-agreement.md) | Grade proven reconstruction boundary agreement. [ADR-0062](0062-defer-cylinder-grading-with-rounded-angular-trims.md) supersedes the vertical cylinder proof. | accepted |
| [0062](0062-defer-cylinder-grading-with-rounded-angular-trims.md) | Defer cylinder grading with rounded angular trims | accepted |
| [0063](0063-grade-proved-cylinder-boundaries.md) | Grade proved cylinder boundaries | accepted |
| [0064](0064-grade-proved-two-bore-plates.md) | Grade proved two-bore plates | accepted |
