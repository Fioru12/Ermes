"""Pure-Python Outlook .msg (OLE2 / CFBF) email reader (Passo 5.1).

Reads Microsoft Compound File Binary Format (CFBF) streams directly without
requiring GPL third-party packages (e.g. ``extract-msg``). Supports both
regular FAT streams and mini-FAT streams (< 4096 bytes), extracts MAPI headers,
plain/HTML body, and binary attachments with strict size and cycle guards.
"""

from __future__ import annotations

import email
import struct
from dataclasses import dataclass
from email import policy

OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_FREESECT = 0xFFFFFFFF
_ENDOFCHAIN = 0xFFFFFFFE
_NOSTREAM = 0xFFFFFFFF
_MAX_STREAM_BYTES = 20 * 1024 * 1024
_MAX_DIR_ENTRIES = 10_000


@dataclass(frozen=True)
class ParsedMsg:
    subject: str
    sender: str
    to: str
    cc: str
    date: str
    body_text: str
    body_html: str
    attachments: list[tuple[str, bytes]]


class _CfbfReader:
    """Minimal, cycle-safe OLE2 / CFBF reader for Outlook .msg files."""

    def __init__(self, data: bytes) -> None:
        if len(data) < 512 or data[:8] != OLE2_MAGIC:
            raise ValueError("Firma OLE2/CFBF non valida per un file .msg")
        self._data = data
        # In un file CFBF vero ogni byte appartiene a un solo stream, quindi la
        # somma di quello che si legge non puo' superare il file. Senza questo
        # tetto tanti stream possono puntare alla stessa catena di settori e
        # un file di 1 MB ne fa occupare centinaia in memoria.
        self._read_budget = len(data)
        self._seen_entries: set[int] = set()
        sector_shift, mini_shift = struct.unpack_from("<HH", data, 30)
        self._sector_size = 1 << sector_shift
        self._mini_sector_size = 1 << mini_shift
        if self._sector_size not in (512, 4096) or self._mini_sector_size not in (64, 128):
            raise ValueError("Dimensione settori CFBF non supportata")

        self._first_dir_sector = struct.unpack_from("<I", data, 48)[0]
        self._mini_cutoff = struct.unpack_from("<I", data, 56)[0]
        self._first_minifat_sector = struct.unpack_from("<I", data, 60)[0]
        self._num_minifat_sectors = struct.unpack_from("<I", data, 64)[0]
        self._first_difat_sector = struct.unpack_from("<I", data, 68)[0]
        self._num_difat_sectors = struct.unpack_from("<I", data, 72)[0]

        self._fat = self._load_fat()
        self._dir_entries = self._load_directory()
        self._mini_stream = b""
        self._minifat: list[int] = []
        if self._dir_entries:
            root = self._dir_entries[0]
            if root["start_sector"] not in (_ENDOFCHAIN, _FREESECT) and root["size"] > 0:
                self._mini_stream = self._read_fat_stream(root["start_sector"], root["size"])
            if self._first_minifat_sector not in (_ENDOFCHAIN, _FREESECT) and self._num_minifat_sectors > 0:
                minifat_bytes = self._read_fat_stream(
                    self._first_minifat_sector, self._num_minifat_sectors * self._sector_size
                )
                count = len(minifat_bytes) // 4
                self._minifat = list(struct.unpack_from(f"<{count}I", minifat_bytes, 0))

    def _sector_offset(self, sector: int) -> int:
        return int((sector + 1) * self._sector_size)

    def _read_sector(self, sector: int) -> bytes:
        off = self._sector_offset(sector)
        if off < 0 or off + self._sector_size > len(self._data):
            return b""
        return self._data[off : off + self._sector_size]

    def _load_fat(self) -> list[int]:
        difat = list(struct.unpack_from("<109I", self._data, 76))
        difat_sector = self._first_difat_sector
        visited: set[int] = set()
        entries_per_sector = self._sector_size // 4
        while (
            difat_sector not in (_ENDOFCHAIN, _FREESECT)
            and len(visited) < self._num_difat_sectors + 1
            and len(difat) < len(self._data) // self._sector_size + 109
        ):
            if difat_sector in visited:
                break
            visited.add(difat_sector)
            raw = self._read_sector(difat_sector)
            if len(raw) < self._sector_size:
                break
            vals = struct.unpack_from(f"<{entries_per_sector}I", raw, 0)
            difat.extend(vals[:-1])
            difat_sector = vals[-1]

        # La FAT descrive i settori del file: piu' voci di cosi' vuol dire che
        # la DIFAT ripete gli stessi settori per gonfiare la memoria.
        total_sectors = len(self._data) // self._sector_size
        fat: list[int] = []
        for fat_sec in difat:
            if len(fat) >= total_sectors:
                break
            if fat_sec in (_FREESECT, _ENDOFCHAIN):
                continue
            raw = self._read_sector(fat_sec)
            if len(raw) < self._sector_size:
                continue
            fat.extend(struct.unpack_from(f"<{entries_per_sector}I", raw, 0))
        return fat

    def _read_fat_stream(self, start_sector: int, size: int) -> bytes:
        capped = min(size, _MAX_STREAM_BYTES)
        out = bytearray()
        sec = start_sector
        visited: set[int] = set()
        while sec not in (_ENDOFCHAIN, _FREESECT) and len(out) < capped:
            if sec in visited or sec >= len(self._fat):
                break
            visited.add(sec)
            chunk = self._read_sector(sec)
            if not chunk:
                break
            out.extend(chunk)
            sec = self._fat[sec]
        return bytes(out[:capped])

    def _read_mini_stream(self, start_sector: int, size: int) -> bytes:
        capped = min(size, _MAX_STREAM_BYTES)
        out = bytearray()
        sec = start_sector
        visited: set[int] = set()
        while sec not in (_ENDOFCHAIN, _FREESECT) and len(out) < capped:
            if sec in visited or sec >= len(self._minifat):
                break
            visited.add(sec)
            off = sec * self._mini_sector_size
            if off + self._mini_sector_size > len(self._mini_stream):
                break
            out.extend(self._mini_stream[off : off + self._mini_sector_size])
            sec = self._minifat[sec]
        return bytes(out[:capped])

    def _load_directory(self) -> list[dict]:
        raw = self._read_fat_stream(self._first_dir_sector, _MAX_DIR_ENTRIES * 128)
        entries: list[dict] = []
        for off in range(0, len(raw) - 127, 128):
            name_len = struct.unpack_from("<H", raw, off + 64)[0]
            obj_type = raw[off + 66]
            left_sib, right_sib, child_id = struct.unpack_from("<III", raw, off + 68)
            start_sector = struct.unpack_from("<I", raw, off + 116)[0]
            size = struct.unpack_from("<Q", raw, off + 120)[0]
            if self._sector_size == 512:
                size &= 0xFFFFFFFF
            name = ""
            if 2 <= name_len <= 64:
                name = raw[off : off + name_len - 2].decode("utf-16-le", errors="replace")
            entries.append(
                {
                    "name": name,
                    "type": obj_type,  # 1=storage, 2=stream, 5=root
                    "left": left_sib,
                    "right": right_sib,
                    "child": child_id,
                    "start_sector": start_sector,
                    "size": size,
                }
            )
        return entries

    def _iter_children(self, storage_idx: int) -> list[int]:
        if storage_idx >= len(self._dir_entries):
            return []
        first_child = self._dir_entries[storage_idx]["child"]
        if first_child == _NOSTREAM or first_child >= len(self._dir_entries):
            return []
        result: list[int] = []
        stack = [first_child]
        visited: set[int] = set()
        while stack:
            idx = stack.pop()
            if idx == _NOSTREAM or idx in visited or idx >= len(self._dir_entries):
                continue
            visited.add(idx)
            # Ogni voce ha un solo genitore: se torna in un'altra cartella il
            # file e' costruito per far ripetere il lavoro.
            if idx in self._seen_entries:
                raise ValueError("Struttura .msg non valida: voce condivisa fra piu' cartelle")
            self._seen_entries.add(idx)
            result.append(idx)
            entry = self._dir_entries[idx]
            if entry["left"] != _NOSTREAM:
                stack.append(entry["left"])
            if entry["right"] != _NOSTREAM:
                stack.append(entry["right"])
        return result

    def read_entry(self, idx: int) -> bytes:
        entry = self._dir_entries[idx]
        size = entry["size"]
        if size <= 0 or entry["start_sector"] in (_ENDOFCHAIN, _FREESECT):
            return b""
        if size < self._mini_cutoff and self._mini_stream and self._minifat:
            data = self._read_mini_stream(entry["start_sector"], size)
        else:
            data = self._read_fat_stream(entry["start_sector"], size)
        self._read_budget -= len(data)
        if self._read_budget < 0:
            raise ValueError("Struttura .msg non valida: gli stream superano la dimensione del file")
        return data

    def read_storage_streams(self, storage_idx: int = 0) -> tuple[dict[str, bytes], list[int]]:
        streams: dict[str, bytes] = {}
        sub_storages: list[int] = []
        for idx in self._iter_children(storage_idx):
            entry = self._dir_entries[idx]
            if entry["type"] == 2:
                streams[entry["name"]] = self.read_entry(idx)
            elif entry["type"] == 1:
                sub_storages.append(idx)
        return streams, sub_storages

    def entry_name(self, idx: int) -> str:
        return str(self._dir_entries[idx]["name"])


