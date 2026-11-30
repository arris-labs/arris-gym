# Vision2Code standalone cylinder replay evidence

`replay.json` records the Gym and comparison digests and all-record
aggregates for the 11 arms before and after the cylinder lift. Each arm's
input digest binds the official IDs to the frozen tasks, predictions and
upstream grades. The frozen tasks and predictions carry their licences.

Each `changed` key is an official record ID within its arm. All 28 control
rows had an upstream score and Gym reward −1.0, with `unsupported_api` at
`cq.Solid` in the program stage. Each entry gives the prediction hash, body
hashes, exact Gym score, statuses and original upstream voxel IoU for the
row after the lift. The per-row score omits its version record, which is
bound by the full Gym digest. Each arm also records its first blockers
among upstream-scored records that remain unpaired.

The control artifacts at `71cce02` reproduce the committed box-centering
digests on x86-64 and aarch64. The local cylinder replay at `8071bf8` used
arris 0.12.0, reward version 1, four workers and a 60 s score deadline.
[Control artifacts](../box-centered/ci.md#reviewed-revision) ·
[Replay results](../../../../docs/reports/benchcad-vision2code-cq-solid.md) ·
[Verification command](../../../../tools/benchcad/README.md#standalone-cylinder-replay)
