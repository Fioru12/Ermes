"""Importazione di un documento arrivato da un connettore, con i permessi dell'origine.

Prima del 28 ottobre 2026 lo stesso ciclo era scritto quattro volte (sync
completa e incrementale dell'API, e le due dello scheduler) e nessuna delle
quattro guardava chi potesse vedere il file sull'origine: un documento che
su SharePoint vedevano in tre diventava visibile a tutta la biblioteca.

Regole dei permessi
-------------------
- ``RemoteDocument.allowed_principals is None``: il connettore non sa (o
  l'origine dice "tutti", come un link aperto all'organizzazione). Il
  documento segue le regole della biblioteca, come un caricamento manuale.
- Altrimenti e' l'elenco di chi lo vede sull'origine (email, ``DOMINIO\\utente``
  o nomi utente). Diventa la allow-list per documento gia' esistente
  (``document_acls``): un nome si abbina a un utente Ermes senza distinguere
  maiuscole, e ``DOMINIO\\utente`` vale ``utente``. Chi non e' ancora un
  utente Ermes resta nell'elenco: e' cosi' che gli utenti SSO, creati al
  primo accesso, ritrovano i loro documenti.
- Elenco vuoto o permessi illeggibili: il documento resta visibile solo al
  proprietario della biblioteca e agli amministratori. Un permesso che non si
  riesce a tradurre chiude, non apre.
- I permessi si scrivono nella stessa transazione del documento: non c'e'
  un istante in cui un file riservato e' aperto a tutta la biblioteca.
- Un file gia' importato (stesso contenuto) riceve comunque i permessi
  attuali: un accesso tolto sull'origine sparisce alla sincronizzazione
  successiva anche se il file non e' cambiato.

File cancellati o modificati all'origine
----------------------------------------
- Ogni documento importato da un connettore e' collegato al suo id remoto
  (tabella ``connector_documents``, per biblioteca e origine). Senza questo
  collegamento le cancellazioni segnalate dai connettori non trovavano il
  documento, e un file modificato diventava un secondo documento accanto alla
  versione vecchia, che restava cercabile.
- Un file modificato sostituisce la versione vecchia: il documento vecchio
  viene tolto, se nessun altro file remoto vi e' collegato.
- Un file cancellato (segnalato dal delta del connettore, o assente da una
  scansione completa che il connettore dichiara completa) toglie il suo
  documento. Con un elenco incompleto (limite di file, errore di rete,
  cartella irraggiungibile) non si toglie niente.
- I caricamenti manuali non sono mai collegati e non vengono mai tolti. Per
  questo un file remoto identico a un documento non collegato non viene
  collegato a quel documento: puo' essere un caricamento manuale. Limite
  noto: i documenti importati dai connettori prima di questo collegamento
  restano non collegati e vanno tolti a mano se spariscono dall'origine.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from typing import Any

from core.connectors.base import BaseConnector, ListingReport, RemoteDocument
from core.document_parser import extract_source_units
from core.library_store import LegalHoldError, LibraryNotFoundError, LibraryStore, storage_relative_path

_logger = logging.getLogger(__name__)


def _known_usernames() -> dict[str, str]:
    """Nomi degli account locali, per restituire la grafia esatta di Ermes."""
    try:
        from config import cfg
        from core.governance import list_users

        return {str(u["username"]).lower(): str(u["username"]) for u in list_users(cfg.USERS_FILE) if u.get("username")}
    except Exception as error:  # l'elenco serve solo alla grafia: senza, si usa il nome dell'origine
        _logger.warning("Elenco utenti non leggibile per i permessi dei connettori: %s", error)
        return {}


def resolve_principals(principals: tuple[str, ...] | list[str], known: dict[str, str]) -> list[str]:
    """Traduce i nomi dell'origine in nomi utente Ermes."""
    resolved = set()
    for principal in principals:
        name = str(principal or "").strip()
        if "\\" in name:
            name = name.rsplit("\\", 1)[1]
        if name:
            resolved.add(known.get(name.lower(), name))
    return sorted(resolved)


def source_allow_list(store: LibraryStore, library_id: str, document: RemoteDocument) -> list[str] | None:
    """La allow-list per il documento, None se segue le regole della biblioteca."""
    return principals_allow_list(store, library_id, document.allowed_principals, document.name)


def principals_allow_list(
    store: LibraryStore, library_id: str, principals: tuple[str, ...] | None, name: str
) -> list[str] | None:
    """Traduce chi vede il file sull'origine nella allow-list per documento.

    Usata dai connettori e dalle cartelle registrate come fonti
    (core/folder_importer.py): stesse regole per le due strade.
    """
    if principals is None:
        return None
    users = resolve_principals(principals, _known_usernames())
    if users:
        return users
    _logger.warning(
        "Permessi di %s non traducibili: visibile solo al proprietario della biblioteca e agli amministratori",
        name,
    )
    owner = str(store.get_library(library_id).get("owner_id", "") or "")
    # Il proprietario vede comunque i documenti della sua biblioteca: basta
    # che l'elenco non sia vuoto, perche' un elenco vuoto toglie il vincolo.
    return [owner or "-"]


