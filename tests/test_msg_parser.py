"""Tests for pure-Python Outlook .msg (OLE2/CFBF) email parsing (Passo 5.1)."""

from __future__ import annotations

import struct

import pytest

from core.document_parser import DocumentParseError, chunk_source_units, extract_source_units
from core.input_validator import validate_and_scan_document
from core.library_store import LibraryStore
from core.msg_parser import OLE2_MAGIC, parse_msg_bytes


def _build_minimal_cfbf_msg(
    root_streams: dict[str, bytes],
    attachments: list[dict[str, bytes]] | None = None,
) -> bytes:
    """Build a valid minimal OLE2/CFBF v3 (512-byte sector) .msg binary in memory."""
    sector_size = 512
    entries: list[dict] = []
    # Entry 0: Root Entry (type=5)
    entries.append({"name": "Root Entry", "type": 5, "left": 0xFFFFFFFF, "right": 0xFFFFFFFF, "child": 0xFFFFFFFF, "data": b""})

    # Add root streams + attachment sub-storages
    root_children: list[int] = []
    for name, payload in root_streams.items():
        idx = len(entries)
        entries.append({"name": name, "type": 2, "left": 0xFFFFFFFF, "right": 0xFFFFFFFF, "child": 0xFFFFFFFF, "data": payload})
        root_children.append(idx)

    for att_i, att_streams in enumerate(attachments or []):
        att_idx = len(entries)
        entries.append(
            {
                "name": f"__attach_version1.0_#{att_i:08X}",
                "type": 1,
                "left": 0xFFFFFFFF,
                "right": 0xFFFFFFFF,
                "child": 0xFFFFFFFF,
                "data": b"",
            }
        )
        root_children.append(att_idx)
        att_children: list[int] = []
        for sname, spayload in att_streams.items():
            sidx = len(entries)
            entries.append({"name": sname, "type": 2, "left": 0xFFFFFFFF, "right": 0xFFFFFFFF, "child": 0xFFFFFFFF, "data": spayload})
            att_children.append(sidx)
        # Link attachment children as a simple right-sibling chain
        if att_children:
            entries[att_idx]["child"] = att_children[0]
            for a, b in zip(att_children, att_children[1:]):
                entries[a]["right"] = b

    if root_children:
        entries[0]["child"] = root_children[0]
        for a, b in zip(root_children, root_children[1:]):
            entries[a]["right"] = b

    # Allocate sectors:
    # Sector 0: FAT
    # Sector 1..D: Directory
    # Remaining sectors: stream data (always regular FAT sectors by setting mini_cutoff = 0)
    dir_entries_per_sector = sector_size // 128
    num_dir_sectors = (len(entries) + dir_entries_per_sector - 1) // dir_entries_per_sector

    sectors: list[bytes] = [b""] * (1 + num_dir_sectors)
    fat: list[int] = [0xFFFFFFFF] * (sector_size // 4)
    fat[0] = 0xFFFFFFFD  # FATSECT
    for s in range(1, 1 + num_dir_sectors):
        fat[s] = s + 1 if s < num_dir_sectors else 0xFFFFFFFE

    for entry in entries:
        if entry["type"] != 2 or not entry["data"]:
            entry["start"] = 0xFFFFFFFE
            entry["size"] = 0
            continue
        data = entry["data"]
        entry["size"] = len(data)
        start = len(sectors)
        entry["start"] = start
        n_sec = (len(data) + sector_size - 1) // sector_size
        for i in range(n_sec):
            chunk = data[i * sector_size : (i + 1) * sector_size]
            chunk = chunk.ljust(sector_size, b"\x00")
            sec_id = len(sectors)
            sectors.append(chunk)
            fat[sec_id] = sec_id + 1 if i + 1 < n_sec else 0xFFFFFFFE

    # Pack directory entries
    dir_buf = bytearray()
    for entry in entries:
        name_utf16 = (entry["name"] + "\x00").encode("utf-16-le")
        raw_entry = bytearray(128)
        raw_entry[0 : len(name_utf16)] = name_utf16
        struct.pack_into("<H", raw_entry, 64, len(name_utf16))
        raw_entry[66] = entry["type"]
        raw_entry[67] = 1  # color: black
        struct.pack_into("<III", raw_entry, 68, entry["left"], entry["right"], entry["child"])
        struct.pack_into("<I", raw_entry, 116, entry["start"])
        struct.pack_into("<Q", raw_entry, 120, entry["size"])
        dir_buf.extend(raw_entry)
    while len(dir_buf) < num_dir_sectors * sector_size:
        dir_buf.extend(b"\x00" * 128)
    for i in range(num_dir_sectors):
        sectors[1 + i] = bytes(dir_buf[i * sector_size : (i + 1) * sector_size])

    # Pack FAT sector 0
    sectors[0] = struct.pack(f"<{len(fat)}I", *fat)

    # Pack 512-byte CFBF header
    header = bytearray(512)
    header[0:8] = OLE2_MAGIC
    struct.pack_into("<HH", header, 24, 0x003E, 0x0003)  # minor, major v3
    struct.pack_into("<H", header, 28, 0xFFFE)  # little-endian
    struct.pack_into("<HH", header, 30, 9, 6)  # 512-byte sectors, 64-byte mini-sectors
    struct.pack_into("<I", header, 44, 1)  # 1 FAT sector
    struct.pack_into("<I", header, 48, 1)  # first directory sector = 1
    struct.pack_into("<I", header, 56, 0)  # mini stream cutoff = 0 (all in regular FAT)
    struct.pack_into("<I", header, 60, 0xFFFFFFFE)  # no miniFAT
    struct.pack_into("<I", header, 68, 0xFFFFFFFE)  # no DIFAT chain
    difat = [0xFFFFFFFF] * 109
    difat[0] = 0
    struct.pack_into("<109I", header, 76, *difat)

    return bytes(header) + b"".join(sectors)


def _sample_msg_bytes() -> bytes:
    return _build_minimal_cfbf_msg(
        root_streams={
            "__substg1.0_0037001F": "Conferma condizioni fornitura 2026".encode("utf-16-le"),
            "__substg1.0_0C1A001F": "Mario Rossi".encode("utf-16-le"),
            "__substg1.0_0C1F001F": "mario.rossi@fornitore.example".encode("utf-16-le"),
            "__substg1.0_0E04001F": "acquisti@azienda.example".encode("utf-16-le"),
            "__substg1.0_007D001F": "Date: Mon, 12 Oct 2026 09:30:00 +0200\r\n".encode("utf-16-le"),
            "__substg1.0_1000001F": "Confermiamo lo sconto del 12% sugli ordini sopra i 500 pezzi.".encode("utf-16-le"),
        },
        attachments=[
            {
                "__substg1.0_3707001F": "listino-riservato.txt".encode("utf-16-le"),
                "__substg1.0_37010102": b"Codice Z90: prezzo unitario 18,50 EUR, consegna in 48 ore.",
            }
        ],
    )


def test_parse_msg_bytes_extracts_headers_body_and_attachments():
    parsed = parse_msg_bytes(_sample_msg_bytes())
    assert parsed.subject == "Conferma condizioni fornitura 2026"
    assert "Mario Rossi" in parsed.sender
    assert "mario.rossi@fornitore.example" in parsed.sender
    assert parsed.to == "acquisti@azienda.example"
    assert "12 Oct 2026" in parsed.date
    assert "sconto del 12%" in parsed.body_text
    assert len(parsed.attachments) == 1
    assert parsed.attachments[0][0] == "listino-riservato.txt"
    assert b"Codice Z90" in parsed.attachments[0][1]


def test_extract_source_units_and_validation_for_outlook_msg(tmp_path):
    raw = _sample_msg_bytes()
    ok, safe = validate_and_scan_document("conferma-fornitura.msg", raw)
    assert ok is True
    assert safe == "conferma-fornitura.msg"

    bad_ok, bad_reason = validate_and_scan_document("finto.msg", b"not an ole2 file")
    assert bad_ok is False
    assert ".msg" in bad_reason

    units = extract_source_units("conferma-fornitura.msg", raw)
    assert len(units) == 2
    assert units[0].locator.startswith("Email: Conferma condizioni fornitura 2026")
    assert "sconto del 12%" in units[0].text
    assert "Allegato listino-riservato.txt" in units[1].locator
    assert "Codice Z90" in units[1].text

    # End-to-end indexing and search in LibraryStore
    store = LibraryStore(database_path=tmp_path / "msg_test.sqlite3")
    lib = store.create_library("Acquisti", "Email fornitori", visibility="shared", owner_id="admin")
    chunks = chunk_source_units(units)
    store.add_document(lib["id"], "conferma-fornitura.msg", "application/vnd.ms-outlook", raw, "conferma.msg", chunks=chunks)

    hits = store.search_documents(lib["id"], "Quanto costa il codice Z90?")
    assert hits
    assert "18,50 EUR" in hits[0]["excerpt"]
    assert "listino-riservato.txt" in hits[0]["citation"]["locator"]


def test_invalid_msg_raises_document_parse_error():
    with pytest.raises(DocumentParseError):
        extract_source_units("rotto.msg", b"non e' un file ole2")


def _msg_with_shared_chain(n_streams: int, data_sectors: int) -> bytes:
    """Un .msg ostile: tutti gli stream puntano alla stessa catena di settori."""
    end, free, fat_marker, size_sector = 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFD, 512
    dir_sectors = (n_streams + 4) // 4
    fat_sectors = 1
    while fat_sectors * 128 < fat_sectors + dir_sectors + data_sectors:
        fat_sectors += 1
    first_dir = fat_sectors
    first_data = first_dir + dir_sectors
    fat = [fat_marker] * fat_sectors
    fat += [first_dir + i + 1 for i in range(dir_sectors - 1)] + [end]
    fat += [first_data + i + 1 for i in range(data_sectors - 1)] + [end]
    fat += [free] * (fat_sectors * 128 - len(fat))

    def entry(name: str, kind: int, right: int, child: int, start: int, size: int) -> bytes:
        raw = name.encode("utf-16-le")
        out = bytearray(128)
        out[: len(raw)] = raw
        struct.pack_into("<H", out, 64, len(raw) + 2)
        out[66] = kind
        struct.pack_into("<III", out, 68, free, right, child)
        struct.pack_into("<I", out, 116, start)
        struct.pack_into("<Q", out, 120, size)
        return bytes(out)

    entries = [entry("Root Entry", 5, free, 1, end, 0)]
    for i in range(1, n_streams + 1):
        right = i + 1 if i < n_streams else free
        entries.append(entry(f"s{i}", 2, right, free, first_data, data_sectors * size_sector))
    entries += [bytes(128)] * (dir_sectors * 4 - len(entries))

    header = bytearray(size_sector)
    header[:8] = OLE2_MAGIC
    struct.pack_into("<HH", header, 30, 9, 6)
    struct.pack_into("<I", header, 48, first_dir)
    struct.pack_into("<I", header, 56, 4096)
    struct.pack_into("<IIII", header, 60, end, 0, end, 0)
    struct.pack_into("<109I", header, 76, *(list(range(fat_sectors)) + [free] * (109 - fat_sectors)))
    table = struct.pack(f"<{len(fat)}I", *fat)
    return bytes(header) + table + b"".join(entries) + b"A" * (data_sectors * size_sector)


def test_streams_sharing_the_same_sectors_are_rejected_without_using_memory():
    import tracemalloc

    content = _msg_with_shared_chain(n_streams=200, data_sectors=2048)  # 1 MB
    tracemalloc.start()
    try:
        with pytest.raises(DocumentParseError):
            extract_source_units("bomba.msg", content)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 10 * len(content)
