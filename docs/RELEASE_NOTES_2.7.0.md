# Ermes 2.7.0 — Il profilo aziendale funziona davvero

## Leggi prima di aggiornare

**Se hai impostato `ERMES_DATABASE_URL`: i tuoi dati sono ancora in SQLite.**
Fino alla 2.6.0 l'applicazione e il worker ignoravano quell'indirizzo e
usavano il file locale, senza dirlo. Dalla 2.7.0 lo usano. Se PostgreSQL e'
vuoto e ci sono biblioteche nel file locale, Ermes non parte e ti chiede di
lanciare `python scripts/migrate_sqlite_to_postgres.py`.

**Se hai acceso la cifratura senza una chiave: i file non erano protetti.**
Veniva usata una chiave scritta nel codice pubblico. Ora senza chiave Ermes non
parte. Imposta `ERMES_STORAGE_ENCRYPTION_KEY`; i file vecchi si leggono ancora,
ma vanno ricaricati per proteggerli.

**Se hai PostgreSQL con la password `ermes_change_me`: cambiala.** Non c'e' piu'
una password predefinita.

**Se usi la chart Helm: fai un backup e copialo fuori dal pod (`kubectl cp`)
prima di aggiornare.** La chart non aveva un disco persistente.

**Con Docker Compose tutto il `.env` arriva ora al container.** Impostazioni
scritte da tempo e mai applicate possono entrare in funzione: rileggilo.

## Correzioni di sicurezza

- Un redattore escluso da un documento poteva cancellarlo, o sostituirlo
  caricando un file con lo stesso nome.
- Cancellando l'unica persona autorizzata a un documento, il documento diventava
  visibile a tutta la biblioteca. Ora passa all'amministratore.
- Il blocco legale non impediva di cancellare documento o biblioteca.
- I documenti eliminati dalle regole di conservazione restavano nelle ricerche,
  e l'eliminazione definitiva lasciava i file originali su disco.
- I file importati da cartelle e pacchetti non venivano cifrati.

## Altre correzioni

- Lo storage S3 non poteva funzionare: mancava il driver (`boto3`). MinIO, archiviato
  dai suoi autori e non piu' scaricabile, e' sostituito da SeaweedFS
  (`MINIO_BIND` diventa `STORAGE_BIND`). Chi ha gia' un MinIO avviato puo' continuare a
  usarlo indicandolo in `S3_ENDPOINT_URL`.
- La connessione a PostgreSQL si riapre dopo un riavvio del database.
- Il backup comprende PostgreSQL e tutte le impostazioni in `data/`.
- L'importazione da webhook salva il file originale.
- La chart Helm ha un disco persistente e parte con una sola istanza.

## Cosa non e' stato provato

Piu' istanze insieme su un cluster Kubernetes vero, un servizio S3 diverso da SeaweedFS, il
carico oltre 50 utenti attivi. Non c'e' stata una verifica di sicurezza
di terzi.
