# ADR-0060: Preserve binary64 reconstruction parameters

- Status: accepted
- Date: 2026-12-19

## Context

SEED.md §10.8 and the C4 roadmap leave the precision of reconstruction
descriptions open. The 2026-12-19 decision selects exact binary64 parameters
and measures. A reconstruction description exposes what a model needs to
rebuild a checked target. The target itself stays private for grading.

The two [plate fixtures](../../tests/fixtures/reconstruction/README.md)
place identical bores at offsets ±4.001 and ±4.002 mm. Both magnitudes round
to 4.00 mm on a 0.01 mm grid, despite the different boundaries and equal
analytic measures. The body worker retains both signed offsets bit for bit
from the surface records. Each plate has eight faces, genus two and
16 distinct adjacent pairs.

## Decision

Use an opt-in body job under the existing limits. Read the body bytes on
a fresh model and require `check(body, "full")` before collecting measures
or exposing any surface records. Preserve the worker's failure status and
kernel diagnostics outside the reconstruction description. In a successful
job, collect the existing whole-body measures, including padded bounds,
and every field available through `Model.surface`.

The following fields are present on arris 0.14.0 for each kind in the
[extraction tests](../../tests/describe/test_extract.py). Other optional
fields are absent. A frame includes its origin and all three basis vectors.

| Surface kind | Fields beside kind |
|---|---|
| Plane | Frame, origin, normal |
| Cylinder | Frame, origin, axis, radius |
| Elliptic cylinder | Frame, origin, axis, major radius, minor radius |
| Cone | Frame, origin, axis, radius, half angle |
| Sphere | Frame, origin, axis, radius |
| Torus | Frame, origin, axis, major radius, minor radius |
| NURBS | None |

Use world coordinates, mm for lengths, mm² for area, mm³ for volume,
radians for half angles and dimensionless directions. Preserve the reported
frame and normal separately. For example, a cylinder's bottom cap can
have an outward normal opposite its frame's Z direction.

Order the faces by kind, then lexicographically by the concatenated
big-endian binary64 bits of the present fields. Compare frame origin, X,
Y and Z first, followed by origin, normal, axis, radius, major radius,
minor radius and half angle. A stable sort preserves the fresh readback's
`Model.faces` traversal order for exact ties. The
[tied caps fixture](../../tests/fixtures/reconstruction/tied-caps/program.py)
has two lower caps with identical records and two upper caps with
identical records. Fresh workers preserve each cap's four neighbors in
its own component. This order applies to repeated reads of the same frozen
input. Different build histories can yield different parameterisations or
traversals.

Number the sorted faces from zero. Use `edges_of` and `faces_of` to collect
each distinct unordered pair sharing an edge. Exclude seam self-links and
sort ascending pairs lexicographically. Kernel handles serve only to
resolve incidence inside the worker.

Encode the description as versioned compact UTF-8 JSON with fixed key and
array order. Write each finite binary64 value as its shortest round-tripping
decimal and preserve signed zero. Reject nonfinite parameters and measures.
The description carries the surfaces, adjacency and measures. Kernel IDs,
body bytes, programs, provenance and diagnostics stay private.

## Consequences

Complete boundaries and their trims can require information beyond these
surface records. NURBS control nets are outside this description. Equal
descriptions, equal body bytes and reward scores cannot certify exact
boundary agreement (ADR-0001, ADR-0008, ADR-0009).

Before admitting a family, rebuild constructed examples from the
descriptions alone and require zero description collisions between known
distinct boundaries in the proposed corpus. Enrich ambiguous trims or
narrow the family before freezing it. Count every frozen outcome, including
failures, and compare the description and graded table digests on x86-64
and aarch64. A baseline above 0.9 blocks release and calls for testing harder
combinations.

## Alternatives considered

- A common quantisation grid loses distinctions such as the two bore
  placements. Mixing rounded surface fields with exact measures also
  gives inconsistent precision. A cylinder with exact volume and height
  exposes its radius through `sqrt(volume / (π × height))`, even when the
  radius field is rounded. Revisit a lossless grid if prompt length
  excludes families.
- Geometry alone cannot order bit-identical records with separate
  incidences. The stable tie order uses evidence from readback of a frozen
  input and keeps kernel IDs out of the description. A canonical ordering
  over different build histories would require stronger equivalence
  than the description promises.
