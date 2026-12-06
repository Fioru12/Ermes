"""Fusione per rango reciproco fra parole e vettori (voce C-04)."""

from __future__ import annotations

import pytest

from core.library_store.search import _reciprocal_rank_fusion


def _ranked(n: int) -> list[tuple[float, dict]]:
    return [(0.0, {"id": i, "ordinal": i}) for i in range(n)]


def _ordine(fusi):
    return [d["id"] for _, d in sorted(fusi, key=lambda x: -x[0])]


def test_weight_zero_keeps_the_word_order_and_weight_one_the_vector_order():
    parole, vettori = [3.0, 2.0, 1.0], [0.1, 0.5, 0.9]
    assert _ordine(_reciprocal_rank_fusion(_ranked(3), parole, vettori, 0.0)) == [0, 1, 2]
    assert _ordine(_reciprocal_rank_fusion(_ranked(3), parole, vettori, 1.0)) == [2, 1, 0]


def test_the_score_is_the_standard_formula():
    fusi = _reciprocal_rank_fusion(_ranked(2), [5.0, 1.0], [0.2, 0.8], 0.3)
    assert fusi[0][0] == pytest.approx(0.7 / 61 + 0.3 / 62)
    assert fusi[1][0] == pytest.approx(0.7 / 62 + 0.3 / 61)


def test_a_passage_missing_from_one_list_gets_nothing_from_it():
    # Il secondo non ha parole in comune con la domanda, il primo e' sotto soglia per i vettori.
    fusi = _reciprocal_rank_fusion(_ranked(2), [4.0, 0.0], [0.0, 0.7], 0.5)
    assert fusi[0][0] == pytest.approx(0.5 / 61)
    assert fusi[1][0] == pytest.approx(0.5 / 61)


def test_a_passage_found_by_both_beats_one_found_by_a_single_list():
    fusi = _reciprocal_rank_fusion(_ranked(3), [3.0, 2.0, 0.0], [0.0, 0.6, 0.9], 0.5)
    assert _ordine(fusi)[0] == 1


def test_out_of_range_weights_are_clamped():
    parole, vettori = [3.0, 1.0], [0.1, 0.9]
    assert _ordine(_reciprocal_rank_fusion(_ranked(2), parole, vettori, -2)) == [0, 1]
    assert _ordine(_reciprocal_rank_fusion(_ranked(2), parole, vettori, 7)) == [1, 0]
