"""Importazione documenti da cartelle registrate (Modello A).

Filosofia: i diritti sulle cartelle li ha l'account con cui gira Ermes, NON
gli utenti. Qui non vengono mai salvate credenziali: solo il percorso. La
scansione importa i file supportati (.txt/.pdf/.docx/.md/.xlsx/.pptx/.csv/.rtf),
salta i duplicati per
hash del contenuto e registra gli errori senza interrompere il batch.

File cancellati o rinominati: ogni documento importato da una fonte e'
collegato al suo percorso nella cartella (tabella connector_documents, come
per i connettori). Un file sparito dalla cartella toglie il suo documento,
ma solo se la cartella e' stata elencata tutta: cartella irraggiungibile o
errore durante l'elenco non tolgono niente. Un file che c'e' ma non si
riesce a importare (troppo grande, vuoto, bloccato dall'antivirus) non viene
tolto. I caricamenti manuali non sono mai collegati e non vengono mai tolti.

Permessi: ogni file porta con se' chi lo puo' leggere sulla condivisione
(permessi NTFS), con le stesse regole del connettore cartelle
(core/connectors/ntfs_permissions.py). Permessi illeggibili chiudono il
documento. Un file gia' importato e non cambiato riceve comunque i permessi
attuali. Si spegne con ERMES_FOLDER_SOURCES_INHERIT_PERMISSIONS=0.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from core.connectors.ntfs_permissions import ntfs_acl_to_principals, read_ntfs_acl
from core.library_store import storage_relative_path

SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf", ".docx", ".xlsx", ".pptx", ".csv", ".rtf", ".eml", ".msg"}

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".csv": "text/csv",
    ".rtf": "application/rtf",
    ".eml": "message/rfc822",
    ".msg": "application/vnd.ms-outlook",
}

MAX_IMPORT_FILE_BYTES = 50 * 1024 * 1024  # allineato a un limite prudenziale


def _source_key(source: dict) -> str:
    return f"import_source:{source['id']}"


class _StorageFiles:
    """Toglie le copie degli originali scritte da questo modulo nello storage."""

    def __init__(self, storage_dir: str) -> None:
        self.root = Path(storage_dir).resolve()

    def delete(self, storage_path: str) -> bool:
        target = (self.root / storage_path).resolve()
        try:
            target.relative_to(self.root)  # mai fuori dallo storage
        except ValueError:
            return False
        target.unlink(missing_ok=True)
        return True


def scan_import_source(
    store,
    library_id: str,
    source: dict,
    storage_dir: str,
) -> dict:
    """Scan one registered folder and import new documents.

    Returns counts so the API can report exactly what happened. A file that
    cannot be read is counted as failed, never fatal for the rest of the batch.

    `storage_dir` was accepted but never used: this called store.add_document
    with a storage_path pointing under Ermes' own storage tree, but never
    actually copied the file's bytes there — add_document only records
    metadata, it does not write to disk (the upload endpoint in
    api/libraries.py writes the file itself before calling add_document).
    Every scan "succeeded" (imported: [...]), and every one of those imports
    then failed ingestion with "Originale non disponibile", because the row
    pointed at a file that was never created. Found by actually running the
    feature through the browser, not by reading the code.
    """
    root = Path(source["path"])
    result = {
        "path": source["path"],
        "imported": [],
        "skipped_duplicates": [],
        "skipped_unsupported": [],
        "failed": [],
        "removed": [],
    }
    if not root.exists() or not root.is_dir():
        result["failed"].append({"file": str(root), "error": "Cartella non raggiungibile dall'account del server"})
        return result

    from config import cfg
    from core.connector_ingest import link_to_source, principals_allow_list, remove_remote_documents

    inherit = bool(getattr(cfg, "FOLDER_SOURCES_INHERIT_PERMISSIONS", True))
    source_key = _source_key(source)
    storage_files = _StorageFiles(storage_dir)
    try:
        all_files = sorted((p for p in root.rglob("*") if p.is_file()), key=lambda p: str(p).lower())
        complete = True
    except OSError as error:
        # Una sottocartella illeggibile o la condivisione che si stacca:
        # l'elenco non e' completo, quindi non si toglie niente.
        result["failed"].append({"file": str(root), "error": f"Elenco della cartella interrotto: {error}"})
        all_files, complete = [], False
    files = []
    for candidate in all_files:
        if candidate.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(candidate)
        else:
            result["skipped_unsupported"].append(candidate.name)
    if complete:
        # Prima si tolgono i file spariti, poi si importano quelli nuovi: un file
        # rinominato con lo stesso contenuto altrimenti risulterebbe un duplicato
        # del documento con il nome vecchio, che resterebbe al posto suo.
        seen = {file_path.relative_to(root).as_posix() for file_path in files}
        missing = [rid for rid in store.remote_documents(library_id, source_key) if rid not in seen]
        removed_ids: list[str] = []
        remove_remote_documents(store, library_id, source_key, missing, storage_files, removed_ids)
        result["removed"] = [Path(rid).name for rid in removed_ids]
    hash_to_document = store.content_hash_index(library_id)
    known_hashes = set(hash_to_document)
    for file_path in files:
        remote_id = file_path.relative_to(root).as_posix()
        try:
            if file_path.stat().st_size > MAX_IMPORT_FILE_BYTES:
                result["failed"].append({"file": file_path.name, "error": "File troppo grande"})
                continue
            content = file_path.read_bytes()
            if not content:
                result["failed"].append({"file": file_path.name, "error": "File vuoto"})
                continue

            from core.antivirus import AntivirusScanError, scan_document

            try:
                scan_res = scan_document(content, filename=file_path.name, actor="folder_importer")
                if not scan_res.is_clean:
                    virus = scan_res.virus_name or "minaccia rilevata"
                    result["failed"].append({"file": file_path.name, "error": f"File malevolo bloccato ({virus})"})
                    continue
            except AntivirusScanError as scan_err:
                result["failed"].append(
                    {"file": file_path.name, "error": f"Servizio antivirus non disponibile: {scan_err}"}
                )
                continue

            allow_list = (
                principals_allow_list(
                    store, library_id, ntfs_acl_to_principals(read_ntfs_acl(file_path)), file_path.name
                )
                if inherit
                else None
            )
            digest = hashlib.sha256(content).hexdigest()
            if digest in known_hashes:
                # Il file non e' cambiato, i permessi forse si': un accesso
                # tolto sulla condivisione deve sparire anche qui.
                existing = hash_to_document.get(digest)
                if allow_list is not None and existing:
                    store.set_document_acl(library_id, existing, allow_list)
                # Lo stesso contenuto gia' importato da questa o un'altra
                # fonte si collega; un caricamento manuale identico no.
                if existing and (
                    store.remote_document(library_id, source_key, remote_id) == existing
                    or store.remote_link_count(existing) > 0
                ):
                    link_to_source(store, library_id, source_key, remote_id, existing, storage_files)
                result["skipped_duplicates"].append(file_path.name)
                continue
            extension = file_path.suffix.lower()
            linked_before = store.remote_document(library_id, source_key, remote_id)
            stored_filename = f"{digest[:12]}_{file_path.name}"
            destination = Path(storage_dir) / library_id / stored_filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
            document = store.add_document(
                library_id=library_id,
                filename=file_path.name,
                media_type=MEDIA_TYPES[extension],
                content=content,
                storage_path=storage_relative_path(library_id, stored_filename),
                status="queued",
                chunks=[],
                allowed_usernames=allow_list,
            )
            # add_document unisce per nome: se il file e' diventato una nuova
            # versione di un documento non suo (caricamento manuale), non lo
            # si collega, cosi' una cancellazione nella cartella non lo toglie.
            if int(document.get("version", 1)) == 1 or linked_before == document["id"]:
                link_to_source(store, library_id, source_key, remote_id, document["id"], storage_files)
            job = store.start_ingestion_job(library_id, file_path.name, document_id=document["id"])
            known_hashes.add(digest)
            hash_to_document[digest] = document["id"]
            result["imported"].append({"filename": file_path.name, "document_id": document["id"], "job_id": job["id"]})
        except Exception as error:  # un file corrotto non ferma la scansione
            result["failed"].append({"file": file_path.name, "error": str(error)})
    store.touch_import_source(library_id, source["id"])
    return result
