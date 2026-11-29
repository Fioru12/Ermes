"""Coppie e conteggi della misura del verificatore (voce C-01, passo 0.4).

Il verificatore vero richiede Ollama e non gira in CI. Qui si controlla
cio' che rende il numero affidabile: che le coppie siano quelle che il
costruttore produce dal corpus e dal gold set di oggi, che ci siano abbastanza
trappole, e che i conteggi trattino gli errori del modello a parte.
"""

from __future__ import annotations

import json

from evaluation.build_verifier_cases import OUTPUT_PATH, build_cases
from evaluation.run_verifier_eval import run, score


def _cases() -> list[dict]:
    return json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))


def test_the_committed_cases_match_the_corpus_and_gold_set():
    """Se cambia il corpus o il gold set, il file va rigenerato."""
    assert _cases() == build_cases(), "rigenera con: python evaluation/build_verifier_cases.py"


def test_the_set_has_both_labels_and_enough_traps():
    cases = _cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    negatives = [c for c in cases if not c["expected"]]
    # Passaggi sull'argomento della domanda (o sulla sezione accanto) che non
    # contengono la risposta: C-01 ne chiede almeno un terzo delle coppie.
    hard = [c for c in negatives if c["kind"] in {"trap", "states_missing", "wrong_section"}]
    assert sum(c["expected"] for c in cases) > 0 and negatives
    assert len(hard) * 3 >= len(cases)
    assert any(c["kind"] == "states_missing" for c in cases)
    assert all(c["passage"].strip() and c["question"].strip() for c in cases)


def test_score_counts_errors_apart_from_verdicts():
    cases = [
        {"id": "a", "kind": "positive", "expected": True},
        {"id": "b", "kind": "positive", "expected": True},
        {"id": "c", "kind": "trap", "expected": False},
        {"id": "d", "kind": "trap", "expected": False},
        {"id": "e", "kind": "states_missing", "expected": False},
    ]
    report = score(cases, [True, None, True, False, False])

    assert report["errors"] == 1
    assert report["confusion"] == {"tp": 1, "fp": 1, "tn": 2, "fn": 0}
    assert report["recall"] == 1.0
    assert report["precision"] == 0.5
    assert report["specificity"] == 0.667
    assert report["by_kind"]["trap"] == {"cases": 2, "correct": 1, "errors": 0}
    assert report["by_kind"]["positive"] == {"cases": 2, "correct": 1, "errors": 1}
    assert report["wrong"] == [{"id": "c", "expected": False, "verdict": True}]


def test_run_keeps_the_order_of_the_cases():
    cases = [{"question": str(i), "passage": "p"} for i in range(10)]
    verdicts = run(cases, lambda question, passage: int(question) % 2 == 0, workers=4)
    assert verdicts == [i % 2 == 0 for i in range(10)]
