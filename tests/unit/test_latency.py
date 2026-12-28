"""SC4 and SC5: the latency model and AMAT, checked against values worked out by hand."""
import pytest

from cachedesign import latency

DESIGN = {"l1_size_kb": 32, "l1_ways": 8, "l2_size_kb": 256, "l2_ways": 8, "block_bytes": 64}


def test_sc4_example_from_the_spec():
    # HT1 = 1 + 0.5*log2(32/4) + 0.25*log2(8) = 1 + 1.5 + 0.75 = 3.25
    # HT2 = 8 + 1.0*log2(256/64) + 0.25*log2(8) = 8 + 2 + 0.75 = 10.75
    # XFER = 64/32 = 2 ; TMEM = 80 + 64/8 = 88
    assert latency.times(DESIGN) == {"ht1": 3.25, "ht2": 10.75, "xfer": 2.0, "tmem": 88.0}


def test_sc4_bigger_or_more_associative_is_slower():
    t = latency.times(DESIGN)
    assert latency.times({**DESIGN, "l1_size_kb": 64})["ht1"] > t["ht1"]
    assert latency.times({**DESIGN, "l1_ways": 1})["ht1"] < t["ht1"]
    assert latency.times({**DESIGN, "l2_size_kb": 512})["ht2"] > t["ht2"]


def test_sc4_bigger_blocks_cost_more_to_move():
    small, big = latency.times({**DESIGN, "block_bytes": 32}), latency.times({**DESIGN, "block_bytes": 128})
    assert big["tmem"] > small["tmem"] and big["xfer"] > small["xfer"]


def test_sc5_amat_example_from_the_spec():
    # (6*3.25 + 3*(3.25+10.75+2) + 1*(3.25+10.75+88)) / 10 = (19.5 + 48 + 102) / 10 = 16.95
    assert latency.amat(6, 3, 1, latency.times(DESIGN)) == pytest.approx(16.95)


def test_sc5_empty_trace_refused():
    with pytest.raises(ValueError):
        latency.amat(0, 0, 0, latency.times(DESIGN))
