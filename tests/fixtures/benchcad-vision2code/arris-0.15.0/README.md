# Vision2Code replay at arris 0.15.0

`replay.json` compares the eleven frozen arms at the 0.14.0 control and
the 0.15.0 candidate. Each arm records both canonical digests, counts,
the frozen input identity and every changed row by record ID. The
captured inputs and upstream grades are verified against both sets of
artifacts by `tests/test_benchcad_arris_0_15_0_replay.py`.

[Replay report](../../../../docs/reports/arris-0.15.0.md#vision2code)
