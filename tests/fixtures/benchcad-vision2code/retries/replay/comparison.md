# BenchCAD Vision2Code retries

Every budget retains all original tasks. A stopped task carries its last outcome forward.
Upstream all-task voxel IoU assigns zero to failures. A scored zero can form a pair.

| Group | Retry budget | Tasks | Upstream outcomes | Scored zeros | Mean upstream IoU | Gym program statuses | Gym score statuses | Mean Gym reward |
|---|---:|---:|---|---:|---:|---|---|---:|
| All | 0 | 300 | `scored` 298, `export_error` 1, `timeout` 1 | 26 | 0.468299 | `ok` 289, `unsupported_api` 4, `arris_refusal` 7 | `ok` 289, `unsupported_api` 4, `arris_refusal` 7 | 0.186135 |
| All | 1 | 300 | `scored` 298, `export_error` 1, `timeout` 1 | 24 | 0.471220 | `ok` 296, `unsupported_api` 3, `arris_refusal` 1 | `ok` 296, `unsupported_api` 3, `arris_refusal` 1 | 0.204130 |
| All | 2 | 300 | `scored` 298, `export_error` 1, `timeout` 1 | 24 | 0.471242 | `ok` 298, `unsupported_api` 2 | `ok` 298, `unsupported_api` 2 | 0.210591 |
| All | 3 | 300 | `scored` 298, `export_error` 1, `timeout` 1 | 24 | 0.471242 | `ok` 298, `unsupported_api` 2 | `ok` 298, `unsupported_api` 2 | 0.210591 |
| expansion / gpt-6.1-terra | 0 | 90 | `scored` 89, `timeout` 1 | 8 | 0.328324 | `ok` 87, `arris_refusal` 3 | `ok` 87, `arris_refusal` 3 | 0.207598 |
| expansion / gpt-6.1-terra | 1 | 90 | `scored` 89, `timeout` 1 | 7 | 0.337958 | `ok` 89, `arris_refusal` 1 | `ok` 89, `arris_refusal` 1 | 0.223168 |
| expansion / gpt-6.1-terra | 2 | 90 | `scored` 89, `timeout` 1 | 7 | 0.338031 | `ok` 90 | `ok` 90 | 0.231130 |
| expansion / gpt-6.1-terra | 3 | 90 | `scored` 89, `timeout` 1 | 7 | 0.338031 | `ok` 90 | `ok` 90 | 0.231130 |
| expansion / gpt-6.1-terra / lobed_knob | 0 | 30 | `scored` 29, `timeout` 1 | 5 | 0.664127 | `ok` 30 | `ok` 30 | 0.292128 |
| expansion / gpt-6.1-terra / lobed_knob | 1 | 30 | `scored` 29, `timeout` 1 | 5 | 0.664127 | `ok` 30 | `ok` 30 | 0.292128 |
| expansion / gpt-6.1-terra / lobed_knob | 2 | 30 | `scored` 29, `timeout` 1 | 5 | 0.664127 | `ok` 30 | `ok` 30 | 0.292128 |
| expansion / gpt-6.1-terra / lobed_knob | 3 | 30 | `scored` 29, `timeout` 1 | 5 | 0.664127 | `ok` 30 | `ok` 30 | 0.292128 |
| expansion / gpt-6.1-terra / phone_stand | 0 | 30 | `scored` 30 | 0 | 0.172357 | `ok` 29, `arris_refusal` 1 | `ok` 29, `arris_refusal` 1 | 0.198504 |
| expansion / gpt-6.1-terra / phone_stand | 1 | 30 | `scored` 30 | 0 | 0.172273 | `ok` 29, `arris_refusal` 1 | `ok` 29, `arris_refusal` 1 | 0.198504 |
| expansion / gpt-6.1-terra / phone_stand | 2 | 30 | `scored` 30 | 0 | 0.172493 | `ok` 30 | `ok` 30 | 0.222388 |
| expansion / gpt-6.1-terra / phone_stand | 3 | 30 | `scored` 30 | 0 | 0.172493 | `ok` 30 | `ok` 30 | 0.222388 |
| expansion / gpt-6.1-terra / venturi_tube | 0 | 30 | `scored` 30 | 3 | 0.148490 | `ok` 28, `arris_refusal` 2 | `ok` 28, `arris_refusal` 2 | 0.132163 |
| expansion / gpt-6.1-terra / venturi_tube | 1 | 30 | `scored` 30 | 2 | 0.177473 | `ok` 30 | `ok` 30 | 0.178874 |
| expansion / gpt-6.1-terra / venturi_tube | 2 | 30 | `scored` 30 | 2 | 0.177473 | `ok` 30 | `ok` 30 | 0.178874 |
| expansion / gpt-6.1-terra / venturi_tube | 3 | 30 | `scored` 30 | 2 | 0.177473 | `ok` 30 | `ok` 30 | 0.178874 |
| expansion / gpt-6.2-astra | 0 | 90 | `scored` 90 | 1 | 0.665737 | `ok` 89, `arris_refusal` 1 | `ok` 89, `arris_refusal` 1 | 0.214614 |
| expansion / gpt-6.2-astra | 1 | 90 | `scored` 90 | 1 | 0.665737 | `ok` 90 | `ok` 90 | 0.222673 |
| expansion / gpt-6.2-astra | 2 | 90 | `scored` 90 | 1 | 0.665737 | `ok` 90 | `ok` 90 | 0.222673 |
| expansion / gpt-6.2-astra | 3 | 90 | `scored` 90 | 1 | 0.665737 | `ok` 90 | `ok` 90 | 0.222673 |
| expansion / gpt-6.2-astra / lobed_knob | 0 | 30 | `scored` 30 | 1 | 0.917340 | `ok` 29, `arris_refusal` 1 | `ok` 29, `arris_refusal` 1 | 0.200985 |
| expansion / gpt-6.2-astra / lobed_knob | 1 | 30 | `scored` 30 | 1 | 0.917340 | `ok` 30 | `ok` 30 | 0.225161 |
| expansion / gpt-6.2-astra / lobed_knob | 2 | 30 | `scored` 30 | 1 | 0.917340 | `ok` 30 | `ok` 30 | 0.225161 |
| expansion / gpt-6.2-astra / lobed_knob | 3 | 30 | `scored` 30 | 1 | 0.917340 | `ok` 30 | `ok` 30 | 0.225161 |
| expansion / gpt-6.2-astra / phone_stand | 0 | 30 | `scored` 30 | 0 | 0.484993 | `ok` 30 | `ok` 30 | 0.234444 |
| expansion / gpt-6.2-astra / phone_stand | 1 | 30 | `scored` 30 | 0 | 0.484993 | `ok` 30 | `ok` 30 | 0.234444 |
| expansion / gpt-6.2-astra / phone_stand | 2 | 30 | `scored` 30 | 0 | 0.484993 | `ok` 30 | `ok` 30 | 0.234444 |
| expansion / gpt-6.2-astra / phone_stand | 3 | 30 | `scored` 30 | 0 | 0.484993 | `ok` 30 | `ok` 30 | 0.234444 |
| expansion / gpt-6.2-astra / venturi_tube | 0 | 30 | `scored` 30 | 0 | 0.594877 | `ok` 30 | `ok` 30 | 0.208415 |
| expansion / gpt-6.2-astra / venturi_tube | 1 | 30 | `scored` 30 | 0 | 0.594877 | `ok` 30 | `ok` 30 | 0.208415 |
| expansion / gpt-6.2-astra / venturi_tube | 2 | 30 | `scored` 30 | 0 | 0.594877 | `ok` 30 | `ok` 30 | 0.208415 |
| expansion / gpt-6.2-astra / venturi_tube | 3 | 30 | `scored` 30 | 0 | 0.594877 | `ok` 30 | `ok` 30 | 0.208415 |
| lobed_knob | 0 | 100 | `scored` 99, `timeout` 1 | 19 | 0.728523 | `ok` 99, `arris_refusal` 1 | `ok` 99, `arris_refusal` 1 | 0.233306 |
| lobed_knob | 1 | 100 | `scored` 99, `timeout` 1 | 19 | 0.728523 | `ok` 100 | `ok` 100 | 0.240559 |
| lobed_knob | 2 | 100 | `scored` 99, `timeout` 1 | 19 | 0.728523 | `ok` 100 | `ok` 100 | 0.240559 |
| lobed_knob | 3 | 100 | `scored` 99, `timeout` 1 | 19 | 0.728523 | `ok` 100 | `ok` 100 | 0.240559 |
| matched / gpt-6-luna | 0 | 30 | `scored` 29, `export_error` 1 | 14 | 0.023310 | `ok` 23, `unsupported_api` 4, `arris_refusal` 3 | `ok` 23, `unsupported_api` 4, `arris_refusal` 3 | -0.032209 |
| matched / gpt-6-luna | 1 | 30 | `scored` 29, `export_error` 1 | 13 | 0.023620 | `ok` 27, `unsupported_api` 3 | `ok` 27, `unsupported_api` 3 | 0.076860 |
| matched / gpt-6-luna | 2 | 30 | `scored` 29, `export_error` 1 | 13 | 0.023620 | `ok` 28, `unsupported_api` 2 | `ok` 28, `unsupported_api` 2 | 0.117587 |
| matched / gpt-6-luna | 3 | 30 | `scored` 29, `export_error` 1 | 13 | 0.023620 | `ok` 28, `unsupported_api` 2 | `ok` 28, `unsupported_api` 2 | 0.117587 |
| matched / gpt-6-luna / lobed_knob | 0 | 10 | `scored` 10 | 10 | 0.000000 | `ok` 10 | `ok` 10 | 0.194118 |
| matched / gpt-6-luna / lobed_knob | 1 | 10 | `scored` 10 | 10 | 0.000000 | `ok` 10 | `ok` 10 | 0.194118 |
| matched / gpt-6-luna / lobed_knob | 2 | 10 | `scored` 10 | 10 | 0.000000 | `ok` 10 | `ok` 10 | 0.194118 |
| matched / gpt-6-luna / lobed_knob | 3 | 10 | `scored` 10 | 10 | 0.000000 | `ok` 10 | `ok` 10 | 0.194118 |
| matched / gpt-6-luna / phone_stand | 0 | 10 | `scored` 9, `export_error` 1 | 1 | 0.048140 | `ok` 8, `unsupported_api` 1, `arris_refusal` 1 | `ok` 8, `unsupported_api` 1, `arris_refusal` 1 | 0.010604 |
| matched / gpt-6-luna / phone_stand | 1 | 10 | `scored` 10 | 1 | 0.052170 | `ok` 9, `unsupported_api` 1 | `ok` 9, `unsupported_api` 1 | 0.079886 |
| matched / gpt-6-luna / phone_stand | 2 | 10 | `scored` 10 | 1 | 0.052170 | `ok` 10 | `ok` 10 | 0.202067 |
| matched / gpt-6-luna / phone_stand | 3 | 10 | `scored` 10 | 1 | 0.052170 | `ok` 10 | `ok` 10 | 0.202067 |
| matched / gpt-6-luna / venturi_tube | 0 | 10 | `scored` 10 | 3 | 0.021790 | `arris_refusal` 2, `unsupported_api` 3, `ok` 5 | `arris_refusal` 2, `unsupported_api` 3, `ok` 5 | -0.301350 |
| matched / gpt-6-luna / venturi_tube | 1 | 10 | `scored` 9, `export_error` 1 | 2 | 0.018690 | `ok` 8, `unsupported_api` 2 | `ok` 8, `unsupported_api` 2 | -0.043425 |
| matched / gpt-6-luna / venturi_tube | 2 | 10 | `scored` 9, `export_error` 1 | 2 | 0.018690 | `ok` 8, `unsupported_api` 2 | `ok` 8, `unsupported_api` 2 | -0.043425 |
| matched / gpt-6-luna / venturi_tube | 3 | 10 | `scored` 9, `export_error` 1 | 2 | 0.018690 | `ok` 8, `unsupported_api` 2 | `ok` 8, `unsupported_api` 2 | -0.043425 |
| matched / gpt-6.1-terra | 0 | 30 | `scored` 30 | 1 | 0.377373 | `ok` 30 | `ok` 30 | 0.216787 |
| matched / gpt-6.1-terra | 1 | 30 | `scored` 30 | 1 | 0.377373 | `ok` 30 | `ok` 30 | 0.216787 |
| matched / gpt-6.1-terra | 2 | 30 | `scored` 30 | 1 | 0.377373 | `ok` 30 | `ok` 30 | 0.216787 |
| matched / gpt-6.1-terra | 3 | 30 | `scored` 30 | 1 | 0.377373 | `ok` 30 | `ok` 30 | 0.216787 |
| matched / gpt-6.1-terra / lobed_knob | 0 | 10 | `scored` 10 | 1 | 0.784230 | `ok` 10 | `ok` 10 | 0.264100 |
| matched / gpt-6.1-terra / lobed_knob | 1 | 10 | `scored` 10 | 1 | 0.784230 | `ok` 10 | `ok` 10 | 0.264100 |
| matched / gpt-6.1-terra / lobed_knob | 2 | 10 | `scored` 10 | 1 | 0.784230 | `ok` 10 | `ok` 10 | 0.264100 |
| matched / gpt-6.1-terra / lobed_knob | 3 | 10 | `scored` 10 | 1 | 0.784230 | `ok` 10 | `ok` 10 | 0.264100 |
| matched / gpt-6.1-terra / phone_stand | 0 | 10 | `scored` 10 | 0 | 0.116370 | `ok` 10 | `ok` 10 | 0.209165 |
| matched / gpt-6.1-terra / phone_stand | 1 | 10 | `scored` 10 | 0 | 0.116370 | `ok` 10 | `ok` 10 | 0.209165 |
| matched / gpt-6.1-terra / phone_stand | 2 | 10 | `scored` 10 | 0 | 0.116370 | `ok` 10 | `ok` 10 | 0.209165 |
| matched / gpt-6.1-terra / phone_stand | 3 | 10 | `scored` 10 | 0 | 0.116370 | `ok` 10 | `ok` 10 | 0.209165 |
| matched / gpt-6.1-terra / venturi_tube | 0 | 10 | `scored` 10 | 0 | 0.231520 | `ok` 10 | `ok` 10 | 0.177097 |
| matched / gpt-6.1-terra / venturi_tube | 1 | 10 | `scored` 10 | 0 | 0.231520 | `ok` 10 | `ok` 10 | 0.177097 |
| matched / gpt-6.1-terra / venturi_tube | 2 | 10 | `scored` 10 | 0 | 0.231520 | `ok` 10 | `ok` 10 | 0.177097 |
| matched / gpt-6.1-terra / venturi_tube | 3 | 10 | `scored` 10 | 0 | 0.231520 | `ok` 10 | `ok` 10 | 0.177097 |
| matched / gpt-6.2-astra | 0 | 30 | `scored` 30 | 1 | 0.688363 | `ok` 30 | `ok` 30 | 0.207350 |
| matched / gpt-6.2-astra | 1 | 30 | `scored` 30 | 1 | 0.688363 | `ok` 30 | `ok` 30 | 0.207350 |
| matched / gpt-6.2-astra | 2 | 30 | `scored` 30 | 1 | 0.688363 | `ok` 30 | `ok` 30 | 0.207350 |
| matched / gpt-6.2-astra | 3 | 30 | `scored` 30 | 1 | 0.688363 | `ok` 30 | `ok` 30 | 0.207350 |
| matched / gpt-6.2-astra / lobed_knob | 0 | 10 | `scored` 10 | 1 | 0.893860 | `ok` 10 | `ok` 10 | 0.202251 |
| matched / gpt-6.2-astra / lobed_knob | 1 | 10 | `scored` 10 | 1 | 0.893860 | `ok` 10 | `ok` 10 | 0.202251 |
| matched / gpt-6.2-astra / lobed_knob | 2 | 10 | `scored` 10 | 1 | 0.893860 | `ok` 10 | `ok` 10 | 0.202251 |
| matched / gpt-6.2-astra / lobed_knob | 3 | 10 | `scored` 10 | 1 | 0.893860 | `ok` 10 | `ok` 10 | 0.202251 |
| matched / gpt-6.2-astra / phone_stand | 0 | 10 | `scored` 10 | 0 | 0.479700 | `ok` 10 | `ok` 10 | 0.211513 |
| matched / gpt-6.2-astra / phone_stand | 1 | 10 | `scored` 10 | 0 | 0.479700 | `ok` 10 | `ok` 10 | 0.211513 |
| matched / gpt-6.2-astra / phone_stand | 2 | 10 | `scored` 10 | 0 | 0.479700 | `ok` 10 | `ok` 10 | 0.211513 |
| matched / gpt-6.2-astra / phone_stand | 3 | 10 | `scored` 10 | 0 | 0.479700 | `ok` 10 | `ok` 10 | 0.211513 |
| matched / gpt-6.2-astra / venturi_tube | 0 | 10 | `scored` 10 | 0 | 0.691530 | `ok` 10 | `ok` 10 | 0.208287 |
| matched / gpt-6.2-astra / venturi_tube | 1 | 10 | `scored` 10 | 0 | 0.691530 | `ok` 10 | `ok` 10 | 0.208287 |
| matched / gpt-6.2-astra / venturi_tube | 2 | 10 | `scored` 10 | 0 | 0.691530 | `ok` 10 | `ok` 10 | 0.208287 |
| matched / gpt-6.2-astra / venturi_tube | 3 | 10 | `scored` 10 | 0 | 0.691530 | `ok` 10 | `ok` 10 | 0.208287 |
| matched / gpt-6.2-sol | 0 | 30 | `scored` 30 | 1 | 0.611763 | `ok` 30 | `ok` 30 | 0.202781 |
| matched / gpt-6.2-sol | 1 | 30 | `scored` 30 | 1 | 0.611763 | `ok` 30 | `ok` 30 | 0.202781 |
| matched / gpt-6.2-sol | 2 | 30 | `scored` 30 | 1 | 0.611763 | `ok` 30 | `ok` 30 | 0.202781 |
| matched / gpt-6.2-sol | 3 | 30 | `scored` 30 | 1 | 0.611763 | `ok` 30 | `ok` 30 | 0.202781 |
| matched / gpt-6.2-sol / lobed_knob | 0 | 10 | `scored` 10 | 1 | 0.862740 | `ok` 10 | `ok` 10 | 0.193258 |
| matched / gpt-6.2-sol / lobed_knob | 1 | 10 | `scored` 10 | 1 | 0.862740 | `ok` 10 | `ok` 10 | 0.193258 |
| matched / gpt-6.2-sol / lobed_knob | 2 | 10 | `scored` 10 | 1 | 0.862740 | `ok` 10 | `ok` 10 | 0.193258 |
| matched / gpt-6.2-sol / lobed_knob | 3 | 10 | `scored` 10 | 1 | 0.862740 | `ok` 10 | `ok` 10 | 0.193258 |
| matched / gpt-6.2-sol / phone_stand | 0 | 10 | `scored` 10 | 0 | 0.323370 | `ok` 10 | `ok` 10 | 0.211739 |
| matched / gpt-6.2-sol / phone_stand | 1 | 10 | `scored` 10 | 0 | 0.323370 | `ok` 10 | `ok` 10 | 0.211739 |
| matched / gpt-6.2-sol / phone_stand | 2 | 10 | `scored` 10 | 0 | 0.323370 | `ok` 10 | `ok` 10 | 0.211739 |
| matched / gpt-6.2-sol / phone_stand | 3 | 10 | `scored` 10 | 0 | 0.323370 | `ok` 10 | `ok` 10 | 0.211739 |
| matched / gpt-6.2-sol / venturi_tube | 0 | 10 | `scored` 10 | 0 | 0.649180 | `ok` 10 | `ok` 10 | 0.203345 |
| matched / gpt-6.2-sol / venturi_tube | 1 | 10 | `scored` 10 | 0 | 0.649180 | `ok` 10 | `ok` 10 | 0.203345 |
| matched / gpt-6.2-sol / venturi_tube | 2 | 10 | `scored` 10 | 0 | 0.649180 | `ok` 10 | `ok` 10 | 0.203345 |
| matched / gpt-6.2-sol / venturi_tube | 3 | 10 | `scored` 10 | 0 | 0.649180 | `ok` 10 | `ok` 10 | 0.203345 |
| phone_stand | 0 | 100 | `scored` 99, `export_error` 1 | 1 | 0.293963 | `ok` 97, `unsupported_api` 1, `arris_refusal` 2 | `ok` 97, `unsupported_api` 1, `arris_refusal` 2 | 0.194187 |
| phone_stand | 1 | 100 | `scored` 100 | 1 | 0.294341 | `ok` 98, `unsupported_api` 1, `arris_refusal` 1 | `ok` 98, `unsupported_api` 1, `arris_refusal` 1 | 0.201115 |
| phone_stand | 2 | 100 | `scored` 100 | 1 | 0.294407 | `ok` 100 | `ok` 100 | 0.220498 |
| phone_stand | 3 | 100 | `scored` 100 | 1 | 0.294407 | `ok` 100 | `ok` 100 | 0.220498 |
| venturi_tube | 0 | 100 | `scored` 100 | 6 | 0.382412 | `arris_refusal` 4, `unsupported_api` 3, `ok` 93 | `arris_refusal` 4, `unsupported_api` 3, `ok` 93 | 0.130911 |
| venturi_tube | 1 | 100 | `scored` 99, `export_error` 1 | 4 | 0.390797 | `ok` 98, `unsupported_api` 2 | `ok` 98, `unsupported_api` 2 | 0.170717 |
| venturi_tube | 2 | 100 | `scored` 99, `export_error` 1 | 4 | 0.390797 | `ok` 98, `unsupported_api` 2 | `ok` 98, `unsupported_api` 2 | 0.170717 |
| venturi_tube | 3 | 100 | `scored` 99, `export_error` 1 | 4 | 0.390797 | `ok` 98, `unsupported_api` 2 | `ok` 98, `unsupported_api` 2 | 0.170717 |

