import arris.build as b

box = b.Solid.box((4, -5, -1), (6, -1, 5))
result = box.apply(box.model.scale_body(box.body, 2))
assert result.model.tight_bounds(result.body) == ((8, -10, -2), (12, -2, 10))