def import_remote_document(
    store: LibraryStore,
    library_id: str,
    document: RemoteDocument,
    hash_index: dict[str, str],
    storage_provider: Any,
    source_key: str | None = None,
) -> str:
    """Importa un documento remoto. Restituisce "imported", "duplicate" o "skipped".

    `hash_index` (impronta del contenuto -> id del documento) viene aggiornato,
    cosi' lo stesso file presente due volte nella stessa sincronizzazione
    viene importato una volta sola.

    Con `source_key` il documento viene collegato al suo id remoto, e la
    versione precedente dello stesso file remoto, se diversa, viene tolta.
    """
    allow_list = source_allow_list(store, library_id, document)
    if document.unchanged:
        # Contenuto non riletto: contano solo i permessi.
        linked = store.remote_document(library_id, source_key, document.id) if source_key else None
        if linked and allow_list is not None:
            store.set_document_acl(library_id, linked, allow_list)
        return "duplicate" if linked else "skipped"
    linked_before = store.remote_document(library_id, source_key, document.id) if source_key else None
    digest = hashlib.sha256(document.content).hexdigest()
    existing = hash_index.get(digest)
    if existing:
        if allow_list is not None:
            store.set_document_acl(library_id, existing, allow_list)
        if source_key and store.remote_link_count(existing) > 0:
            link_to_source(
                store, library_id, source_key, document.id, existing, storage_provider, document.version
            )
        return "duplicate"

    units = extract_source_units(document.name, document.content)
    chunks = [(unit.text, unit.locator) for unit in units]
    if not chunks or not chunks[0][0]:
        chunks = [(document.name, "Titolo")]

    stored_rel = storage_relative_path(library_id, f"{digest[:12]}_{document.name}")
    storage_provider.save(stored_rel, document.content)
    created = store.add_document(
        library_id=library_id,
        filename=document.name,
        media_type=document.media_type,
        content=document.content,
        storage_path=stored_rel,
        status="ready",
        chunks=chunks,
        allowed_usernames=allow_list,
    )
    hash_index[digest] = created["id"]
    if source_key:
        if int(created.get("version", 1)) == 1 or linked_before == created["id"]:
            link_to_source(
                store, library_id, source_key, document.id, created["id"], storage_provider, document.version
            )
        else:
            # add_document unisce per nome: il file remoto e' diventato una
            # nuova versione di un documento che non era suo (un caricamento
            # manuale o un file di un'altra origine con lo stesso nome). Non lo
            # si collega, cosi' una cancellazione all'origine non lo toglie.
            _logger.warning(
                "%s ha lo stesso nome di un documento non importato da questa origine: aggiunto come nuova versione,"
                " non verra' tolto se sparisce dall'origine",
                document.name,
            )
    return "imported"


def link_to_source(
    store: LibraryStore,
    library_id: str,
    source_key: str,
    remote_id: str,
    document_id: str,
    storage_provider: Any,
    version: str = "",
) -> None:
    """Collega il documento al file d'origine; toglie la versione vecchia se resta senza file."""
    previous = store.link_remote_document(library_id, source_key, remote_id, document_id, version)
    if previous:
        _delete_if_orphan(store, library_id, previous, storage_provider)


def _delete_if_orphan(store: LibraryStore, library_id: str, document_id: str, storage_provider: Any) -> bool:
    """Toglie il documento se nessun file remoto vi e' piu' collegato."""
    if store.remote_link_count(document_id) > 0:
        return False
    try:
        paths = store.delete_document(library_id, document_id)
    except LibraryNotFoundError:
        return False  # gia' tolto, per esempio a mano
    except LegalHoldError:
        _logger.warning("Documento %s sotto blocco legale: resta anche se e' sparito dall'origine", document_id)
        return False
    for path in paths:
        try:
            storage_provider.delete(path)
        except Exception as error:  # il documento non e' piu' cercabile: il file resta solo su disco
            _logger.warning("File originale %s non rimosso: %s", path, error)
    return True


def remove_remote_documents(
    store: LibraryStore,
    library_id: str,
    source_key: str,
    remote_ids: list[str],
    storage_provider: Any,
    removed_ids: list[str] | None = None,
) -> int:
    """Toglie i documenti dei file cancellati all'origine. Restituisce quanti ne ha tolti.

    Se `removed_ids` e' una lista, ci aggiunge gli id remoti dei documenti tolti.
    """
    removed = 0
    for remote_id in remote_ids:
        document_id = store.unlink_remote_document(library_id, source_key, remote_id)
        if document_id and _delete_if_orphan(store, library_id, document_id, storage_provider):
            removed += 1
            if removed_ids is not None:
                removed_ids.append(remote_id)
    return removed