| Group | Retry budget | Paired / tasks | Useful / tasks | Paired upstream IoU | Paired Gym voxel IoU | Paired Gym original-coordinate IoU | Paired Gym reward | Change in upstream all-task IoU | Change in Gym all-task reward |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 0 | 288/300 | 266/300 | 0.482866 | 0.516740 | 0.027128 | 0.219264 | +0.000000 | +0.000000 |
| All | 1 | 295/300 | 271/300 | 0.478365 | 0.511845 | 0.026484 | 0.218803 | +0.002921 | +0.017996 |
| All | 2 | 297/300 | 273/300 | 0.475896 | 0.509147 | 0.026306 | 0.218805 | +0.002943 | +0.024457 |
| All | 3 | 297/300 | 273/300 | 0.475896 | 0.509147 | 0.026306 | 0.218805 | +0.002943 | +0.024457 |
| expansion / gpt-6.1-terra | 0 | 86/90 | 80/90 | 0.341515 | 0.373606 | 0.050977 | 0.232460 | +0.000000 | +0.000000 |
| expansion / gpt-6.1-terra | 1 | 88/90 | 81/90 | 0.343634 | 0.376807 | 0.049819 | 0.231738 | +0.009633 | +0.015570 |
| expansion / gpt-6.1-terra | 2 | 89/90 | 82/90 | 0.341829 | 0.374629 | 0.049259 | 0.231566 | +0.009707 | +0.023531 |
| expansion / gpt-6.1-terra | 3 | 89/90 | 82/90 | 0.341829 | 0.374629 | 0.049259 | 0.231566 | +0.009707 | +0.023531 |
| expansion / gpt-6.1-terra / lobed_knob | 0 | 29/30 | 24/30 | 0.687028 | 0.792720 | 0.138113 | 0.295572 | +0.000000 | +0.000000 |
| expansion / gpt-6.1-terra / lobed_knob | 1 | 29/30 | 24/30 | 0.687028 | 0.792720 | 0.138113 | 0.295572 | +0.000000 | +0.000000 |
| expansion / gpt-6.1-terra / lobed_knob | 2 | 29/30 | 24/30 | 0.687028 | 0.792720 | 0.138113 | 0.295572 | +0.000000 | +0.000000 |
| expansion / gpt-6.1-terra / lobed_knob | 3 | 29/30 | 24/30 | 0.687028 | 0.792720 | 0.138113 | 0.295572 | +0.000000 | +0.000000 |
| expansion / gpt-6.1-terra / phone_stand | 0 | 29/30 | 29/30 | 0.172131 | 0.172132 | 0.012844 | 0.222590 | +0.000000 | +0.000000 |
| expansion / gpt-6.1-terra / phone_stand | 1 | 29/30 | 29/30 | 0.172131 | 0.172132 | 0.012844 | 0.222590 | -0.000083 | +0.000000 |
| expansion / gpt-6.1-terra / phone_stand | 2 | 30/30 | 30/30 | 0.172493 | 0.172495 | 0.012416 | 0.222388 | +0.000137 | +0.023884 |
| expansion / gpt-6.1-terra / phone_stand | 3 | 30/30 | 30/30 | 0.172493 | 0.172495 | 0.012416 | 0.222388 | +0.000137 | +0.023884 |
| expansion / gpt-6.1-terra / venturi_tube | 0 | 28/30 | 27/30 | 0.159096 | 0.148193 | 0.000225 | 0.177318 | +0.000000 | +0.000000 |
| expansion / gpt-6.1-terra / venturi_tube | 1 | 30/30 | 28/30 | 0.177473 | 0.172610 | 0.000210 | 0.178874 | +0.028983 | +0.046710 |
| expansion / gpt-6.1-terra / venturi_tube | 2 | 30/30 | 28/30 | 0.177473 | 0.172610 | 0.000210 | 0.178874 | +0.028983 | +0.046710 |
| expansion / gpt-6.1-terra / venturi_tube | 3 | 30/30 | 28/30 | 0.177473 | 0.172610 | 0.000210 | 0.178874 | +0.028983 | +0.046710 |
| expansion / gpt-6.2-astra | 0 | 89/90 | 88/90 | 0.661981 | 0.657333 | 0.024287 | 0.222644 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra | 1 | 90/90 | 89/90 | 0.665737 | 0.660431 | 0.024017 | 0.222673 | +0.000000 | +0.008059 |
| expansion / gpt-6.2-astra | 2 | 90/90 | 89/90 | 0.665737 | 0.660431 | 0.024017 | 0.222673 | +0.000000 | +0.008059 |
| expansion / gpt-6.2-astra | 3 | 90/90 | 89/90 | 0.665737 | 0.660431 | 0.024017 | 0.222673 | +0.000000 | +0.008059 |
| expansion / gpt-6.2-astra / lobed_knob | 0 | 29/30 | 28/30 | 0.914490 | 0.912476 | 0.045718 | 0.225156 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / lobed_knob | 1 | 30/30 | 29/30 | 0.917340 | 0.913264 | 0.044194 | 0.225161 | +0.000000 | +0.024176 |
| expansion / gpt-6.2-astra / lobed_knob | 2 | 30/30 | 29/30 | 0.917340 | 0.913264 | 0.044194 | 0.225161 | +0.000000 | +0.024176 |
| expansion / gpt-6.2-astra / lobed_knob | 3 | 30/30 | 29/30 | 0.917340 | 0.913264 | 0.044194 | 0.225161 | +0.000000 | +0.024176 |
| expansion / gpt-6.2-astra / phone_stand | 0 | 30/30 | 30/30 | 0.484993 | 0.485000 | 0.027858 | 0.234444 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / phone_stand | 1 | 30/30 | 30/30 | 0.484993 | 0.485000 | 0.027858 | 0.234444 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / phone_stand | 2 | 30/30 | 30/30 | 0.484993 | 0.485000 | 0.027858 | 0.234444 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / phone_stand | 3 | 30/30 | 30/30 | 0.484993 | 0.485000 | 0.027858 | 0.234444 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / venturi_tube | 0 | 30/30 | 30/30 | 0.594877 | 0.583029 | 0.000000 | 0.208415 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / venturi_tube | 1 | 30/30 | 30/30 | 0.594877 | 0.583029 | 0.000000 | 0.208415 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / venturi_tube | 2 | 30/30 | 30/30 | 0.594877 | 0.583029 | 0.000000 | 0.208415 | +0.000000 | +0.000000 |
| expansion / gpt-6.2-astra / venturi_tube | 3 | 30/30 | 30/30 | 0.594877 | 0.583029 | 0.000000 | 0.208415 | +0.000000 | +0.000000 |
| lobed_knob | 0 | 98/100 | 79/100 | 0.733187 | 0.840596 | 0.066437 | 0.241208 | +0.000000 | +0.000000 |
| lobed_knob | 1 | 99/100 | 80/100 | 0.735882 | 0.841560 | 0.065766 | 0.241047 | +0.000000 | +0.007253 |
| lobed_knob | 2 | 99/100 | 80/100 | 0.735882 | 0.841560 | 0.065766 | 0.241047 | +0.000000 | +0.007253 |
| lobed_knob | 3 | 99/100 | 80/100 | 0.735882 | 0.841560 | 0.065766 | 0.241047 | +0.000000 | +0.007253 |
| matched / gpt-6-luna | 0 | 23/30 | 11/30 | 0.019735 | 0.280965 | 0.001228 | 0.197118 | +0.000000 | +0.000000 |
| matched / gpt-6-luna | 1 | 27/30 | 14/30 | 0.023578 | 0.247047 | 0.001046 | 0.196511 | +0.000310 | +0.109069 |
| matched / gpt-6-luna | 2 | 28/30 | 15/30 | 0.024175 | 0.239636 | 0.001011 | 0.197414 | +0.000310 | +0.149796 |
| matched / gpt-6-luna | 3 | 28/30 | 15/30 | 0.024175 | 0.239636 | 0.001011 | 0.197414 | +0.000310 | +0.149796 |
| matched / gpt-6-luna / lobed_knob | 0 | 10/10 | 0/10 | 0.000000 | 0.598116 | 0.000000 | 0.194118 | +0.000000 | +0.000000 |
| matched / gpt-6-luna / lobed_knob | 1 | 10/10 | 0/10 | 0.000000 | 0.598116 | 0.000000 | 0.194118 | +0.000000 | +0.000000 |
| matched / gpt-6-luna / lobed_knob | 2 | 10/10 | 0/10 | 0.000000 | 0.598116 | 0.000000 | 0.194118 | +0.000000 | +0.000000 |
| matched / gpt-6-luna / lobed_knob | 3 | 10/10 | 0/10 | 0.000000 | 0.598116 | 0.000000 | 0.194118 | +0.000000 | +0.000000 |
| matched / gpt-6-luna / phone_stand | 0 | 8/10 | 7/10 | 0.045775 | 0.045774 | 0.003530 | 0.200755 | +0.000000 | +0.000000 |
| matched / gpt-6-luna / phone_stand | 1 | 9/10 | 8/10 | 0.053489 | 0.053491 | 0.003138 | 0.199874 | +0.004030 | +0.069282 |
| matched / gpt-6-luna / phone_stand | 2 | 10/10 | 9/10 | 0.052170 | 0.052094 | 0.002830 | 0.202067 | +0.004030 | +0.191463 |
| matched / gpt-6-luna / phone_stand | 3 | 10/10 | 9/10 | 0.052170 | 0.052094 | 0.002830 | 0.202067 | +0.004030 | +0.191463 |
| matched / gpt-6-luna / venturi_tube | 0 | 5/10 | 4/10 | 0.017540 | 0.022967 | 0.000000 | 0.197300 | +0.000000 | +0.000000 |
| matched / gpt-6-luna / venturi_tube | 1 | 8/10 | 6/10 | 0.019400 | 0.025962 | 0.000000 | 0.195719 | -0.003100 | +0.257925 |
| matched / gpt-6-luna / venturi_tube | 2 | 8/10 | 6/10 | 0.019400 | 0.025962 | 0.000000 | 0.195719 | -0.003100 | +0.257925 |
| matched / gpt-6-luna / venturi_tube | 3 | 8/10 | 6/10 | 0.019400 | 0.025962 | 0.000000 | 0.195719 | -0.003100 | +0.257925 |
| matched / gpt-6.1-terra | 0 | 30/30 | 29/30 | 0.377373 | 0.396181 | 0.036614 | 0.216787 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra | 1 | 30/30 | 29/30 | 0.377373 | 0.396181 | 0.036614 | 0.216787 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra | 2 | 30/30 | 29/30 | 0.377373 | 0.396181 | 0.036614 | 0.216787 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra | 3 | 30/30 | 29/30 | 0.377373 | 0.396181 | 0.036614 | 0.216787 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / lobed_knob | 0 | 10/10 | 9/10 | 0.784230 | 0.860384 | 0.106642 | 0.264100 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / lobed_knob | 1 | 10/10 | 9/10 | 0.784230 | 0.860384 | 0.106642 | 0.264100 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / lobed_knob | 2 | 10/10 | 9/10 | 0.784230 | 0.860384 | 0.106642 | 0.264100 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / lobed_knob | 3 | 10/10 | 9/10 | 0.784230 | 0.860384 | 0.106642 | 0.264100 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / phone_stand | 0 | 10/10 | 10/10 | 0.116370 | 0.116399 | 0.003045 | 0.209165 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / phone_stand | 1 | 10/10 | 10/10 | 0.116370 | 0.116399 | 0.003045 | 0.209165 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / phone_stand | 2 | 10/10 | 10/10 | 0.116370 | 0.116399 | 0.003045 | 0.209165 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / phone_stand | 3 | 10/10 | 10/10 | 0.116370 | 0.116399 | 0.003045 | 0.209165 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / venturi_tube | 0 | 10/10 | 10/10 | 0.231520 | 0.211758 | 0.000154 | 0.177097 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / venturi_tube | 1 | 10/10 | 10/10 | 0.231520 | 0.211758 | 0.000154 | 0.177097 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / venturi_tube | 2 | 10/10 | 10/10 | 0.231520 | 0.211758 | 0.000154 | 0.177097 | +0.000000 | +0.000000 |
| matched / gpt-6.1-terra / venturi_tube | 3 | 10/10 | 10/10 | 0.231520 | 0.211758 | 0.000154 | 0.177097 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra | 0 | 30/30 | 29/30 | 0.688363 | 0.692764 | 0.004688 | 0.207350 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra | 1 | 30/30 | 29/30 | 0.688363 | 0.692764 | 0.004688 | 0.207350 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra | 2 | 30/30 | 29/30 | 0.688363 | 0.692764 | 0.004688 | 0.207350 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra | 3 | 30/30 | 29/30 | 0.688363 | 0.692764 | 0.004688 | 0.207350 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / lobed_knob | 0 | 10/10 | 9/10 | 0.893860 | 0.925025 | 0.011326 | 0.202251 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / lobed_knob | 1 | 10/10 | 9/10 | 0.893860 | 0.925025 | 0.011326 | 0.202251 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / lobed_knob | 2 | 10/10 | 9/10 | 0.893860 | 0.925025 | 0.011326 | 0.202251 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / lobed_knob | 3 | 10/10 | 9/10 | 0.893860 | 0.925025 | 0.011326 | 0.202251 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / phone_stand | 0 | 10/10 | 10/10 | 0.479700 | 0.479703 | 0.002737 | 0.211513 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / phone_stand | 1 | 10/10 | 10/10 | 0.479700 | 0.479703 | 0.002737 | 0.211513 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / phone_stand | 2 | 10/10 | 10/10 | 0.479700 | 0.479703 | 0.002737 | 0.211513 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / phone_stand | 3 | 10/10 | 10/10 | 0.479700 | 0.479703 | 0.002737 | 0.211513 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / venturi_tube | 0 | 10/10 | 10/10 | 0.691530 | 0.673563 | 0.000000 | 0.208287 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / venturi_tube | 1 | 10/10 | 10/10 | 0.691530 | 0.673563 | 0.000000 | 0.208287 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / venturi_tube | 2 | 10/10 | 10/10 | 0.691530 | 0.673563 | 0.000000 | 0.208287 | +0.000000 | +0.000000 |
| matched / gpt-6.2-astra / venturi_tube | 3 | 10/10 | 10/10 | 0.691530 | 0.673563 | 0.000000 | 0.208287 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol | 0 | 30/30 | 29/30 | 0.611763 | 0.635261 | 0.000000 | 0.202781 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol | 1 | 30/30 | 29/30 | 0.611763 | 0.635261 | 0.000000 | 0.202781 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol | 2 | 30/30 | 29/30 | 0.611763 | 0.635261 | 0.000000 | 0.202781 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol | 3 | 30/30 | 29/30 | 0.611763 | 0.635261 | 0.000000 | 0.202781 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / lobed_knob | 0 | 10/10 | 9/10 | 0.862740 | 0.909245 | 0.000000 | 0.193258 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / lobed_knob | 1 | 10/10 | 9/10 | 0.862740 | 0.909245 | 0.000000 | 0.193258 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / lobed_knob | 2 | 10/10 | 9/10 | 0.862740 | 0.909245 | 0.000000 | 0.193258 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / lobed_knob | 3 | 10/10 | 9/10 | 0.862740 | 0.909245 | 0.000000 | 0.193258 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / phone_stand | 0 | 10/10 | 10/10 | 0.323370 | 0.323371 | 0.000000 | 0.211739 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / phone_stand | 1 | 10/10 | 10/10 | 0.323370 | 0.323371 | 0.000000 | 0.211739 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / phone_stand | 2 | 10/10 | 10/10 | 0.323370 | 0.323371 | 0.000000 | 0.211739 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / phone_stand | 3 | 10/10 | 10/10 | 0.323370 | 0.323371 | 0.000000 | 0.211739 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / venturi_tube | 0 | 10/10 | 10/10 | 0.649180 | 0.673166 | 0.000000 | 0.203345 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / venturi_tube | 1 | 10/10 | 10/10 | 0.649180 | 0.673166 | 0.000000 | 0.203345 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / venturi_tube | 2 | 10/10 | 10/10 | 0.649180 | 0.673166 | 0.000000 | 0.203345 | +0.000000 | +0.000000 |
| matched / gpt-6.2-sol / venturi_tube | 3 | 10/10 | 10/10 | 0.649180 | 0.673166 | 0.000000 | 0.203345 | +0.000000 | +0.000000 |
| phone_stand | 0 | 97/100 | 96/100 | 0.300023 | 0.300028 | 0.013343 | 0.220811 | +0.000000 | +0.000000 |
| phone_stand | 1 | 98/100 | 97/100 | 0.298137 | 0.298143 | 0.013207 | 0.220525 | +0.000378 | +0.006928 |
| phone_stand | 2 | 100/100 | 99/100 | 0.294407 | 0.294405 | 0.012943 | 0.220498 | +0.000444 | +0.026311 |
| phone_stand | 3 | 100/100 | 99/100 | 0.294407 | 0.294405 | 0.012943 | 0.220498 | +0.000444 | +0.026311 |
| venturi_tube | 0 | 93/100 | 91/100 | 0.409796 | 0.401505 | 0.000084 | 0.194528 | +0.000000 | +0.000000 |
| venturi_tube | 1 | 98/100 | 94/100 | 0.398449 | 0.392467 | 0.000080 | 0.194609 | +0.008385 | +0.039806 |
| venturi_tube | 2 | 98/100 | 94/100 | 0.398449 | 0.392467 | 0.000080 | 0.194609 | +0.008385 | +0.039806 |
| venturi_tube | 3 | 98/100 | 94/100 | 0.398449 | 0.392467 | 0.000080 | 0.194609 | +0.008385 | +0.039806 |

