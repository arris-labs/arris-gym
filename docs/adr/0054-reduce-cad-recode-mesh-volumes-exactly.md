# ADR-0054. Reduce CAD-Recode mesh volumes exactly

- Status: accepted
- Date: 2026-12-14
- Amends the volumetric mesh IoU calculation in
  [ADR-0053](0053-grade-cad-recode-predictions-in-the-reference-frame.md).

## Context

The 15-stem CI timing probe completed with zero timeouts on x86-64
and aarch64. The x86-64 canonical rows matched the local pins. The
aarch64 rows differed only in mesh IoU on stems 26 and 750, so the
full replay was skipped. The Manifold 3.1.1 wheels returned different
last bits in the signed volume of the reference on 26 and of the
prediction on 750.
[CI timing run](https://github.com/arris-labs/arris-gym/actions/runs/49387680733) ·
[Manifold volume calculation](https://github.com/elalish/manifold/blob/v3.1.1/src/properties.cpp#L224-L251)

## Decision

Use the CAD-Recode mesh grade recipe `cadrecode-v1-demo-mesh-v2`.
Use Manifold 3.1.1 for the Boolean geometry with the ADR-0053 float32
input, and read its oriented triangle meshes with `to_mesh64()`.
For each mesh, express the binary vertex coordinates using a common
power-of-two denominator. Multiply their integer numerators and sum
the signed determinants of the triangles with respect to the origin.
Divide by six times the cube of the shared denominator to obtain the
exact signed volume of the returned mesh. Inward-wound cavity shells
subtract material. Compute the union volume and IoU on these rational
volumes under the existing validity rules. Convert the final ratio
to a binary64 float once.

The Chamfer seed domain stays `cadrecode-v1-demo-mesh-v1`, preserving
the original draws. The frozen prediction mesh manifest retains its
original capture recipe pin and payload hashes. Each offline mesh
grade records the v2 recipe.

## Consequences

An x86-64 and emulated aarch64 mesh-only comparison covered the
214 frozen pairs with both meshes. The native volume calculation
disagreed on 30 IoUs. The exact reduction matched every ratio and
preserved every metric outcome across both architectures. On x86-64,
82 IoUs changed, with a largest absolute difference of
`4.718447854656915e-16`. A concentric-cube fixture checks the analytic
ratio of 1/64 through the grading path. Acceptance of the full
replay still requires matching canonical bytes from the native CI jobs.
[Regression fixture](../../tests/fixtures/regression/cadrecode-mesh-volume/README.md)

## Alternatives considered

- Use the native volume calculation and round the resulting IoU.
  Rounding near a reporting boundary could still split equal inputs,
  and could erase a small positive intersection.
- Use Manifold's float32 output for the exact reduction. This changes
  the Boolean vertices and left a cross-architecture mesh IoU
  difference on stem 297 in the same comparison.
