# Messa in produzione

Riscritto il 24 dicembre 2026. La versione precedente descriveva porte,
indirizzi, servizi e segreti che Ermes non ha: i suoi comandi non funzionavano.
Qui ci sono solo comandi che esistono. L'uso quotidiano e' in
[`RUNBOOK.md`](RUNBOOK.md), la guida per chi installa in
[`GUIDA_OPERATIVA_AZIENDA.md`](GUIDA_OPERATIVA_AZIENDA.md).

## Quale configurazione scegliere

| Situazione | Configurazione | Comando |
|---|---|---|
| Un ufficio, un server | SQLite, file sul disco | `docker compose up -d` |
| Piu' uffici, molti caricamenti insieme | PostgreSQL, MinIO, worker | `docker compose --profile enterprise up -d` |
| Kubernetes gia' in uso in azienda | Chart Helm | vedi sotto |

Partire dalla prima. Il passaggio a PostgreSQL si fa dopo, senza perdere dati.

## Profilo aziendale con Docker Compose

Nel `.env`, oltre a `ERMES_ADMIN_PASSWORD`:

```env
POSTGRES_PASSWORD=solo-lettere-e-cifre
ERMES_DATABASE_URL=postgresql://ermes:solo-lettere-e-cifre@postgres:5432/ermes
ERMES_STORAGE_BACKEND=s3
S3_ACCESS_KEY_ID=scelto-da-te
S3_SECRET_ACCESS_KEY=scelto-da-te
ERMES_STORAGE_ENCRYPTION_ENABLED=1
ERMES_STORAGE_ENCRYPTION_KEY=chiave-lunga-e-casuale
```

- La chiave di cifratura va conservata **fuori dal server**. Non entra nei
  backup; se si perde, i file originali non si riaprono.
- La cifratura riguarda i file originali. Il testo indicizzato nel database non
  e' cifrato da Ermes: serve un disco cifrato (BitLocker, LUKS).
- Accendere la cifratura o S3 vale per i file caricati da quel momento. Quelli
  gia' sul disco locale non vengono spostati su S3.

### Passare da SQLite a PostgreSQL

1. Fare un backup e fermare l'applicazione: `docker compose stop app`.
2. Impostare le variabili sopra e avviare il database:
   `docker compose --profile postgres up -d postgres`.
3. Copiare i dati:
   `docker compose run --rm app python scripts/migrate_sqlite_to_postgres.py`.
4. Riavviare con `docker compose --profile enterprise up -d`.

Con PostgreSQL vuoto e biblioteche ancora nel file SQLite Ermes **non parte** e
indica questo passaggio, invece di mostrare un archivio vuoto.

## Kubernetes

```bash
helm upgrade --install ermes ./deploy/helm/ermes-knowledge \
  --namespace ermes --create-namespace \
  --set secrets.adminPassword="$ERMES_ADMIN_PASSWORD"
```

Parte una sola istanza con SQLite e un disco persistente. `helm uninstall` non
cancella il disco.

Per piu' istanze si aggiunge
`-f deploy/helm/ermes-knowledge/values-enterprise.yaml`: servono un PostgreSQL
gia' attivo e un disco condiviso `ReadWriteMany`, perche' utenti, registro di
audit e impostazioni sono file. La chart rifiuta le combinazioni che
perderebbero dati. **Le piu' istanze non sono state provate su un cluster
vero**; la CI prova l'installazione a istanza singola e la conservazione dei
dati dopo la cancellazione del pod.

Chi ha installato la chart fino alla 2.6.0 non aveva nessun disco: fare un
backup e copiarlo fuori dal pod con `kubectl cp` **prima** di aggiornare.

## Controlli prima della consegna

| Controllo | Come |
|---|---|
| Configurazione | `docker compose exec app python -m config.validation` |
| Servizio, database e file | `curl http://SERVER:8502/health` risponde `"status":"healthy"` |
| HTTPS | un reverse proxy davanti (`--profile public` usa Caddy), con `ERMES_COOKIE_SECURE=1` |
| Permessi | con un utente escluso da un documento, cercarne il contenuto: non deve comparire |
| Astensione | una domanda fuori dai documenti: Ermes deve dire che non trova prove |
| Backup | farne uno, copiarlo su un'altra macchina e **provarne il ripristino** |

## Backup

Il backup di Ermes comprende il database (SQLite o PostgreSQL), i file su disco
locale, utenti, audit e impostazioni. **Non** comprende `.env`, la chiave di
cifratura e gli originali su S3: vanno salvati a parte, e il risultato del
backup lo ricorda. Dettagli e ripristino nel [`RUNBOOK.md`](RUNBOOK.md).

## Cosa non c'e'

- Alta disponibilita' automatica di PostgreSQL e MinIO: sono contenitori singoli.
- Misure di carico con molti utenti contemporanei.
- Verifica di sicurezza (penetration test) fatta da terzi.
- Assistenza con tempi garantiti, se non concordata per iscritto con l'autore.
