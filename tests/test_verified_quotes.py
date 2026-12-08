"""Tests for verbatim quote verification in generated answers (C-07)."""

from __future__ import annotations

import pytest

import config
import core.evidence_assistant as ea


def _sample_citations() -> list[dict]:
    return [
        {
            "excerpt": "L'orario ordinario degli uffici va dal lunedì al venerdì, dalle 8:30 alle 17:30.",
            "citation": {"filename": "regolamento.md", "locator": "Sezione: Orario"},
        },
        {
            "excerpt": "Il rimborso massimo per pasto in Italia è di 30 euro.",
            "citation": {"filename": "trasferte.md", "locator": "Sezione: Pasti"},
        },
    ]


def test_verify_verbatim_quotes_accepts_exact_and_normalized_quotes():
    citations = _sample_citations()
    answer = (
        "Gli uffici seguono «l’orario ordinario degli uffici va dal lunedì al venerdì» [1] "
        'e il vitto ha "rimborso massimo per pasto in Italia è di 30 euro" [2].'
    )
    ok, details = ea.verify_verbatim_quotes(answer, citations)
    assert ok is True
    assert len(details) == 2
    assert all(d["matched"] for d in details)


def test_verify_verbatim_quotes_rejects_fabricated_or_misattributed_quote():
    citations = _sample_citations()
    # Valid marker [1], but fabricated quote not in passage 1
    ok_fab, details_fab = ea.verify_verbatim_quotes("Il testo dice «fino alle 19:00 ogni giorno» [1].", citations)
    assert ok_fab is False
    assert details_fab[0]["matched"] is False

    # Real quote from passage 2, but wrongly attributed to [1]
    ok_wrong, details_wrong = ea.verify_verbatim_quotes(
        "Come indicato: «rimborso massimo per pasto in Italia è di 30 euro» [1].", citations
    )
    assert ok_wrong is False
    assert details_wrong[0]["matched"] is False

    # No verbatim quote at all
    ok_none, details_none = ea.verify_verbatim_quotes("Gli uffici aprono alle 8:30 [1].", citations)
    assert ok_none is False
    assert details_none == []


def test_answer_from_evidence_enforces_verified_quotes_when_enabled(monkeypatch):
    citations = _sample_citations()
    new_cfg = config.cfg.replace(VERIFIED_QUOTES_ENABLED=True, PII_FILTER_ENABLED=False)
    monkeypatch.setattr(ea, "cfg", new_cfg)

    # 1. Model produces a valid verbatim quote -> accepted
    monkeypatch.setattr(
        ea,
        "_call_ollama",
        lambda prompt: "Gli uffici lavorano «dalle 8:30 alle 17:30» [1].",
    )
    answer, coverage, reason = ea.answer_from_evidence("Qual è l'orario?", citations, mode="local_ollama")
    assert coverage == "supported"
    assert reason is None
    assert "dalle 8:30 alle 17:30" in answer

    # 2. Model hallucinates a quote -> rejected, safe fallback to real excerpts
    monkeypatch.setattr(
        ea,
        "_call_ollama",
        lambda prompt: "Gli uffici lavorano «dalle 9:00 alle 18:00» [1].",
    )
    answer_fb, coverage_fb, reason_fb = ea.answer_from_evidence("Qual è l'orario?", citations, mode="local_ollama")
    assert coverage_fb == "supported"
    assert reason_fb is not None and "Citazione testuale" in reason_fb
    assert "8:30 alle 17:30" in answer_fb


def test_answer_from_evidence_keeps_legacy_behavior_when_disabled(monkeypatch):
    citations = _sample_citations()
    new_cfg = config.cfg.replace(VERIFIED_QUOTES_ENABLED=False, PII_FILTER_ENABLED=False)
    monkeypatch.setattr(ea, "cfg", new_cfg)
    monkeypatch.setattr(ea, "_call_ollama", lambda prompt: "Gli uffici lavorano dalle 8:30 alle 17:30 [1].")

    answer, coverage, reason = ea.answer_from_evidence("Qual è l'orario?", citations, mode="local_ollama")
    assert coverage == "supported"
    assert reason is None
    assert answer == "Gli uffici lavorano dalle 8:30 alle 17:30 [1]."


@pytest.mark.parametrize(
    "answer",
    [
        # Parole in mezzo fra la citazione inventata e il marcatore.
        "«orario ordinario» [1]. Inoltre «spettano 60 giorni pagati» sempre [1].",
        # Citazione inventata senza nessun marcatore dopo.
        "«orario ordinario» [1]. Vale anche «il sabato mattina».",
        # Virgolette tipografiche inglesi.
        "«orario ordinario» [1] e \u201cfino alle 22:00\u201d [1].",
        # Un pezzo di numero non e' il numero: nel passaggio c'e' 30, non 0 euro.
        "Il massimo e' «0 euro» [2].",
    ],
)
def test_a_fabricated_quote_cannot_slip_past_the_check(answer):
    ok, _ = ea.verify_verbatim_quotes(answer, _sample_citations())
    assert ok is False


def test_a_quote_followed_by_words_before_its_marker_is_still_accepted():
    ok, _ = ea.verify_verbatim_quotes("Vale «dalle 8:30 alle 17:30» per tutti [1][2].", _sample_citations())
    assert ok is True