def _decode_mapi_prop(streams: dict[str, bytes], tag_hex: str) -> str:
    prefix = f"__substg1.0_{tag_hex.upper()}"
    uni_key = f"{prefix}001F"
    if uni_key in streams:
        return streams[uni_key].decode("utf-16-le", errors="replace").rstrip("\x00").strip()
    ansi_key = f"{prefix}001E"
    if ansi_key in streams:
        return streams[ansi_key].decode("cp1252", errors="replace").rstrip("\x00").strip()
    return ""


def parse_msg_bytes(content: bytes) -> ParsedMsg:
    """Parse an Outlook .msg binary payload into structured headers, body, and attachments."""
    reader = _CfbfReader(content)
    streams, sub_storages = reader.read_storage_streams(0)

    subject = _decode_mapi_prop(streams, "0037")
    sender_name = _decode_mapi_prop(streams, "0C1A")
    sender_email = _decode_mapi_prop(streams, "0C1F") or _decode_mapi_prop(streams, "0065")
    sender = f"{sender_name} <{sender_email}>".strip() if sender_name and sender_email else (sender_name or sender_email)
    to = _decode_mapi_prop(streams, "0E04")
    cc = _decode_mapi_prop(streams, "0E03")
    date = ""

    raw_headers = _decode_mapi_prop(streams, "007D")
    if raw_headers:
        hdr_msg = email.message_from_string(raw_headers, policy=policy.default)
        date = str(hdr_msg.get("Date", "") or "").strip()
        if not subject:
            subject = str(hdr_msg.get("Subject", "") or "").strip()
        if not sender:
            sender = str(hdr_msg.get("From", "") or "").strip()
        if not to:
            to = str(hdr_msg.get("To", "") or "").strip()
        if not cc:
            cc = str(hdr_msg.get("Cc", "") or "").strip()

    body_text = _decode_mapi_prop(streams, "1000")
    body_html = _decode_mapi_prop(streams, "1013")
    if not body_html and "__substg1.0_10130102" in streams:
        body_html = streams["__substg1.0_10130102"].decode("utf-8", errors="replace").strip()

    attachments: list[tuple[str, bytes]] = []
    for sub_idx in sub_storages:
        if not reader.entry_name(sub_idx).startswith("__attach_version1.0_"):
            continue
        att_streams, _ = reader.read_storage_streams(sub_idx)
        att_name = _decode_mapi_prop(att_streams, "3707") or _decode_mapi_prop(att_streams, "3704")
        att_data = att_streams.get("__substg1.0_37010102", b"")
        if att_name and att_data:
            attachments.append((att_name, att_data))

    return ParsedMsg(
        subject=subject or "(senza oggetto)",
        sender=sender,
        to=to,
        cc=cc,
        date=date,
        body_text=body_text,
        body_html=body_html,
        attachments=attachments,
    )
