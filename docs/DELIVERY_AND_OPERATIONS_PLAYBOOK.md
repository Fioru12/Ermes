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
| Piu' uffici, molti caricamenti insieme | PostgreSQL, SeaweedFS, worker | `docker compose --profile enterprise up -d` |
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
vero**; la CI prova due istanze con Docker Compose (sessioni e permessi tolti
valgono subito su entrambe), l'installazione della chart a istanza singola e la conservazione dei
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

## Quanti utenti insieme

`python evaluation/load_test.py` avvia un server di prova e simula utenti che
cercano o fanno una domanda ogni secondo circa, mentre qualcuno carica file.
Misure del 24 dicembre 2026: 200 documenti, ricerca testuale, nessun modello AI.

| Dove | Utenti attivi | Richieste al secondo | Mediana | 95% entro | Errori |
|---|---|---|---|---|---|
| PC Windows, SQLite | 10 | 10,5 | 45 ms | 83 ms | 0 |
| PC Windows, SQLite | 25 | 25,0 | 67 ms | 159 ms | 0 |
| PC Windows, SQLite | 50 | 42,0 | 171 ms | 649 ms | 0 |
| PC Windows, SQLite | 100 | 40,2 | 1322 ms | 5324 ms | 9 (`429`) |
| CI Linux, PostgreSQL | 10 | 10,7 | 27 ms | 53 ms | 0 |
| CI Linux, PostgreSQL | 25 | 25,2 | 41 ms | 222 ms | 0 |
| CI Linux, PostgreSQL | 50 | 44,9 | 100 ms | 631 ms | 0 |

Un'istanza si ferma a circa 40-45 richieste al secondo: fino a 50 persone che
lavorano **nello stesso momento** risponde bene, a 100 rallenta. I `429` sono il
limite di 300 richieste al minuto per utente, superato dall'account che prepara
la prova.

E' una prova breve su pochi documenti: va rifatta sul server del cliente. Se si
accende un modello AI, il tempo di risposta dipende da quello e dalla scheda
grafica, non da questi numeri.

## Cosa non c'e'

- Alta disponibilita' automatica di PostgreSQL e SeaweedFS: sono contenitori singoli.
- Misure di carico oltre 50 utenti attivi, o con il modello AI acceso.
- Verifica di sicurezza (penetration test) fatta da terzi.
- Assistenza con tempi garantiti, se non concordata per iscritto con l'autore.
