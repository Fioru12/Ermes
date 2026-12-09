# Ermes 2.6.0 — Correzione di sicurezza, backup affidabile

## Aggiorna se usi i permessi sui singoli documenti

Nelle versioni **dalla 2.3.0 alla 2.5.0** un utente con accesso a una biblioteca
poteva leggere documenti da cui era escluso:

- fogli CSV e XLSX riservati, con una domanda ("quanto", "totale", "elenca") o
  interrogandoli direttamente (`query-table`, `schema`);
- nomi e identificativi dei documenti riservati nell'elenco dei caricamenti;
- nei canali Slack, Teams e Telegram, i documenti visibili a chi aveva
  collegato il canale.

Il controllo di accesso alla biblioteca intera non era interessato. Se non puoi
aggiornare subito, sposta i documenti riservati in una biblioteca separata, con
i soli membri autorizzati, e scollega i canali di chat.

## Fai un backup nuovo dopo l'aggiornamento

- Il backup fatto mentre l'applicazione era in uso poteva non contenere le
  ultime scritture, pur risultando riuscito.
- `scripts/backup.py` non salvava la biblioteca ne' i documenti caricati, e
  metteva `.env` nell'archivio. Controlla chi ha accesso agli archivi gia'
  fatti con lo script e, se serve, cambia le password che contenevano.

## Cambi di comportamento

- Nei canali di chat si usano solo i documenti senza restrizioni.
- Con Docker Compose, Ollama, MinIO e Langfuse rispondono solo al computer che
  li ospita. Per aprirli di proposito: `OLLAMA_BIND`, `MINIO_BIND`,
  `LANGFUSE_BIND`. Le password predefinite di MinIO e Langfuse vanno cambiate.
- `scripts/backup.py` non include piu' `.env`: conservane una copia protetta.

## Licenza

Dalla 2.6.0 Ermes e' distribuito con **PolyForm Noncommercial 1.0.0**: il codice
resta leggibile, ma l'uso aziendale richiede un accordo scritto con l'autore.
Le versioni fino alla 2.5.0 restano sotto GPL-3.0-or-later.

## Novita' principali

- Passaggio citato evidenziato nel PDF; PDF piu' puliti e citati per sezione.
- Permessi NTFS ereditati dalle cartelle di rete; i file cancellati o
  rinominati all'origine spariscono anche da Ermes.
- Email Outlook `.msg`; lettura di archivi Office e PDF piu' sicura.
- Migrazioni numerate del database; vettori piu' compatti e veloci.
- Opzioni spente di default: Docling, citazioni verificate, reranker
  multilingue, contesto di documento e sezione per la ricerca a vettori.

Dettagli e misure nel [CHANGELOG](../CHANGELOG.md).
