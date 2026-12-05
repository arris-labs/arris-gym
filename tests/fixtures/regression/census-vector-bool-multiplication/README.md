# census-vector-bool-multiplication

The placement expression multiplies a vector by a literal boolean. The
worker refuses the operand kind under ADR-0045. Static reach must also
refuse the program. The census records the nested multiplication as
`Vector.__mul__(bool)` and the outer addition as `Vector.__add__(expr)`.
`test_reach.py` checks the census and reach through their public APIs.
