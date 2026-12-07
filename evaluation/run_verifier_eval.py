"""Misura il verificatore dell'evidenza da solo, senza il recupero.

Voce C-01 del catalogo, passo 0.4 del piano. Per ogni coppia di
evaluation/verifier_cases.json chiede al verificatore se il passaggio
risponde alla domanda, con la stessa funzione e lo stesso prompt usati in
produzione (core/evidence_verifier.py), dopo lo stesso filtro dei dati
personali. Riporta:

- ``recall``: quota dei passaggi giusti che il verificatore tiene. Se e'
  bassa, Ermes si astiene anche quando la risposta c'e'.
- ``precision``: fra i passaggi tenuti, quanti sono davvero giusti.
- ``specificity``: quota dei passaggi sbagliati che il verificatore boccia,
  anche divisa per tipo (``trap``, ``states_missing``...).
- ``errors``: chiamate senza risposta. In produzione un errore lascia passare
  i passaggi senza controllo, quindi qui vengono contate a parte e non come
  si' o no.

Uso::

    python evaluation/run_verifier_eval.py --model qwen3.5:4b --output report.json
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

CASES_PATH = ROOT / "verifier_cases.json"

Judge = Callable[[str, str], "bool | None"]


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 3) if den else None


def score(cases: list[dict], verdicts: list[bool | None]) -> dict:
    """Precisione, richiamo e specificita' dai verdetti; gli errori a parte."""
    tp = fp = tn = fn = errors = 0
    by_kind: dict[str, dict[str, int]] = {}
    wrong: list[dict] = []
    for case, verdict in zip(cases, verdicts, strict=True):
        kind = by_kind.setdefault(case["kind"], {"cases": 0, "correct": 0, "errors": 0})
        kind["cases"] += 1
        if verdict is None:
            errors += 1
            kind["errors"] += 1
            continue
        if verdict == case["expected"]:
            kind["correct"] += 1
        else:
            wrong.append({"id": case["id"], "expected": case["expected"], "verdict": verdict})
        if case["expected"]:
            tp, fn = (tp + 1, fn) if verdict else (tp, fn + 1)
        else:
            fp, tn = (fp + 1, tn) if verdict else (fp, tn + 1)
    return {
        "cases": len(cases),
        "errors": errors,
        "recall": _ratio(tp, tp + fn),
        "precision": _ratio(tp, tp + fp),
        "specificity": _ratio(tn, tn + fp),
        "accuracy": _ratio(tp + tn, tp + tn + fp + fn),
        "confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "by_kind": by_kind,
        "wrong": wrong,
    }


def run(cases: list[dict], judge: Judge, workers: int = 4) -> list[bool | None]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        return list(executor.map(lambda case: judge(case["question"], case["passage"]), cases))


def local_judge(model: str, prompt_variant: str = "") -> Judge:
    """Il giudice di produzione con Ollama, con il modello indicato."""
    import config
    from core.evidence_verifier import _passaggio_risponde
    from core.pii_filter import filter_pii

    if model:
        # cfg e' un dataclass congelato: e' il modo usato anche da
        # run_library_eval.py per cambiare un'opzione per una sola misura.
        object.__setattr__(config.cfg, "EVIDENCE_VERIFIER_MODEL", model)
    if prompt_variant:
        object.__setattr__(config.cfg, "EVIDENCE_VERIFIER_PROMPT", prompt_variant)
    enabled = config.cfg.PII_FILTER_ENABLED

    def judge(question: str, passage: str) -> bool | None:
        return _passaggio_risponde(filter_pii(question, enabled=enabled), filter_pii(passage, enabled=enabled))

    return judge


def main() -> int:
    parser = argparse.ArgumentParser(description="Misura il verificatore dell'evidenza su coppie etichettate")
    parser.add_argument("--model", default="", help="Modello Ollama; vuoto = ERMES_EVIDENCE_VERIFIER_MODEL")
    parser.add_argument("--prompt", default="", help="Variante prompt (v1, v2); vuoto = ERMES_EVIDENCE_VERIFIER_PROMPT")
    parser.add_argument("--cases", type=Path, default=CASES_PATH)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    if args.limit:
        cases = cases[: args.limit]
    judge = local_judge(args.model, args.prompt)
    import config
    from core.evidence_verifier import _modello, _prompt_name

    start = time.monotonic()
    verdicts = run(cases, judge, args.workers)
    report = {
        "model": _modello(),
        "prompt": _prompt_name(),
        "ollama_host": config.cfg.OLLAMA_HOST,
        **score(cases, verdicts),
    }
    report["seconds"] = round(time.monotonic() - start, 1)

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    summary = {k: report[k] for k in ("model", "cases", "errors", "recall", "precision", "specificity", "seconds")}
    print(json.dumps(summary, ensure_ascii=False))
    for kind, row in sorted(report["by_kind"].items()):
        print(f"  {kind:15} {row['correct']}/{row['cases']}  errori {row['errors']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
