# BenchCAD Vision2Code Qwen prompt probe

Comparison digest `880c1d3efae608b1fac3ee2792f00eafa5c9a5ce6a48be4bb639d88d5bab1bd7`.

BenchCAD centers each tessellated body at its own bounding-box center and scales its own longest axis to 1 before voxelization. Gym geometry IoU uses the bodies in their original coordinates.

All-task means include every record. Paired means include scores of zero.
Useful pairs have positive upstream and Gym voxel IoU.

Confirmation gate **failed**. Compact gained 0 upstream IoU ten-thousandths across 30 tasks (minimum 15000).
Positive-upstream paired scores cover 0 distinct candidate body digests (minimum 6) and 0 of 3 families.

## Default prompt

Gym digest `ec74b7beaae1128f76ae1c520ed1f6893ddd0cabb74b6fc3937fadb8ad14e152`.

### Overall

30 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 30
- Parse outcomes · missing 0, blank 0, ok 2, syntax 28, timeout 0, crash 0
- Generated tokens · records 30, total 54776
- Stop reasons · eos 4, token cap 26, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 30, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 28, runtime 0, unsupported api 2, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 28, runtime 0, unsupported api 2, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 30, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 16 distinct among 30 with a digest. Repeated · `2c146e5f39d9bdbe626769f881d54236f793386b45ea65ed05d7aa7550d328f2` 2, `44312cdb88f24d0410027ce498e8485d2dcce8e4546f09ff0d9171a95b609737` 2, `6829d7ba532a521c65c967048fb070d96353933ebb8efa315555e6f6acb15755` 2, `ba5b1c1670c235acb7436a6b178e0011e34f0ca7e488daaedffaa6676f847a34` 3, `dec9d3b6f52ba3cbdabc112fed10b2d328511115b64bde1aa8cbd3a60fcf9850` 9, `f5ae933f360096054f76bb25b98569bee48015d89db90e784e424668f851cf40` 2
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

### lobed_knob

10 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 10
- Parse outcomes · missing 0, blank 0, ok 0, syntax 10, timeout 0, crash 0
- Generated tokens · records 10, total 17627
- Stop reasons · eos 2, token cap 8, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 10, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 10, runtime 0, unsupported api 0, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 10, runtime 0, unsupported api 0, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 10, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 9 distinct among 10 with a digest. Repeated · `f5ae933f360096054f76bb25b98569bee48015d89db90e784e424668f851cf40` 2
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

### phone_stand

10 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 10
- Parse outcomes · missing 0, blank 0, ok 0, syntax 10, timeout 0, crash 0
- Generated tokens · records 10, total 20480
- Stop reasons · eos 0, token cap 10, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 10, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 10, runtime 0, unsupported api 0, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 10, runtime 0, unsupported api 0, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 10, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 2 distinct among 10 with a digest. Repeated · `44312cdb88f24d0410027ce498e8485d2dcce8e4546f09ff0d9171a95b609737` 2, `dec9d3b6f52ba3cbdabc112fed10b2d328511115b64bde1aa8cbd3a60fcf9850` 8
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

### venturi_tube

10 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 10
- Parse outcomes · missing 0, blank 0, ok 2, syntax 8, timeout 0, crash 0
- Generated tokens · records 10, total 16669
- Stop reasons · eos 2, token cap 8, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 10, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 8, runtime 0, unsupported api 2, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 8, runtime 0, unsupported api 2, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 10, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 6 distinct among 10 with a digest. Repeated · `2c146e5f39d9bdbe626769f881d54236f793386b45ea65ed05d7aa7550d328f2` 2, `6829d7ba532a521c65c967048fb070d96353933ebb8efa315555e6f6acb15755` 2, `ba5b1c1670c235acb7436a6b178e0011e34f0ca7e488daaedffaa6676f847a34` 3
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

