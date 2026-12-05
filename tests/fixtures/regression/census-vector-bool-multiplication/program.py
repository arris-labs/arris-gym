from cadquery import Solid as Shape
from cadquery import Vector as Vec

base = Vec(5, -2, 1)
axis = Vec(1, 2, 3)
result = Shape.makeCone(2, 1, 3, base + axis * False, axis)