def prune_missing_documents(store: LibraryStore, library_id: str, connector: Any, storage_provider: Any) -> int:
    """Dopo una scansione completa, toglie i documenti dei file non piu' presenti.

    Non fa niente se il connettore non dichiara un elenco completo
    (``connector.listing``): un elenco parziale non dice cosa e' stato
    cancellato.
    """
    listing: ListingReport | None = getattr(connector, "listing", None)
    if listing is None or not listing.complete:
        return 0
    source_key = connector.source_key()
    missing = [
        remote_id for remote_id in store.remote_documents(library_id, source_key) if remote_id not in listing.seen_ids
    ]
    return remove_remote_documents(store, library_id, source_key, missing, storage_provider)


@dataclass
class SyncReport:
    """Esito di una sincronizzazione, uguale per l'API e per quella automatica."""

    imported: int = 0
    duplicates: int = 0
    deleted: int = 0
    found: int = 0
    next_delta_token: str | None = None
    errors: list[str] = field(default_factory=list)


def _malware_error(document: RemoteDocument, actor: str) -> str:
    """Perche' il documento non va importato, o "" se e' pulito. L'antivirus assente solleva."""
    from core.antivirus import scan_document

    result = scan_document(document.content, filename=document.name, actor=actor)
    return "" if result.is_clean else f"File malevolo bloccato ({result.virus_name or 'minaccia rilevata'})"


def sync_connector(
    store: LibraryStore,
    library_id: str,
    connector: BaseConnector,
    storage_provider: Any,
    actor: str,
    incremental: bool = False,
    delta_token: str | None = None,
) -> SyncReport:
    """Porta in biblioteca cio' che c'e' all'origine. Unica strada, per API e scheduler.

    Prima erano tre copie: solo una passava l'antivirus, e in un'altra un file
    illeggibile fermava tutta la sincronizzazione, ogni volta. Un file che non
    si importa finisce in `errors` e gli altri proseguono.
    """
    from core.antivirus import AntivirusScanError

    report = SyncReport()
    source_key = connector.source_key()
    legacy_key = connector.legacy_source_key()
    documents: Iterator[RemoteDocument]

    if incremental:
        delta = connector.fetch_delta(delta_token)
        report.errors += delta.errors
        report.next_delta_token = delta.next_delta_token
        documents = iter(delta.updated_documents)
        touched = [*delta.deleted_document_ids, *(d.id for d in delta.updated_documents)]
        if legacy_key:
            store.adopt_remote_documents(library_id, legacy_key, source_key, touched)
        # Si cerca per id remoto collegato, mai per nome: un caricamento
        # manuale con lo stesso nome non va toccato.
        report.deleted += remove_remote_documents(
            store, library_id, source_key, list(delta.deleted_document_ids), storage_provider
        )
    else:
        documents = connector.iter_documents(store.remote_versions(library_id, source_key))

    if legacy_key and connector.listing is not None:
        store.adopt_remote_documents(library_id, legacy_key, source_key, list(connector.listing.seen_ids))
    # Prima si tolgono i file spariti, poi si importano quelli nuovi: un file
    # rinominato con lo stesso contenuto altrimenti risulterebbe un duplicato
    # del documento con il nome vecchio, che resterebbe al posto suo.
    report.deleted += prune_missing_documents(store, library_id, connector, storage_provider)
    known_hashes = store.content_hash_index(library_id)

    def only_permissions(document: RemoteDocument) -> None:
        # Il nuovo contenuto non entra, ma un accesso tolto all'origine deve
        # sparire anche dalla versione gia' in biblioteca.
        import_remote_document(
            store, library_id, replace(document, content=b"", unchanged=True), known_hashes, storage_provider, source_key
        )

    for document in documents:
        report.found += 1
        try:
            if not document.unchanged and (malware := _malware_error(document, actor)):
                _logger.warning("Antivirus ha bloccato il documento remoto %s: %s", document.name, malware)
                report.errors.append(f"{document.name}: {malware}")
                only_permissions(document)
                continue
            outcome = import_remote_document(store, library_id, document, known_hashes, storage_provider, source_key)
        except AntivirusScanError as error:
            _logger.error("Antivirus non disponibile durante la sincronizzazione: %s", error)
            report.errors.append(f"{document.name}: Servizio antivirus non disponibile ({error})")
            # Il file non e' entrato per un guasto nostro: va ripreso.
            report.next_delta_token = delta_token
            only_permissions(document)
            continue
        except Exception as error:
            _logger.warning("Documento remoto %s non importato: %s", document.name, error)
            report.errors.append(f"{document.name}: {error}")
            only_permissions(document)
            continue
        if outcome == "imported":
            report.imported += 1
        elif outcome == "duplicate":
            report.duplicates += 1

    if not incremental:
        # Si leggono alla fine: i file si scaricano uno alla volta qui sopra.
        report.errors += connector.errors
    return report
