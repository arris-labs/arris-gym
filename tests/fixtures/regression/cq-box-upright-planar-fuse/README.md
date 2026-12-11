# Box and upright prism fuse

The first refusal in two frozen Vision2Code phone stand predictions occurs
when an `XY` box fuses with a full-width upright extruded from `YZ`. The
predictions are expansion Astra's `phone_stand_005218_s20260505` and matched
Sol's `phone_stand_005924_s20260505` (OpenAI API terms). Each operand builds
on its own. The fuse also refuses without the lip in the Astra prediction.
[Replay report](../../../../docs/reports/benchcad-vision2code-box-centered.md)

This constructed reduction uses a 2 × 2 × 1 box and a triangular upright.
They overlap on a triangle of area 1/2 in the `YZ` section. The union's
section has area `2 + 3/2 − 1/2 = 3` and perimeter `4 + 2√5`. The extrusion
length is 2, giving volume 6 and exterior area `14 + 4√5`. The section's
first moments are `25/6` along y and `13/6` along z, giving centroid
`(0, 25/18, 13/18)`. The bound runs from `(-1, 0, 0)` to `(1, 3, 2)`.
CadQuery 2.3.0 with OCP 7.9.3.0 builds one solid, recorded in `oracle.json`.

arris 0.12.0 returns `OpDegenerateError` for a tangent contact during the
planar fuse. Moving the upright's vertex at `(2, 0)` off the rear-bottom
edge to `(1.9, 0)` or `(2, 0.1)` clears the refusal. Moving the top-face
vertex at `(1, 1)` to `(1, 0.9)` or `(0.9, 1.1)` still refuses.
The existing `cq-sketch-tangent-cut-from-left` and
`cq-sketch-tangent-cut-from-bottom` fixtures reach the same refusal kind
while cutting a tangent cylindrical bore.

arris 0.14.0 builds the expected one-solid union. Both frozen phone
stand predictions also build and receive paired scores.
[Pin report](../../../../docs/reports/arris-0.14.0.md#vision2code-replay)
