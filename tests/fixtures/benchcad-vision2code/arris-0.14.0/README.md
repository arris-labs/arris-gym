# arris 0.14.0 Vision2Code replay

`replay.json` records all eleven arms of the frozen Vision2Code replay.
Its control is the verified standalone rotation run on arris 0.13.0.
The row payloads capture every change beyond the recorded kernel version.
The input digests cover tasks, frozen predictions and upstream grades
by official record ID. Each changed row retains its source, licence,
program hash and STEP digest.
[Control report](../../../../docs/reports/benchcad-vision2code-solid-rotate.md) ·
[CI verification](../../../../docs/reports/arris-0.14.0.md#cross-architecture-verification) ·
[Pin report](../../../../docs/reports/arris-0.14.0.md#vision2code-replay)

The replay test checks the committed evidence offline and re-scores the
changed records. Give it both artifact directories to verify the summary,
the per-arm digests and every row of both runs.
[Replay commands](../../../../tools/benchcad/README.md#arris-0140-replay)
