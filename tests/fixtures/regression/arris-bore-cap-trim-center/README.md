# Exact cap trim center of a through bore

This original arris program is under the repository's
[MIT licence](../../../../LICENSE-MIT). It cuts a radius 1 mm through
bore centered at (4.001, 0) mm from a 20 × 20 × 2 mm plate. Expect
`ok`, volume 800 − 2π mm³, area 960 + 2π mm², and a circular opening
centered on the bore axis on each cap at z = ±1 mm.
The removed cylinder moves the centroid to
(−4.001 × 2π/(800 − 2π), 0, 0) mm. The bounding box is the original
plate's. Its six planar faces and one inward cylindrical face form
one shell of genus one.

On arris 0.14.0 both rims have a cap pcurve at local x =
`14.001000000000001` mm. Adding the cap origin x = −10 mm gives
`0x1.0010624dd2f1cp+2` mm exactly. The shared world circle and the
cylinder axis are both at `0x1.0010624dd2f1bp+2` mm. Full checking on
fresh readback succeeds with no unchecked rows. The
[evidence tests](../../../describe/test_grader_evidence.py) retain the
desired equality as a strict expected failure and verify that the
comparison worker returns undecided. See
[ADR-0061](../../../../docs/adr/0061-grade-proven-reconstruction-boundary-agreement.md).