| Official record ID | Prediction | Parse | Generated tokens | Stop | Upstream outcome | Upstream voxel IoU | Gym program status | Gym score status | Gym stage | Gym original-coordinate IoU | Gym voxel IoU | Gym reward |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ` "lobed_knob_001098_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_002911_s20260505" ` | program | syntax | 481 | eos | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_005851_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_006797_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_007888_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_008148_s20260505" ` | program | syntax | 762 | eos | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_008476_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_008970_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_009650_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_011510_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_000985_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_003541_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_004217_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_004478_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_004697_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_005924_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_007788_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_007980_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_009177_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "phone_stand_010322_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_000123_s20260507" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_000483_s20260507" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_000887_s20260505" ` | program | ok | 229 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_001886_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_002456_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_002867_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_006562_s20260505" ` | program | ok | 56 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_006810_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_006884_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_009069_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |

## Compact prompt

Gym digest `c6a98f4f229a4c248ce0992bb8cbefe2206435fcdae51d2b9fbdfe0a6bcef221`.

### Overall

30 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 30
- Parse outcomes · missing 0, blank 0, ok 26, syntax 4, timeout 0, crash 0
- Generated tokens · records 30, total 26814
- Stop reasons · eos 21, token cap 9, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 30, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 4, runtime 1, unsupported api 25, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 4, runtime 1, unsupported api 25, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 30, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 29 distinct among 30 with a digest. Repeated · `c4f322dbd8a4c70e802a29d73038b118dd2120988ad088fa4b6db2697d8e944a` 2
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

### lobed_knob

10 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 10
- Parse outcomes · missing 0, blank 0, ok 9, syntax 1, timeout 0, crash 0
- Generated tokens · records 10, total 7131
- Stop reasons · eos 8, token cap 2, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 10, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 1, runtime 0, unsupported api 9, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 1, runtime 0, unsupported api 9, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 10, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 10 distinct among 10 with a digest. Repeated · —
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

### phone_stand

10 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 10
- Parse outcomes · missing 0, blank 0, ok 10, syntax 0, timeout 0, crash 0
- Generated tokens · records 10, total 8471
- Stop reasons · eos 8, token cap 2, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 10, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 0, runtime 0, unsupported api 10, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 0, runtime 0, unsupported api 10, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 10, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 10 distinct among 10 with a digest. Repeated · —
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

### venturi_tube

10 tasks.

- Upstream scored zero IoU · 0
- Upstream mean voxel iou all · 0.000000
- Gym mean reward all · -1.000000
- Prediction outcomes · missing 0, blank 0, generation failed 0, extraction failed 0, program 10
- Parse outcomes · missing 0, blank 0, ok 7, syntax 3, timeout 0, crash 0
- Generated tokens · records 10, total 11212
- Stop reasons · eos 5, token cap 5, unexpected 0, unavailable 0
- Upstream outcomes · missing 0, blank 0, export error 10, timeout 0, crash 0, scored 0
- Gym program statuses · ok 0, syntax 3, runtime 1, unsupported api 6, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym score statuses · ok 0, syntax 3, runtime 1, unsupported api 6, arris refusal 0, checker fail 0, timeout 0, crash 0
- Gym stages · none 0, program 10, target 0, scoring 0
- Paired scores · records 0, useful 0, upstream iou —, gym voxel iou —, gym original iou —, gym reward —
- Program hashes · 9 distinct among 10 with a digest. Repeated · `c4f322dbd8a4c70e802a29d73038b118dd2120988ad088fa4b6db2697d8e944a` 2
- Candidate digests · 0 distinct among 0 with a digest. Repeated · —
- Upstream timeouts · none
- Gym timeouts · none

| Official record ID | Prediction | Parse | Generated tokens | Stop | Upstream outcome | Upstream voxel IoU | Gym program status | Gym score status | Gym stage | Gym original-coordinate IoU | Gym voxel IoU | Gym reward |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ` "lobed_knob_001098_s20260505" ` | program | ok | 436 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_002911_s20260505" ` | program | ok | 378 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_005851_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "lobed_knob_006797_s20260505" ` | program | ok | 234 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_007888_s20260505" ` | program | ok | 420 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_008148_s20260505" ` | program | ok | 585 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_008476_s20260505" ` | program | ok | 544 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_008970_s20260505" ` | program | ok | 217 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_009650_s20260505" ` | program | ok | 2048 | token_cap | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "lobed_knob_011510_s20260505" ` | program | ok | 221 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_000985_s20260505" ` | program | ok | 727 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_003541_s20260505" ` | program | ok | 636 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_004217_s20260505" ` | program | ok | 2048 | token_cap | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_004478_s20260505" ` | program | ok | 389 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_004697_s20260505" ` | program | ok | 515 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_005924_s20260505" ` | program | ok | 285 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_007788_s20260505" ` | program | ok | 2048 | token_cap | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_007980_s20260505" ` | program | ok | 755 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_009177_s20260505" ` | program | ok | 621 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "phone_stand_010322_s20260505" ` | program | ok | 447 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_000123_s20260507" ` | program | syntax | 337 | eos | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_000483_s20260507" ` | program | ok | 141 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_000887_s20260505" ` | program | ok | 141 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_001886_s20260505" ` | program | ok | 2048 | token_cap | export_error | 0.0000 | runtime | runtime | program | — | — | -1.000000 |
| ` "venturi_tube_002456_s20260505" ` | program | ok | 2048 | token_cap | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_002867_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_006562_s20260505" ` | program | ok | 141 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_006810_s20260505" ` | program | syntax | 2048 | token_cap | export_error | 0.0000 | syntax | syntax | program | — | — | -1.000000 |
| ` "venturi_tube_006884_s20260505" ` | program | ok | 212 | eos | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
| ` "venturi_tube_009069_s20260505" ` | program | ok | 2048 | token_cap | export_error | 0.0000 | unsupported_api | unsupported_api | program | — | — | -1.000000 |
