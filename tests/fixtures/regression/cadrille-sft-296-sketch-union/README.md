# Cadrille SFT stem 296 sketch union

Reduced from the [SFT capture for CAD-Recode validation stem 296](../../cadrille/predictions/cadrille/296.json).
Cadrille by Maksim Kolodiazhnyi et al. and CAD-Recode by Danila Rukhovich
et al. [CC-BY-NC-4.0](https://creativecommons.org/licenses/by-nc/4.0/) ·
[Capture provenance](../../cadrille/README.md)

The reduction keeps the first arc of the failing sketch, replaces the other
three arcs with chords, and unites the extruded profile with a separate
cylinder. The CadQuery 2.3.0 and OCP 7.9.3.0 report records two valid solids
with total volume 39,795.90041033575 mm³. Its SHA-256 binds this exact
program. Arris 0.14.0 rejects the body with two self-intersecting loops
and two pairs of faces intersecting away from shared edges. The strict
xfail requires the program to pass the checker and agree with the
oracle's measures.

From the repository root, regenerate the oracle report after syncing
the isolated oracle environment.

```sh
fixture=tests/fixtures/regression/cadrille-sft-296-sketch-union
uv run --locked --offline python tools/oracle_run.py "$fixture/program.py" \
  --workers 1 --out .scratch/cadrille-sft-296-oracle.jsonl
jq '.report | del(.seconds)' .scratch/cadrille-sft-296-oracle.jsonl > "$fixture/oracle.json"
```
