import numpy as np

from src.scoring.eda import top_decile_overlap


def test_top_decile_overlap():
    a = np.arange(100.0)
    assert top_decile_overlap(a, a) == 1.0
    assert top_decile_overlap(a, a[::-1]) == 0.0
