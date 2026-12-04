"""Pulizia del testo delle pagine di un PDF (voce C-13 del catalogo).

pypdf restituisce il testo della pagina cosi' com'e': intestazioni e pie' di
pagina ripetuti ("Procedura P-07 rev. 3 — pagina 4 di 12") finiscono in ogni
passaggio e creano corrispondenze false, le parole spezzate a fine riga
("pro-\\ncedura") non si trovano cercandole, e le pagine d'indice somigliano a
tutte le domande perche' contengono tutti i titoli. Idea da RAGFlow
(internal/deepdoc/parser/pdf/layout/, Apache 2.0), scritta da capo in Python.

Ogni regola e' prudente: nel dubbio il testo resta com'e'.
"""

from __future__ import annotations

import re

# Una riga e' "ripetuta" se compare in testa o in fondo ad almeno meta' delle
# pagine (e ad almeno 3): con meno pagine non si distingue un'intestazione da
# una frase che torna per caso.
_MIN_PAGES_FOR_REPEATS = 3
_EDGE_LINES = 2
_DIGITS = re.compile(r"\d+")
# I numeri si ignorano solo nelle righe che hanno l'aria di un numero di pagina
# ("Pagina 3 di 12", "3/12", "- 3 -"): altrimenti "Art. 1" e "Art. 2" sembrerebbero
# la stessa riga ripetuta e il testo vero verrebbe tolto.
_PAGE_NUMBER_SHAPE = re.compile(r"pag|page|# ?(?:di|of|/) ?#|^[-–— ]*#[-–— ]*$")

# "pro-\ncedura" -> "procedura" solo con un a capo dopo il trattino e una
# minuscola dopo: "socio-sanitario" (nessun a capo) e "Art. 3 -\nFerie"
# (spazio prima del trattino, maiuscola dopo) restano intatti.
_HYPHEN_BREAK = re.compile(r"(\w)-[ \t]*\n[ \t]*(?=[a-zà-ÿ])")

# Una riga d'indice finisce con puntini di guida e un numero di pagina:
# "3. Ferie e permessi ........ 12".
_TOC_LINE = re.compile(r"(?:\.\s?){4,}\s*\d+\s*$|…\s*\d+\s*$")
_MIN_TOC_LINES = 5


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _shape(line: str) -> str:
    """La forma con cui si confrontano le righe.

    Senza numeri per le righe da numero di pagina ("pagina 3 di 12" e "pagina 4
    di 12" sono la stessa riga), il testo esatto per tutte le altre.
    """
    lowered = line.lower()
    without_digits = _DIGITS.sub("#", lowered)
    return without_digits if _PAGE_NUMBER_SHAPE.search(without_digits) else lowered


def repeated_edge_lines(pages: list[str]) -> set[str]:
    """Le forme delle righe che fanno da intestazione o pie' di pagina."""
    with_text = [_lines(page) for page in pages if page.strip()]
    if len(with_text) < _MIN_PAGES_FOR_REPEATS:
        return set()
    counts: dict[str, int] = {}
    for lines in with_text:
        edges = {_shape(line) for line in lines[:_EDGE_LINES] + lines[-_EDGE_LINES:]}
        for shape in edges:
            counts[shape] = counts.get(shape, 0) + 1
    needed = max(_MIN_PAGES_FOR_REPEATS, (len(with_text) + 1) // 2)
    return {shape for shape, count in counts.items() if count >= needed}


def _strip_edges(text: str, repeated: set[str]) -> str:
    lines = text.splitlines()
    nonempty = [i for i, line in enumerate(lines) if line.strip()]
    edges = set(nonempty[:_EDGE_LINES] + nonempty[-_EDGE_LINES:])
    kept = [line for i, line in enumerate(lines) if not (i in edges and _shape(line.strip()) in repeated)]
    return "\n".join(kept).strip()


def join_hyphenated_words(text: str) -> str:
    return _HYPHEN_BREAK.sub(r"\1", text)


def is_table_of_contents(text: str) -> bool:
    lines = _lines(text)
    toc = sum(1 for line in lines if _TOC_LINE.search(line))
    return toc >= _MIN_TOC_LINES and toc * 2 >= len(lines)


def clean_pages(pages: list[str]) -> list[str]:
    """Le pagine pulite, nello stesso ordine; "" per le pagine d'indice tolte.

    La lunghezza resta la stessa, cosi' il numero di pagina citato non cambia.
    """
    repeated = repeated_edge_lines(pages)
    cleaned: list[str] = []
    for page in pages:
        if not page.strip() or is_table_of_contents(page):
            cleaned.append("")
            continue
        cleaned.append(join_hyphenated_words(_strip_edges(page, repeated)))
    return cleaned
