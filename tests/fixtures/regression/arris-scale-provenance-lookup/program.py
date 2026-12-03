import arris.build as b

source = b.Solid.box((0, 0, 0), (1, 1, 1))
model = source.model
result = source.apply(model.scale_body(source.body, 2))

modified = dict(result.last.modified)
entities = model.edges(source.body) + model.vertices(source.body)
missing = [entity for entity in entities if result.last.modified_from(entity) != modified[entity]]
assert not missing, missing
