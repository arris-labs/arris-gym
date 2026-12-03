import arris.build as b

source = b.Solid.box((4, -5, -1), (6, -1, 5))
source = source.tag("skin", source.faces())
model = source.model
original_bytes = model.write_body(source.body, source.provenance)
for factor in (1, 2):
    result = source.apply(model.scale_body(source.body, factor))
    assert result.body != source.body
    modified = dict(result.last.modified)
    assert len(modified) == 28
    for members in (model.shells, model.faces, model.edges, model.vertices):
        before = members(source.body)
        after = set(members(result.body))
        assert len(before) == len(after)
        for old in before:
            (new,) = modified[old]
            after.remove(new)
    assert result.last.modified_from(source.body) == [result.body]
    assert not result.last.deleted
    assert not result.last.generated
    assert result.tagged("skin") == frozenset(result.faces())
    assert model.write_body(source.body, source.provenance) == original_bytes
    assert source.tagged("skin") == frozenset(source.faces())
