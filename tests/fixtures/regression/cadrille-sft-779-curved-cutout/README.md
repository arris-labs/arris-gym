# Cadrille SFT stem 779 curved cutout

Reduced from the [SFT capture for CAD-Recode validation stem 779](../../cadrille/predictions/cadrille/779.json).
Cadrille by Maksim Kolodiazhnyi et al. and CAD-Recode by Danila Rukhovich
et al. [CC-BY-NC-4.0](https://creativecommons.org/licenses/by-nc/4.0/) ·
[Capture provenance](../../cadrille/README.md)

The reduction keeps the second profile and a single circular hole.
It removes the first extrusion, the union, the other hole and three
segments of the outer boundary. CadQuery 2.3.0 with OCP 7.9.3.0 produces
one valid solid of volume 15,949.745473277442 mm³. Arris 0.14.0 refuses
the extrusion with an internal error reporting an arrangement cycle that
does not turn once. The strict xfail requires the same solid count and
measures as the oracle.

From the repository root, regenerate the oracle report after syncing
the isolated oracle environment.

```sh
fixture=tests/fixtures/regression/cadrille-sft-779-curved-cutout
uv run --locked --offline python tools/oracle_run.py "$fixture/program.py" \
  --workers 1 --out .scratch/cadrille-sft-779-oracle.jsonl
jq '.report | del(.seconds)' .scratch/cadrille-sft-779-oracle.jsonl > "$fixture/oracle.json"
```
