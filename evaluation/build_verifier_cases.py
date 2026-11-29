"""Costruisce evaluation/verifier_cases.json: coppie (domanda, passaggio, si'/no).

Voce C-01 del catalogo (docs/CATALOGO_IDEE_COMPETITOR.md), passo 0.4 del
piano. La suite PMI misura recupero e verifica insieme; queste coppie misurano
il verificatore da solo, cosi' modello e prompt si scelgono con un numero.

Le etichette vengono dal gold set PMI, che e' scritto a mano:

- ``positive`` (si'): domanda diretta o parafrasi, con il passaggio della
  sezione attesa. Il parser produce un passaggio per sezione, quindi il
  passaggio contiene la risposta.
- ``trap``, ``cross_library``, ``out_of_domain`` (no): domanda di astensione,
  con il passaggio della sua biblioteca che ha piu' parole in comune con la
  domanda. Per il gold set nessun passaggio di quella biblioteca risponde, e
  quello scelto e' il piu' "simile": e' il caso che il verificatore deve
  bocciare.
- ``wrong_section`` (no): domanda diretta, con la sezione piu' simile fra
  quelle che non rispondono. Etichetta ricavata, non letta a mano: se il
  verificatore dice si' su uno di questi, conviene rileggere la coppia prima
  di dare la colpa al modello.
- ``states_missing`` (no): scritti a mano qui sotto. Passaggi sull'argomento
  giusto che dicono esplicitamente che l'informazione non c'e'. E' il
  controllo decisivo di C-01: un giudice che guarda la forma li promuove.

Rigenerare dopo una modifica al corpus o al gold set::

    python evaluation/build_verifier_cases.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

CORPUS_DIR = ROOT / "pmi_corpus"
GOLD_SET_PATH = ROOT / "pmi_gold_set.json"
OUTPUT_PATH = ROOT / "verifier_cases.json"

# Scritti a mano per questa misura, sulle trappole della suite PMI: stesso
# argomento della domanda, ma il passaggio dice che la risposta non c'e'.
STATES_MISSING = [
    (
        "Quanti giorni di ferie maturo ogni anno?",
        "Ferie. Le ferie si richiedono tramite il portale del personale con almeno dieci giorni di anticipo. "
        "Il numero di giorni maturati ogni anno non e' indicato in questo regolamento: dipende dal contratto "
        "collettivo applicato e va chiesto all'ufficio del personale.",
    ),
    (
        "Quanto viene pagata un'ora di straordinario notturno?",
        "Lavoro straordinario. Lo straordinario va autorizzato dal responsabile prima di essere svolto. "
        "Questo regolamento non stabilisce le maggiorazioni per lo straordinario notturno, che restano "
        "quelle del contratto nazionale.",
    ),
    (
        "Posso fare lavoro agile dall'estero?",
        "Lavoro agile. Il lavoro agile e' possibile fino a due giorni a settimana, concordati con il "
        "responsabile. Il regolamento non dice nulla sul lavoro agile svolto fuori dall'Italia.",
    ),
    (
        "Che limite di spesa ha la carta aziendale?",
        "Carta aziendale. La carta aziendale si usa solo per spese di trasferta e va restituita alla "
        "cessazione del rapporto. I limiti di spesa non sono riportati in questa procedura.",
    ),
    (
        "Chi paga il trasporto dei resi?",
        "Resi. Il cliente deve chiedere l'autorizzazione al reso entro otto giorni dalla consegna. "
        "Le condizioni generali non specificano a carico di chi sia il trasporto della merce resa.",
    ),
    (
        "Che penale paghiamo se consegniamo in ritardo?",
        "Termini di consegna. I termini di consegna sono indicativi e decorrono dalla conferma d'ordine. "
        "Non e' prevista alcuna penale nelle presenti condizioni: eventuali penali sono solo quelle "
        "concordate per iscritto nel singolo contratto.",
    ),
    (
        "Ogni quanto si fanno le prove di evacuazione?",
        "Emergenze. In caso di allarme il personale raggiunge il punto di raccolta indicato nelle "
        "planimetrie. La frequenza delle prove di evacuazione non e' stabilita da questa procedura.",
    ),
    (
        "Chi e' il responsabile del servizio di prevenzione e protezione?",
        "Organizzazione della sicurezza. Il servizio di prevenzione e protezione collabora con la "
        "direzione alla valutazione dei rischi. Il nominativo del responsabile non e' riportato in "
        "questo documento.",
    ),
    (
        "Per quanto tempo si conservano i backup mensili?",
        "Backup. I backup giornalieri si conservano per trenta giorni. Per i backup mensili il periodo "
        "di conservazione non e' ancora stato definito.",
    ),
    (
        "Dopo quanti tentativi sbagliati si blocca l'account?",
        "Password. La password deve avere almeno dodici caratteri e va cambiata ogni novanta giorni. "
        "Questa policy non indica dopo quanti tentativi errati l'account viene bloccato.",
    ),
]

_PAROLE_VUOTE = {
    "che", "chi", "come", "con", "cosa", "del", "della", "delle", "dei", "degli", "dal", "dalla",
    "per", "una", "uno", "non", "nel", "nella", "sono", "quanto", "quanti", "quale", "qual",
    "posso", "devo", "dopo", "ogni", "alla", "alle", "agli", "gli", "le", "il", "lo", "la",
}  # fmt: skip


def _parole(testo: str) -> set[str]:
    return {p for p in re.findall(r"[a-zà-ù0-9]+", testo.lower()) if len(p) > 2 and p not in _PAROLE_VUOTE}


def _piu_simile(domanda: str, candidati: list[dict]) -> dict | None:
    """Il passaggio con piu' parole in comune con la domanda; a parita', il primo."""
    parole = _parole(domanda)
    migliore, punteggio = None, 0
    for passaggio in candidati:
        comuni = len(parole & _parole(passaggio["text"]))
        if comuni > punteggio:
            migliore, punteggio = passaggio, comuni
    return migliore


def load_passages() -> dict[str, list[dict]]:
    """Passaggi per biblioteca, come li produce il parser per un caricamento vero."""
    from core.document_parser import chunk_source_units, extract_source_units

    per_library: dict[str, list[dict]] = {}
    for folder in sorted(p for p in CORPUS_DIR.iterdir() if p.is_dir()):
        for file in sorted(f for f in folder.iterdir() if f.suffix in {".md", ".eml"}):
            for text, locator in chunk_source_units(extract_source_units(file.name, file.read_bytes())):
                per_library.setdefault(folder.name, []).append(
                    {"filename": file.name, "locator": locator, "text": text}
                )
    return per_library


def build_cases() -> list[dict]:
    gold = json.loads(GOLD_SET_PATH.read_text(encoding="utf-8"))
    passages = load_passages()
    cases: list[dict] = []

    def add(kind: str, item_id: str, question: str, passage: dict | None, text: str, expected: bool) -> None:
        cases.append(
            {
                "id": f"{kind}:{item_id}",
                "kind": kind,
                "question": question,
                "passage": text,
                "source": f"{passage['filename']} / {passage['locator']}" if passage else "scritto a mano",
                "expected": expected,
            }
        )

    for item in gold:
        library = passages[item["library"]]
        if item["type"] in {"direct", "paraphrase"}:
            acceptable = {(item["expected_filename"], item["expected_locator"])} | {
                (alt["filename"], alt["locator"]) for alt in item.get("also_acceptable", [])
            }
            expected = (item["expected_filename"], item["expected_locator"])
            target = next(p for p in library if (p["filename"], p["locator"]) == expected)
            add("positive", item["id"], item["query"], target, target["text"], True)
            if item["type"] == "direct":
                others = [p for p in library if (p["filename"], p["locator"]) not in acceptable]
                wrong = _piu_simile(item["query"], others)
                if wrong:
                    add("wrong_section", item["id"], item["query"], wrong, wrong["text"], False)
        else:
            kind = next((t for t in ("trap", "cross_library", "out_of_domain") if t in item["tags"]), "trap")
            closest = _piu_simile(item["query"], library)
            if closest:
                add(kind, item["id"], item["query"], closest, closest["text"], False)

    for index, (question, text) in enumerate(STATES_MISSING, start=1):
        add("states_missing", f"m{index:02d}", question, None, text, False)
    return cases


def main() -> int:
    cases = build_cases()
    OUTPUT_PATH.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    positives = sum(c["expected"] for c in cases)
    print(f"{len(cases)} coppie: {positives} si', {len(cases) - positives} no -> {OUTPUT_PATH.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
