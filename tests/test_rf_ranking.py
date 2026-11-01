import numpy as np

from src.models.rf_ranking import grouped_order


def test_every_group_has_positives_and_order_is_a_permutation():
    y = np.array([1] * 45 + [0] * 1000)
    order, sizes = grouped_order(y, 15, 42)
    assert sorted(order) == list(range(len(y))) and sizes.sum() == len(y)
    bounds = np.cumsum(sizes)[:-1]
    assert all(g.sum() >= 3 for g in np.split(y[order], bounds))
