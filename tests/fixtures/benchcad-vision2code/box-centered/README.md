# Vision2Code box-centering replay evidence

`replay.json` records all 11 arm digests, the unchanged input hashes, and
the exact score and blocker for each changed record. Each `changed` key is
an official record ID within its arm. Every changed row's translation
control has `unsupported_api` on the box centering tuple at the program
stage and reward −1.0. The file also counts the first blockers among all
upstream-scored records that remain unpaired in each arm.

The translation CI replay at `c80f48cc` reproduces the committed
translation record. The local box-centering replay at `6843ec1` used four
workers, arris 0.12.0 and a 60 s score deadline. The box-centering CI replays
at `c4a97e1` matched its Gym and comparison JSON byte-for-byte on x86-64
and aarch64. The frozen task and prediction files carry their respective
licences. The fixture hashes bind each record to those files and its
frozen upstream grade.
[Translation CI evidence](../translate/ci.md) ·
[Box-centering CI evidence](ci.md) ·
[Replay results](../../../../docs/reports/benchcad-vision2code-box-centered.md) ·
[Verification command](../../../../tools/benchcad/README.md#box-centering-replay)
