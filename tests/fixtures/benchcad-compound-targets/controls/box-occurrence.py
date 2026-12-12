import cadquery as cq


class StepAssembly(cq.Assembly):
    def exportStep(self, path):
        self.save(path, exportType="STEP")


result = StepAssembly(name="boxes")
result.add(cq.Solid.makeBox(1, 1, 1), name="small")
result.add(
    cq.Solid.makeBox(3, 2, 2),
    name="large",
    loc=cq.Location(cq.Vector(4, -2, 3)),
)
