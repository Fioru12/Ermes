"""Pulizia dei PDF (voce C-13) e sezioni dai segnalibri (voce C-14).

I PDF di prova sono scritti a mano e passano dal parser vero: il risultato
atteso e' scritto per intero, come un file di riferimento.
"""

from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader, PdfWriter

from core.document_parser import extract_source_units
from core.pdf_cleanup import clean_pages, is_table_of_contents, join_hyphenated_words, repeated_edge_lines


def _pdf(pages: list[list[str]], bookmarks: list[tuple[str, int]] = ()) -> bytes:
    """Un PDF vero, una riga di testo per elemento; `bookmarks` = (titolo, pagina da 0)."""
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    kids = []
    font = 3 + 2 * len(pages)
    for lines in pages:
        escaped = [line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for line in lines]
        body = " ".join(f"({line}) Tj T*" for line in escaped)
        stream = f"BT /F1 11 Tf 14 TL 60 780 Td {body} ET".encode("latin-1")
        page_number = len(objects) + 1
        kids.append(f"{page_number} 0 R")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents {page_number + 1} 0 R "
            f"/Resources << /Font << /F1 {font} 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>".encode()
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    out = BytesIO(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    if not bookmarks:
        return out.getvalue()
    writer = PdfWriter(clone_from=PdfReader(BytesIO(out.getvalue())))
    for title, page in bookmarks:
        writer.add_outline_item(title, page)
    final = BytesIO()
    writer.write(final)
    return final.getvalue()


# --- le singole regole -------------------------------------------------------


def test_lines_repeated_at_the_top_or_bottom_of_most_pages_are_found_ignoring_numbers():
    pages = [f"Procedura P-07 rev. 3\nTesto {n}\nPagina {n} di 4" for n in range(1, 5)]
    assert repeated_edge_lines(pages) == {"procedura p-07 rev. 3", "pagina # di #"}


def test_body_lines_that_differ_only_by_a_number_are_not_headers():
    pages = [f"Art. {n} - Regola numero {n}\nTesto" for n in range(1, 6)]
    assert repeated_edge_lines(pages) == {"testo"}


def test_with_fewer_than_three_pages_nothing_counts_as_a_header():
    assert repeated_edge_lines(["Titolo\nA", "Titolo\nB"]) == set()


def test_a_word_split_at_the_end_of_a_line_is_joined():
    assert join_hyphenated_words("la pro-\ncedura di acquisto") == "la procedura di acquisto"


def test_real_hyphens_and_dashes_stay():
    assert join_hyphenated_words("servizio socio-sanitario") == "servizio socio-sanitario"
    assert join_hyphenated_words("Art. 3 -\nFerie") == "Art. 3 -\nFerie"
    assert join_hyphenated_words("Pre-\nSales") == "Pre-\nSales"


def test_a_table_of_contents_page_is_recognised_and_normal_text_is_not():
    toc = "Indice\n" + "\n".join(f"{n}. Capitolo {n} .......... {n * 3}" for n in range(1, 7))
    assert is_table_of_contents(toc)
    assert not is_table_of_contents("Art. 1 - Ambito.\nVale per tutti... anche 3 righe.\nFine.")


def test_cleaning_keeps_one_entry_per_page_so_page_numbers_do_not_move():
    toc = "Indice\n" + "\n".join(f"{n}. Voce .......... {n}" for n in range(1, 7))
    assert clean_pages([toc, "", "Testo"]) == ["", "", "Testo"]


# --- il parser vero su un PDF vero --------------------------------------------


def _manuale() -> list[list[str]]:
    header, footer = "Manuale qualita' - rev. 3", "Pagina {n} di 4"
    return [
        [header, "Indice"] + [f"{n}. Capitolo {n} .......... {n + 1}" for n in range(1, 7)] + [footer.format(n=1)],
        [
            header,
            "1. Acquisti",
            "Ogni ordine di acquisto richiede la pro-",
            "cedura di approvazione del responsabile.",
            footer.format(n=2),
        ],
        [
            header,
            "2. Fornitori",
            "I fornitori sono valutati ogni anno dal servizio socio-sanitario.",
            footer.format(n=3),
        ],
        [header, "Il registro dei fornitori si aggiorna a dicembre.", footer.format(n=4)],
    ]


def test_a_pdf_is_cleaned_and_cited_by_bookmark_section():
    content = _pdf(_manuale(), bookmarks=[("Indice", 0), ("1. Acquisti", 1), ("2. Fornitori", 2)])
    units = [(unit.locator, unit.text) for unit in extract_source_units("manuale.pdf", content)]
    assert units == [
        (
            "Sezione: 1. Acquisti, Pagina 2",
            "1. Acquisti\nOgni ordine di acquisto richiede la procedura di approvazione del responsabile.",
        ),
        (
            "Sezione: 2. Fornitori, Pagina 3",
            "2. Fornitori\nI fornitori sono valutati ogni anno dal servizio socio-sanitario.",
        ),
        ("Sezione: 2. Fornitori, Pagina 4", "Il registro dei fornitori si aggiorna a dicembre."),
    ]


def test_without_bookmarks_the_citation_keeps_the_page_only():
    units = extract_source_units("manuale.pdf", _pdf(_manuale()))
    assert [unit.locator for unit in units] == ["Pagina 2", "Pagina 3", "Pagina 4"]
