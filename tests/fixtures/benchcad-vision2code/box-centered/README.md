# Vision2Code box-centering replay evidence

`replay.json` records all 11 arm digests, the unchanged input hashes, and
the exact score and blocker for each changed record. Each `changed` key is
an official record ID within its arm. Every changed row's translation
control has `unsupported_api` on the box centering tuple at the program
stage and reward −1.0. The file also counts the first blockers among all
upstream-scored records that remain unpaired in each arm.

The translation control is the x86-64 replay artifact at `c80f48cc` and
reproduces the committed translation record. The new artifact is the
local x86-64 replay at `6843ec1` with four workers, arris 0.12.0 and a
60 s score deadline. The frozen task and prediction files carry their
respective licences. The fixture hashes bind each record to those files
and its frozen upstream grade.
[Translation CI evidence](../translate/ci.md) ·
[Replay results](../../../../docs/reports/benchcad-vision2code-box-centered.md) ·
[Verification command](../../../../tools/benchcad/README.md#box-centering-replay)
