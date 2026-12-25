"""Run the pending cylinder proof in the isolated comparison worker."""

import sys
from functools import partial

from arris_gym.sandbox import _comparison, _zygote

if __name__ == "__main__":
    _zygote._HANDLERS[_zygote.JobKind.COMPARE_BODIES] = partial(
        _comparison.execute, prove_cylinders=True
    )
    sys.exit(_zygote.main(sys.argv))
