import importlib

MODULES = [
    "walls_2.common",
    "walls_2.s1_walls",
    "walls_2.s2_dimcheck",
    "walls_2.review",
    "walls_2.s3_flags",
    "walls_2.s4_apply",
    "walls_2.s6_openings",
    "walls_2.s7_contours",
    "walls_2.s8_classify",
    "walls_2.s8b_type_review",
    "walls_2.s9_apply",
    "walls_2.s10_export",
    "walls_2.s11_validate",
    "walls_2.run_all",
]

def test_imports():
    for m in MODULES:
        importlib.import_module(m)
