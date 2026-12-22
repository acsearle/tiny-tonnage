"""Reference / scale objects."""
from mvk.core import part, STD


@part("Ref.Human", tags=("ref",))
def ref_human(b):
    """1.8 m standing person for scale.  Origin at feet."""
    m = b.buf()
    m.box((0.22, 0.34, 0.85), at=(0, 0, 0), origin='b', mat="dark", taper=(1.0, 1.0))
    m.box((0.24, 0.46, 0.62), at=(0, 0, 0.85), origin='b', mat="accent", taper=(0.9, 0.8))
    m.lathe([(0, -0.13), (0.1, -0.08), (0.115, 0.0), (0.1, 0.09), (0, 0.13)], axis='Z', at=(0, 0, 1.66),
            segs=10, mat="body")
    b.commit("figure", m)