## Retry trajectories

| Cohort / model / official ID | Attempt | Gym program | Upstream outcome | Upstream IoU | Change from original |
|---|---:|---|---|---:|---:|
| matched / gpt-6-luna / phone_stand_003541_s20260505 | 1 | unsupported_api | export_error | 0.0000 | +0.0000 |
| matched / gpt-6-luna / phone_stand_003541_s20260505 | 2 | unsupported_api | scored | 0.0403 | +0.0403 |
| matched / gpt-6-luna / phone_stand_003541_s20260505 | 3 | ok | scored | 0.0403 | +0.0403 |
| matched / gpt-6-luna / phone_stand_009177_s20260505 | 1 | arris_refusal | scored | 0.1152 | +0.0000 |
| matched / gpt-6-luna / phone_stand_009177_s20260505 | 2 | ok | scored | 0.1152 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_000123_s20260507 | 1 | arris_refusal | scored | 0.0000 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_000123_s20260507 | 2 | ok | scored | 0.0000 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_000483_s20260507 | 1 | unsupported_api | scored | 0.0317 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_000483_s20260507 | 2 | unsupported_api | scored | 0.0317 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_000483_s20260507 | 3 | unsupported_api | scored | 0.0317 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_000483_s20260507 | 4 | unsupported_api | scored | 0.0317 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_001886_s20260505 | 1 | arris_refusal | scored | 0.0000 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_001886_s20260505 | 2 | ok | scored | 0.0294 | +0.0294 |
| matched / gpt-6-luna / venturi_tube_002867_s20260505 | 1 | unsupported_api | scored | 0.0382 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_002867_s20260505 | 2 | unsupported_api | export_error | 0.0000 | -0.0382 |
| matched / gpt-6-luna / venturi_tube_002867_s20260505 | 3 | unsupported_api | export_error | 0.0000 | -0.0382 |
| matched / gpt-6-luna / venturi_tube_002867_s20260505 | 4 | unsupported_api | export_error | 0.0000 | -0.0382 |
| matched / gpt-6-luna / venturi_tube_009069_s20260505 | 1 | unsupported_api | scored | 0.0603 | +0.0000 |
| matched / gpt-6-luna / venturi_tube_009069_s20260505 | 2 | ok | scored | 0.0381 | -0.0222 |
| expansion / gpt-6.1-terra / phone_stand_005044_s20260505 | 1 | arris_refusal | scored | 0.1789 | +0.0000 |
| expansion / gpt-6.1-terra / phone_stand_005044_s20260505 | 2 | arris_refusal | scored | 0.1764 | -0.0025 |
| expansion / gpt-6.1-terra / phone_stand_005044_s20260505 | 3 | ok | scored | 0.1830 | +0.0041 |
| expansion / gpt-6.1-terra / venturi_tube_000151_s20260505 | 1 | arris_refusal | scored | 0.0000 | +0.0000 |
| expansion / gpt-6.1-terra / venturi_tube_000151_s20260505 | 2 | ok | scored | 0.8695 | +0.8695 |
| expansion / gpt-6.1-terra / venturi_tube_000559_s20260505 | 1 | arris_refusal | scored | 0.0000 | +0.0000 |
| expansion / gpt-6.1-terra / venturi_tube_000559_s20260505 | 2 | ok | scored | 0.0000 | +0.0000 |
| expansion / gpt-6.2-astra / lobed_knob_000203_s20260507 | 1 | arris_refusal | scored | 1.0000 | +0.0000 |
| expansion / gpt-6.2-astra / lobed_knob_000203_s20260507 | 2 | ok | scored | 1.0000 | +0.0000 |

Attempts with a recorded grader timeout: 1.

Dispatch reserved $0.913408 across 20 entries, including 3 probes. Recorded bounded usage totals $0.037058900 across 20 entries.
