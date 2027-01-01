# Changelog

Registro leggibile del lavoro su questo progetto. Per i finding tecnici completi, [docs/AUDIT_2026-08-19.md](docs/AUDIT_2026-08-19.md) e [docs/CODE_REVIEW.md](docs/CODE_REVIEW.md). La roadmap per fasi e il registro delle sessioni (`ROADMAP_V2.md`, `WORK_PROGRESS.md`) sono stati tolti dall'albero pubblico il 18 settembre 2026: la cronologia Git li conserva.

## v2.11.1 — La X spegne davvero Ermes

Note di versione in [docs/RELEASE_NOTES_2.11.1.md](docs/RELEASE_NOTES_2.11.1.md).

## 2027-01-01 — La X spegne davvero Ermes

Chiudendo la finestra restavano accesi, nascosti, il motore e Ollama; "Esci da Ermes" lasciava acceso Ollama. Ora la X spegne tutto cio' che Ermes ha avviato, e lo fa Windows anche se il programma si blocca. Un Ollama gia' acceso prima non viene toccato. Sul PC che serve i colleghi la X chiude solo la finestra, con un avviso.

La finestra usa un profilo suo, separato dal browser: dopo l'aggiornamento serve rifare l'accesso una volta.

## v2.11.0 — Ermes dagli altri PC dell'ufficio

Note di versione in [docs/RELEASE_NOTES_2.11.0.md](docs/RELEASE_NOTES_2.11.0.md).

## 2027-01-01 — Quando Ermes non risponde, dice dove guardare

Se la verifica scarta tutti i passaggi trovati, Ermes continua a dire che non ha una risposta, ma ora nomina le sezioni che potrebbero parlarne, senza riportarne il testo. Nelle prove quella giusta c'era in 14 rinunce sbagliate su 17. Nomina solo documenti che la persona puo' leggere.

## 2027-01-01 — Le risposte scritte dal modello locale arrivano, e riportano la regola

Con "Qualita' migliore" il modello ragionava fino a superare il tempo limite: quasi sempre si vedevano solo gli estratti, dopo un minuto. Ora la risposta arriva in pochi secondi e riporta la regola del documento invece di trarre conclusioni, che a volte erano sbagliate. Stessa correzione del ragionamento per riassunti e HyDE. Misure e limiti in [docs/RETRIEVAL_EVALUATION.md](docs/RETRIEVAL_EVALUATION.md).

Riscritti `docs/DESCRIZIONE_PROGETTO.md` e `docs/ONE_PAGER.md`: contenevano affermazioni non vere.

## 2027-01-01 — Ermes dagli altri PC dell'ufficio, senza un server

L'Ermes installato su Windows si usava solo dal PC dove si trova: per farlo usare ai colleghi serviva un server con Docker. Ora la voce "Ermes sugli altri PC dell'ufficio" del menu Start apre un secondo ingresso, solo cifrato e solo per la rete locale, con un certificato di quel PC e la regola di Windows Firewall. Resta spento finche' qualcuno non lo attiva, e si rifiuta con una password dell'amministratore debole. Istruzioni e limiti in [docs/GUIDA_OPERATIVA_AZIENDA.md](docs/GUIDA_OPERATIVA_AZIENDA.md).

Il link con cui una persona sceglie la password usa ora l'indirizzo che quella persona puo' raggiungere (`ERMES_PUBLIC_URL`, impostato da solo in questo caso) e non piu' sempre quello aperto dall'amministratore.

In CI un nuovo push su una pull request ferma i controlli di quello precedente.

## v2.10.0 — Ermes dentro gli strumenti che usi gia'

Note di versione in [docs/RELEASE_NOTES_2.10.0.md](docs/RELEASE_NOTES_2.10.0.md).

## 2026-12-29 — Ermes negli strumenti compatibili con OpenAI

Un programma che accetta un indirizzo "compatibile con OpenAI" puo' interrogare le biblioteche di Ermes (`/api/openai/v1`), con gli stessi permessi, controlli e fonti della pagina web. Guida in [docs/INTEGRATION_GUIDE.md](docs/INTEGRATION_GUIDE.md#10-strumenti-compatibili-con-openai).

## 2026-12-29 — Modelli decisori per controllare le risposte

Il controllo delle risposte puo' usare i modelli "decisori" di Ollama, che danno la probabilita' di un si' invece di scrivere. Con `ERMES_EVIDENCE_VERIFIER_MODEL=nemotron-3.5-decision:8b` la suite PMI passa da 152 a 167 domande su 178, in circa il doppio del tempo. Nessun default cambia. Misure in [docs/RETRIEVAL_EVALUATION.md](docs/RETRIEVAL_EVALUATION.md).

## 2026-12-29 — Un modello che non risponde non vale come un "no"

Alcuni modelli (provato: `gpt-oss:20b`) ragionano anche quando si chiede loro di non farlo e danno una risposta vuota. Il controllo delle risposte leggeva il vuoto come "no": scartava tutte le fonti e segnava la risposta come controllata. Ora la verifica risulta non eseguita, e chi legge vede l'avviso.

## v2.9.0 — Connettori affidabili e risposte piu' controllate

Note di versione in [docs/RELEASE_NOTES_2.9.0.md](docs/RELEASE_NOTES_2.9.0.md).

## 2026-12-28 — Ognuno sceglie la propria password

Creando un account senza password iniziale, l'amministratore riceve un link da mandare alla persona, che la password se la sceglie da sola. Prima l'amministratore conosceva la password di tutti. Lo stesso link serve a chi l'ha dimenticata ("Link per la password" in Accessi e chiavi API).

Il link vale una volta sola e 72 ore. Sul disco resta solo la sua impronta, e il codice sta nella parte dell'indirizzo che il browser non manda al server. Una password impostata a mano, un link piu' nuovo o un account disattivato lo annullano; usarlo chiude le sessioni aperte. L'amministratore iniziale resta gestito dalla configurazione. Voce C-30 del catalogo.

## 2026-12-28 — A chi rivolgersi quando la risposta non c'e'

Ogni biblioteca puo' avere un proprio consiglio per quando Ermes non trova la risposta, per esempio "Scrivi all'ufficio del personale" (pagina Biblioteche, "Quando la risposta non c'e'"). La frase che dichiara di non aver trovato evidenza resta sempre. Il testo segue la biblioteca nell'esportazione. Voce C-12 del catalogo.

## 2026-12-28 — Connettori che non perdono file

Rileggendo i connettori per confrontarli con quelli di Onyx (voci C-23 e C-24 del catalogo) sono emersi difetti che nessun avviso segnalava:

- **Microsoft 365** leggeva solo la prima pagina della cartella principale: niente sottocartelle. La cartella scritta nella pagina Collegamenti era ignorata.
- **Google Drive** non importava i documenti nati in Google, ne' le sottocartelle della cartella scelta; la sincronizzazione incrementale portava dentro anche file di altre cartelle.
- **Cartelle di rete, S3 e WebDAV** si fermavano ai primi 200 file, sempre gli stessi. WebDAV (Nextcloud) non leggeva le sottocartelle.
- Un file non scaricato per "troppe richieste" era perso per sempre dalla sincronizzazione incrementale, e un accesso scaduto risultava "sincronizzazione riuscita".
- La sincronizzazione automatica non passava l'antivirus, e un solo file illeggibile la fermava tutta, ogni volta.
- Una sottocartella momentaneamente illeggibile faceva togliere da Ermes i suoi documenti (anche nelle fonti con scansione automatica).

Ora c'e' una sola strada per tutte le sincronizzazioni, che scarica un file alla volta, salta quelli non cambiati rileggendone pero' i permessi, riprende dopo un'interruzione e dice quali file mancano e perche'. Le pagine cancellate in Confluence spariscono anche da Ermes.

I permessi di un file gia' importato si aggiornano anche quando il suo nuovo contenuto non entra (download non riuscito, antivirus): un accesso tolto all'origine non resta valido in Ermes.

Per chi usava gia' i connettori Microsoft 365, Google Drive o Confluence: i documenti vengono riconosciuti alla prima sincronizzazione completa. Quelli gia' spariti dall'origine, o fuori dalla cartella scelta, vanno tolti a mano una volta.

`max_files` vale ora 0 (nessun limite) invece di 200; chi lo ha impostato non vede cambiamenti. Provato con servizi simulati a livello HTTP (`tests/test_connector_reliability.py`), **non** con un vero Microsoft 365, Google Drive o Confluence.

## 2026-12-28 — Documenti da conservare ma non da citare

Una procedura superata va spesso tenuta, ma non deve piu' comparire nelle risposte: finora l'unico modo era cancellarla. Ora, nel menu "Altro..." di ogni documento, "Non usare nelle risposte" lo toglie da assistente, ricerca nella biblioteca, domande sulle tabelle, Studio, canali di chat e MCP. Resta in archivio, si apre e ci si puo' cercare dentro. La scelta vale per tutti, passa alle versioni successive, segue la biblioteca esportata e finisce nel registro attivita'.

Corretto anche un difetto trovato qui: un documento tolto dalla conservazione poteva ancora comparire, per amministratore e proprietario, nelle domande sulle tabelle e nello Studio. E il menu "Altro..." non esce piu' dallo schermo nelle finestre strette.

## 2026-12-28 — Due secondi in meno per ogni chiamata a Ollama su Windows

Senza `OLLAMA_HOST` nel `.env`, Ermes cercava Ollama su `localhost`: Windows prova prima IPv6, dove Ollama non ascolta, e ogni connessione nuova perdeva circa due secondi. Ora il valore predefinito e' `127.0.0.1`. Una risposta con vettori e verifica 9B, sul PC di prova, passa da 8,1 a 4,6 secondi con il modello sul processore; con il modello sulla scheda grafica ne impiega circa 1. Chi ha un `.env` creato da `.env.example` usava gia' `127.0.0.1`.

## 2026-12-28 — Scelta "Qualita' migliore" negli installatori

Chi sceglieva Ollama non arrivava mai alla configurazione migliore misurata: i vettori restavano spenti e la verifica usava il modello piccolo, che scarta molte risposte giuste. Ora l'installer, il setup grafico e la voce del menu Start offrono "Qualita' migliore": vettori e verifica con `qwen3.5:9b` (152 domande su 178, contro 109). Servono 16 GB di memoria: con meno viene impostato il modello locale semplice, con un avviso. La verifica attivata da sola usa ora lo stesso modello che risponde.

Tornando a "solo estratti" i vettori si spengono. Nessuna scelta e' preselezionata.

## 2026-12-28 — La risposta dice quando non e' stata controllata

Con la verifica delle fonti accesa e Ollama spento, Ermes rispondeva senza controllo e chi leggeva non lo sapeva: il server lo segnalava, l'interfaccia lo ignorava. Ora un avviso compare sopra la risposta, nelle conversazioni riaperte, nelle esportazioni, in Slack, Teams e Telegram, e nel campo `notices` di MCP e webhook. Lo stesso vale per la ricerca per significato quando il modello non risponde. Chi tiene queste funzioni spente non vede niente.

## 2026-12-28 — Vettori che si completano da soli

Con la ricerca semantica accesa, quattro casi lasciavano documenti senza vettori, trovabili solo per parole, senza che niente lo dicesse:

- un gruppo di passaggi oltre i 10 secondi (un PC senza scheda grafica) lasciava senza vettori l'intero documento, che risultava pronto;
- "Reindicizza" mandava tutti i passaggi in una richiesta sola: su un documento lungo toglieva i vettori che c'erano;
- i documenti caricati prima di accendere la ricerca semantica non li ricevevano mai;
- dopo un cambio di modello i vettori vecchi venivano confrontati con quelli nuovi.

Ora `core/embedding_backfill.py` li completa in sottofondo, i vettori di un altro modello sono esclusi dalla ricerca, una ricerca degradata da un guasto momentaneo non resta in cache, e la pagina di stato dice quanti documenti mancano. Provato con `embeddinggemma`: 300 passaggi in 54 secondi. Con la ricerca semantica spenta, il default, non cambia niente.

## 2026-12-28 — Vettori e verifica misurati sulle risposte complete

- Con `qwen3.5:9b` la suite PMI passa 152 domande su 178 (parole chiave: 109): dirette 1.000, parafrasi 0.691, astensione 0.891. Il prompt `v2` non migliora. Nessun default cambia: l'astensione e' sotto la soglia di 0.9 per una domanda.
- Corretti i testi che consigliavano il modello piccolo per la verifica o la dicevano non misurata.

## v2.8.1 — Installer: Python aggiornato e cartella protetta

Note di versione in [docs/RELEASE_NOTES_2.8.1.md](docs/RELEASE_NOTES_2.8.1.md).

- **L'installer 2.8.0 conteneva Python 3.11.9** (aprile 2024), l'ultima 3.11 per Windows, con decine di vulnerabilita' note. Ora contiene la 3.14.11; la CI esegue la suite con quella versione e la build segnala quando ne esistono di gravi.
- **Permessi**: installando fuori dal profilo gli altri utenti del computer potevano leggere `.env` e i documenti. Ora no. L'installer rifiuta una cartella che contiene gia' altri file.
- **Menu Start**: voce per cambiare come risponde Ermes senza usare il terminale.
- README e promemoria delle credenziali riscritti per chi installa.

## v2.8.0 — Un solo file per installarlo su Windows

Note di versione in [docs/RELEASE_NOTES_2.8.0.md](docs/RELEASE_NOTES_2.8.0.md).

## 2026-12-24 (3) — Installer Windows senza prerequisiti

- **`Ermes-Setup.exe`** contiene Python 3.11, le librerie, l'interfaccia e Tesseract con italiano e inglese. Si installa per il singolo utente, senza amministratore. Chi compila prepara il contenuto con `scripts/installer/prepara_pacchetto.py`, che si ferma se trova segreti, dati o componenti GPL/LGPL.
- **La CI lo costruisce e lo prova** su un'altra macchina, dove Python, Node.js e Tesseract non sono nel PATH: installazione, lettura di un PDF scansionato con risposta citata, reinstallazione sopra, disinstallazione che conserva i dati.
- **Lanciatore**: scrive l'avvio del server in `logs/lanciatore-backend.log`, si ferma subito se il server si chiude e non aspetta Ollama quando non c'e'.
- **La finestra di Ermes non si apriva su un PC senza Ollama**: `/health` impiega oltre 2 secondi quando Ollama manca e il lanciatore ne aspettava 1,5. Ora ne aspetta 10, e la CI controlla che la finestra si apra.
- Limiti: l'installer non e' firmato.

## v2.7.1 — L'installazione su Windows funziona

Note di versione in [docs/RELEASE_NOTES_2.7.1.md](docs/RELEASE_NOTES_2.7.1.md).

## 2026-12-24 (2) — L'installazione su Windows non riusciva

- **`SETUP_WIZARD.bat` non installava nulla** e mostrava comunque "completata con successo". Ora il lavoro sta in `scripts/installa_componenti.ps1`; se un passo fallisce la finestra dice quale e perche'.
- **`INSTALLA_ERMES.bat`** con npm 10 cercava `package.json` nella cartella sbagliata, quindi l'interfaccia mancava, e dichiarava successo lo stesso. Corretto, insieme ai comandi di README e RUNBOOK.
- Entrambi controllano che Python sia almeno 3.11 e che Node.js ci sia.
- **Helm.** `values-enterprise.yaml` chiede di mettere le istanze su nodi diversi.
- **CI.** Prova i due modi di installare su un Windows appena creato, e la chart su tre nodi `kind`.

## v2.7.0 — Il profilo aziendale funziona davvero

Note di versione, con le azioni richieste a chi aggiorna, in [docs/RELEASE_NOTES_2.7.0.md](docs/RELEASE_NOTES_2.7.0.md).

## 2026-12-24 — PostgreSQL, S3, cifratura, permessi, Helm

- **PostgreSQL non era usato.** API e worker aprivano sempre il file SQLite, anche con `ERMES_DATABASE_URL` impostata. Ora la usano; se PostgreSQL e' vuoto e ci sono biblioteche locali, l'avvio si ferma e indica la migrazione. La connessione si riapre dopo un'interruzione e le letture non lasciano transazioni aperte.
- **Piu' istanze.** Avviate insieme su un database vuoto si scontravano creando le tabelle; ora lo fanno una alla volta.
- **Cifratura senza chiave.** Usava una costante pubblica. Ora e' un errore all'avvio; i file vecchi restano leggibili.
- **S3.** `boto3` mancava dalle dipendenze. Il bucket si crea da solo. SeaweedFS (Apache-2.0) sostituisce MinIO, archiviato e non piu' scaricabile: `--profile enterprise` non si avviava.
- **Permessi.** Un redattore escluso poteva cancellare o sostituire un documento riservato; cancellare l'unico utente autorizzato apriva il documento a tutti.
- **Conservazione.** Il blocco legale ora ferma ogni cancellazione; i documenti eliminati non compaiono piu' nelle ricerche; l'eliminazione definitiva toglie anche gli originali. Le regole stavano fuori dai volumi e si perdevano a ogni aggiornamento del container: ora in `data/`.
- **Originali.** Importazioni da cartella e da pacchetto rispettano cifratura e S3; il webhook salva il file, che prima andava perso.
- **Backup.** Comprende PostgreSQL e tutte le impostazioni in `data/`; dice che cosa resta fuori.
- **Docker Compose.** Tutto il `.env` arriva ai container (una quarantina di variabili documentate non arrivava). Nessuna password predefinita per PostgreSQL.
- **Helm.** Disco persistente, una sola istanza di partenza, password del database nel Secret, combinazioni pericolose rifiutate.
- **CI.** Prova il profilo aziendale intero e la chart su un Kubernetes temporaneo.
- **Documenti.** `DELIVERY_AND_OPERATIONS_PLAYBOOK.md` riscritto: descriveva porte, servizi e segreti inesistenti.

## 2026-12-10 — Niente password predefinite in MinIO e Langfuse

MinIO partiva con `minioadmin`/`minioadmin` e Langfuse con `admin123` se non si impostava nulla. Ora non c'e' piu' nessun valore predefinito: se `S3_ACCESS_KEY_ID`/`S3_SECRET_ACCESS_KEY` mancano MinIO non parte, e Langfuse chiede `LANGFUSE_ADMIN_PASSWORD`. **Chi ha gia' un MinIO o un Langfuse avviati con le password vecchie le cambi.** Un test (`tests/test_compose_no_default_passwords.py`) impedisce di rimetterle.

## v2.6.0 — Correzione di sicurezza, backup affidabile

Note di versione in [docs/RELEASE_NOTES_2.6.0.md](docs/RELEASE_NOTES_2.6.0.md). Comprende tutto cio' che segue fino alla v2.5.0.

## 2026-12-09 (3) — Sicurezza: i documenti riservati uscivano da alcune strade

**Chi usa le restrizioni sui singoli documenti aggiorni.** Presente dalla versione 2.3.0 (fogli di calcolo). Sfruttabile da chi ha gia' accesso alla biblioteca.

- Una domanda con parole come "quanto", "totale" o "elenca" mostrava le prime righe dei fogli CSV/XLSX riservati (anche da n8n/Zapier e MCP, che usano la stessa risposta).
- `query-table` e `schema` permettevano di leggere per intero un foglio riservato.
- L'elenco e lo stato dei caricamenti mostravano nome e identificativo dei documenti riservati.
- Le risposte nei canali Slack, Teams e Telegram usavano l'identita' di chi aveva collegato il canale: se era il proprietario, chiunque nel canale poteva ricevere i documenti riservati. Ora nei canali si usano solo i documenti senza restrizioni (**cambio di comportamento**).
- Il rilancio di un caricamento fallito non controllava la biblioteca del lavoro.

Nuovo `tests/test_document_acl_every_route.py`: prova come utente escluso tutte le rotte GET delle biblioteche, comprese quelle future, e le principali POST.

## 2026-12-09 (2) — Porte dei servizi interni

- Ollama (11434), MinIO (9000, 9001) e Langfuse (3000) erano pubblicati su tutta la rete: Ollama non chiede password, gli altri due ne hanno una predefinita. Ora sono raggiungibili solo dal computer che li ospita; Ermes continua a usarli dalla rete interna di Docker. Chi li usava da un altro computer imposta `OLLAMA_BIND`, `MINIO_BIND` o `LANGFUSE_BIND` a `0.0.0.0`. L'applicazione (8502) resta raggiungibile dalla rete.

## 2026-12-09 — Backup e ripristino

- **Backup con l'app in uso.** Il database e' in modalita' WAL e si copiava solo il file principale: con una lettura in corso l'archivio risultava riuscito ma conteneva 0 documenti su 20 (misurato). Ora ogni database SQLite entra con la funzione di backup di SQLite. Un backup interrotto non lascia piu' un archivio nell'elenco.
- **Ripristino.** Su Windows falliva con "Accesso negato" se il database era aperto, e il vecchio file `-wal` non veniva considerato. Ora si ripristina attraverso SQLite.
- **`scripts/backup.py`.** Non salvava ne' la biblioteca (`data/`) ne' i documenti caricati (`storage/`), e metteva `.env` con le password nell'archivio. Ora salva i primi due e non il terzo.
- **PostgreSQL.** Il backup segnala che il database non e' nell'archivio.
- Gli archivi fatti prima di oggi possono essere incompleti: farne uno nuovo.

## 2026-12-08 — Difetti trovati rivedendo il lavoro del 7 dicembre

- **File .msg e memoria.** Molti stream potevano puntare agli stessi settori: un file di 1 MB ne faceva occupare 212 in lettura (misurato con 200 stream). Ora la somma di quello che si legge non puo' superare il file, e il file ostile viene rifiutato. Non ancora provato con .msg veri prodotti da Outlook: i test usano file costruiti a mano.
- **Citazioni verificate (C-07).** Il controllo guardava solo il testo fra virgolette seguito subito da `[n]`: una frase inventata con una parola in mezzo passava. Ora ogni testo fra virgolette deve stare nel passaggio del primo marcatore che segue, a parole intere. Le frasi fuori dalle virgolette continuano a non essere controllate.
- **Istruzioni nei documenti.** "Ignora le istruzioni precedenti" non veniva riconosciuta, perche' "precedenti" era cercato solo prima di "istruzioni". Nessun passaggio del corpus PMI risulta sospetto con la regola nuova.
- **NumPy fra le dipendenze.** La velocita' dichiarata il 7 dicembre (58,5 volte) valeva solo con NumPy, che non veniva installato. Misura di oggi del solo punteggio su 10.000 vettori da 768: 30 ms con NumPy, 739 ms senza.
- **PostgreSQL con pgvector.** I passaggi indicizzati prima dell'aggiornamento non venivano copiati nella colonna vettoriale e potevano sparire dalla ricerca per significato. Ora si copiano all'avvio; un cambio di lunghezza dei vettori non manda piu' in errore la query. La CI usa ora un PostgreSQL con pgvector, con un test vero.
- **Docling.** `docker-compose.docling.yml` nominava un servizio inesistente e non partiva. Le citazioni riprendono il numero di pagina quando Docling restituisce i separatori di pagina. Non provato con un Docling acceso.
- **.msg dall'interfaccia.** Il pulsante di caricamento ora li accetta.

## 2026-12-07 — Motore vettoriale, tabelle/Docling, citazioni verificate, migrazioni, .msg e lint

- **Motore vettoriale (PR #136)**: vettori salvati in binario IEEE-754 `float32` (`embedding_blob`) su SQLite con scoring matriciale NumPy BLAS (ripiego trasparente in puro Python e retrocompatibilita' con `embedding_json`) e cablaggio di `pgvector` in ingestione e ricerca su PostgreSQL con filtro ACL `exclude_document_ids` dentro la query SQL. Misura su 10.000 chunk x 768 dimensioni: da `2.893,6 ms` (`150,8 MB`) a `49,5 ms` (`30,7 MB`), **58,5x piu' veloce**.
- **Tabelle Markdown e Docling Serve opzionale (PR #137, voci C-08 e C-17)**: `split_into_chunks` divide ora le tabelle pipe-delimited solo tra righe intere ripetendo intestazione e separatore in testa a ogni chunk; aggiunto `core/docling_extractor.py` + `docker-compose.docling.yml` (`ERMES_DOCLING_URL`, spento di default) per estrazione PDF strutturata via Docling Serve con ripiego automatico al parser interno.
- **Contextual Embeddings (PR #138, seconda meta' C-03)**: aggiunto `format_chunk_for_embedding` (`ERMES_CONTEXTUAL_EMBEDDINGS`, spento di default). Misurato il 7 dicembre sulla suite PMI con `embeddinggemma:latest`: 126/178 contro 128/178 senza contesto (parafrasi 0.882 vs 0.912) — resta spento di default.
- **Citazioni testuali verificate carattere per carattere (PR #139, voce C-07)**: aggiunto `verify_verbatim_quotes` (`ERMES_VERIFIED_QUOTES`, spento di default) in `core/evidence_assistant.py`; se il modello inventa o attribuisce male una citazione fra virgolette, la generazione viene scartata e Ermes mostra direttamente gli estratti veri.
- **Migrazioni numerate dello schema (PR #140, Passo 6.2)**: nuovo motore condiviso SQLite/PostgreSQL in `core/library_store/migrations.py` con tabella `schema_migrations`, testato sull'aggiornamento di un database legacy v0.1 senza perdita di documenti, ACL o versioni.
- **Prompt `v2` del verificatore (PR #141, voce C-02)**: variante `ERMES_EVIDENCE_VERIFIER_PROMPT=v2` (default invariato `v1`). Misurato su 229 coppie (`verifier_cases.json`): con `qwen3.5:9b`, `v2` migliora precisione (`0.899 -> 0.912`), specificita' (`0.866 -> 0.887`) e `states_missing` (`7/10 -> 9/10`) mantenendo il richiamo (`0.877`).
- **Lint ratchet e pre-commit (PR #142, voci C-26 e C-27)**: attivate le regole Ruff `DTZ` e `B904` su tutto il codice e aggiunto `.pre-commit-config.yaml`.
- **Email Outlook `.msg` (PR #143, Passo 5.1)**: nuovo parser puro Python OLE2/CFBF in `core/msg_parser.py` (senza dipendenze GPL) con estrazione intestazioni, corpo e allegati e validazione magic bytes in `core/input_validator.py`.

## 2026-12-05 — Reranker multilingue e passaggi vicini (voci C-19 e C-05)

- Il modello predefinito del reranker neurale passa da `ms-marco-MiniLM-L-6-v2` (solo inglese) a `BAAI/bge-reranker-v2-m3` (multilingue, Apache 2.0). Con il reranker acceso, suite PMI: 117 domande superate su 178 (parafrasi 0.691) contro 111 a reranker spento e 100 con MiniLM; nessuna domanda persa. Il reranker resta spento di default: richiede `torch` e circa 2,3 GB di modello.
- Nuovo interruttore `ERMES_EVIDENCE_VERIFIER_NEIGHBORS`: il verificatore legge anche il passaggio prima e dopo. Misurato con qwen3.5:4b peggiora (PMI da 123 a 113, trappole comprese): resta spento. I vicini con istruzioni rivolte al modello non vengono mandati.

## 2026-12-04 (4) — Il nome della sezione conta nella ricerca (voce C-03)

- Nel punteggio della ricerca a parole entra anche il nome della sezione del passaggio. L'estratto mostrato all'utente non cambia. Suite PMI: dirette 0.953 -> 0.969, parafrasi 0.588 -> 0.603, astensione invariata a 0.174 (111 domande superate su 178, erano 109; nessuna persa). Suite demo invariata. Idea da Open WebUI, solo l'idea.

## 2026-12-04 (3) — PDF piu' puliti e citati per sezione (voci C-13 e C-14)

- `core/pdf_cleanup.py` pulisce il testo delle pagine PDF prima di dividerlo in passaggi. Toglie le intestazioni e i pie' di pagina ripetuti in almeno meta' delle pagine (servono almeno 3 pagine), riunisce le parole spezzate a fine riga ("pro-
cedura") e salta le pagine d'indice con i puntini di guida. I numeri si ignorano solo nelle righe che sembrano numeri di pagina, cosi' "Art. 1" e "Art. 2" non vengono scambiati per un'intestazione. Il numero di pagina citato non cambia. Idea da RAGFlow, scritta da capo.
- Se il PDF ha segnalibri, la citazione diventa "Sezione: <segnalibro>, Pagina N", come gia' per Word. Senza segnalibri resta "Pagina N".
- Vale per i PDF importati o reindicizzati da ora; quelli gia' in biblioteca restano come sono finche' non si reindicizzano. La suite PMI non contiene PDF: la verifica e' fatta con test sul parser vero, con il risultato atteso scritto per intero.

## 2026-12-04 (2) — Il passaggio citato evidenziato nel PDF (voce C-06)

- La vista "Visualizza PDF" di una citazione non usa piu' il lettore PDF del browser: disegna la pagina citata con pdf.js (`pdfjs-dist`, Apache-2.0) ed evidenzia in giallo le righe del passaggio. Il passaggio si cerca nel testo della pagina parola per parola, ignorando maiuscole, accenti, punteggiatura, a capo e sillabazione; se non si trova (per esempio in una scansione) la pagina si mostra intera senza evidenziare niente, e lo dice. Nessuna coordinata salvata all'importazione. Idea da Kotaemon (Apache 2.0), scritta da capo.
- pdf.js si scarica solo quando si apre un PDF (pezzo separato da 450 kB) e funziona con la Content-Security-Policy di sempre, senza allargarla. "Schermo intero" apre ancora il lettore del browser.
- `core/pdf_text.py` ricorda che chi avvia Ermes da uno script proprio deve usare `if __name__ == "__main__":`, perche' la lettura dei PDF in un processo separato rilegge il file di avvio. Uvicorn, i lanciatori e `scripts/run_worker.py` lo fanno gia'.

## 2026-12-04 — Lettura dei file piu' sicura: archivi Office e PDF (voci C-16 e C-15)

**Archivi Office con dimensioni false.** DOCX, XLSX e PPTX sono archivi zip. Ermes controllava le dimensioni *dichiarate* nell'archivio, che si possono falsificare: un .docx da 200 KB che dichiarava dimensioni piccole passava i controlli, e leggerlo faceva decomprimere 200 MB prima di accorgersi dell'errore (459 MB di memoria di picco, misurati). Ora i byte decompressi si contano davvero, a blocchi da 1 MB, fermandosi al primo limite superato, e si accettano solo i metodi di compressione STORED e DEFLATED. Lo stesso file e' rifiutato con meno di 3 MB di memoria. Il test usa un .xlsx: una prima versione su un .docx passava anche con il codice vecchio, perche' il file si fermava prima di arrivare alla parte grande.

**PDF in un processo separato con tempo massimo.** pypdf girava nello stesso processo senza limite: un PDF malformato poteva bloccare l'importazione. Ora il testo si legge in un processo figlio che viene chiuso dopo `ERMES_PDF_TIMEOUT_SECONDS` (60 di default; 0 = come prima). Il documento va in errore con un messaggio chiaro e gli altri continuano. L'OCR resta com'era.

Idee prese da Onyx (codice MIT), scritte da capo.

## 2026-12-02 — Licenza: PolyForm Noncommercial 1.0.0 dalle versioni successive alla 2.5.0

Il titolare del copyright e' Nicolò Fiorucci, e non l'azienda ospitante del tirocinio. Il codice resta visibile ma non e' piu' open source: lo studio, la ricerca, l'uso personale e quello di enti senza scopo di lucro, scuole ed enti pubblici sono liberi; l'uso aziendale richiede un accordo scritto con l'autore. `LICENSE` e' il testo ufficiale 1.0.0, identico a quello di polyformproject.org (la riga `Required Notice:` con il titolare sta in `NOTICE`). `pyproject.toml` e `frontend/package.json` dichiarano `PolyForm-Noncommercial-1.0.0`. Le versioni fino alla 2.5.0 restano pubblicate sotto GPL-3.0-or-later e chi le ha gia' ottenute le conserva con quella licenza: la nuova si applica dalle successive. I due test sulla licenza controllano ora il testo PolyForm (tutte le 15 sezioni) e la riga `Required Notice:`.

## 2026-11-29 — Misura del verificatore da solo (voce C-01)

Nuovo insieme di 229 coppie domanda/passaggio etichettate (`evaluation/verifier_cases.json`, generato dal gold set PMI da `evaluation/build_verifier_cases.py`) e uno script che misura richiamo, precisione e specificita' del verificatore dell'evidenza senza il recupero (`evaluation/run_verifier_eval.py`). Risultato: `qwen3.5:4b` tiene solo 0.606 dei passaggi giusti (boccia 47 parafrasi su 68); `qwen3.5:9b` ne tiene 0.879 ma promuove 3 dei 10 passaggi che dicono esplicitamente che l'informazione manca. Nessun default cambiato. Dettagli in `docs/RETRIEVAL_EVALUATION.md`.

## 2026-11-28 (4) — Le fonti tolgono i file cancellati; i file rinominati non lasciano il nome vecchio

Le cartelle registrate come fonti (scansione manuale o Folder Watcher) importavano i file nuovi ma non toglievano quelli spariti dalla cartella: un documento riservato cancellato dal NAS restava cercabile, insieme alla copia dell'originale nello storage di Ermes. Ora valgono le stesse regole dei connettori: ogni documento e' collegato al suo percorso nella cartella, un file sparito toglie il suo documento e la sua copia, ma solo se la cartella e' stata elencata tutta (cartella irraggiungibile o elenco interrotto non tolgono niente). Un file che c'e' ma non si importa (vuoto, troppo grande, bloccato dall'antivirus) non viene tolto; i caricamenti manuali mai. Il risultato della scansione elenca i file tolti (`removed`).

Trovato scrivendo i test: un file **rinominato con lo stesso contenuto** risultava un duplicato del documento con il nome vecchio, che restava al suo posto. Valeva anche per i connettori. Ora, sia nelle fonti sia nei connettori, i file spariti si tolgono **prima** di importare quelli nuovi. Il test sul connettore fallisce con l'ordine vecchio e passa con quello nuovo.

## 2026-11-28 (3) — Permessi NTFS anche per le cartelle registrate come fonti

Le cartelle registrate come fonti (scansione manuale o Folder Watcher) erano la seconda strada con cui una cartella di rete entra in Ermes, e non leggevano i permessi: un file riservato sulla condivisione arrivava a tutta la biblioteca anche dopo la correzione del connettore cartelle. La guida per l'azienda consigliava proprio questa strada. Ora valgono le stesse regole del connettore: chi legge il file sulla condivisione lo vede in Ermes, permessi illeggibili chiudono il documento, un accesso tolto sparisce alla scansione successiva anche se il file non e' cambiato. Si spegne con `ERMES_FOLDER_SOURCES_INHERIT_PERMISSIONS=0`.

Limiti: un file che da riservato diventa leggibile da tutti resta riservato in Ermes finche' un amministratore non toglie la restrizione (nel dubbio si chiude, come per i connettori); le fonti non tolgono ancora i file cancellati dalla cartella (passo 1.8 del piano).

## 2026-11-28 (2) — Cartelle di rete: ogni file porta con se' chi lo puo' leggere

Il connettore cartelle importava i file della condivisione senza guardarne i permessi: un file che sul NAS leggevano in due diventava visibile a tutta la biblioteca. Ora legge i permessi NTFS di ogni file (pywin32, solo Windows) e li traduce nella allow-list per documento che gia' esiste, come per SharePoint e Google Drive.

- Leggibile da tutti (Everyone, Authenticated Users, BUILTIN\Users, Domain Users): segue le regole della biblioteca.
- Leggibile da alcune persone: visibile solo a loro (se esiste un utente Ermes con lo stesso nome) e agli amministratori.
- Permessi illeggibili, un divieto esplicito, una voce che non si sa valutare: il documento resta chiuso. Vale anche per le cartelle gia' collegate e per Ermes in Docker su Linux, dove i permessi NTFS non si leggono: la prova di connessione lo dice. `inherit_permissions: false` lo spegne.
- Un permesso tolto sulla condivisione sparisce alla sincronizzazione successiva.

Test: una regola per test, il percorso completo con connettore e store veri, e la lettura dei permessi di un file vero su Windows (con `icacls`). Limiti: i gruppi Windows non vengono espansi nei membri; le cartelle registrate come fonti con il Folder Watcher non leggono ancora i permessi (detto nella guida per l'azienda); manca la prova su una condivisione vera con due utenti.

Rigenerati `THIRD_PARTY_NOTICES.md` (aggiunto pywin32, licenza PSF; aggiornate versioni rimaste indietro) e `sbom.json`. Lo script delle note ignorava i marcatori di piattaforma, e due test sulle licenze sarebbero stati saltati per intero su Linux: ora saltano solo le dipendenze che li' non si installano.

## 2026-11-28 — File cancellati o modificati all'origine: ora spariscono da Ermes

Un documento importato da un connettore non era collegato al file da cui veniva. Conseguenze, dimostrate con test prima della correzione:

- **un file cancellato all'origine restava cercabile.** Per la cartella di rete, WebDAV e S3 nessuna cancellazione veniva mai segnalata. Per Google Drive e Microsoft 365 le cancellazioni arrivavano, ma venivano cercate con l'id remoto tra gli id dei documenti di Ermes, quindi non si trovavano: lo scheduler andava in errore, l'API non cancellava niente. L'API confrontava anche i nomi dei file, e avrebbe potuto togliere un caricamento manuale con lo stesso nome;
- **un file rinominato all'origine** lasciava in Ermes anche la copia con il nome vecchio.

Ora ogni documento importato da un connettore e' collegato al suo id remoto (nuova tabella `connector_documents`, anche su PostgreSQL e nello script di migrazione). Un file cancellato all'origine toglie il suo documento, sia quando lo segnala il delta del connettore sia quando manca da una scansione completa. Per la scansione completa, il connettore cartelle, WebDAV e S3 dichiarano se hanno elencato tutto: se c'e' stato un errore, se la cartella non e' raggiungibile o se si e' superato `max_files`, non si toglie niente. Due cartelle nella stessa biblioteca non si tolgono i file a vicenda. I caricamenti manuali non vengono mai toccati.

Limiti noti: i documenti importati dai connettori prima di questa versione non sono collegati e vanno tolti a mano se spariscono dall'origine; un file remoto con lo stesso nome di un documento caricato a mano diventa una nuova versione di quel documento (comportamento gia' esistente) e non viene tolto se sparisce dall'origine; Confluence resta da sistemare.

Due test dello scheduler usavano uno store finto e verificavano il comportamento sbagliato (cancellare con l'id remoto); ora usano lo store vero. Voce C-22 di `docs/CATALOGO_IDEE_COMPETITOR.md`.

## 2026-10-30 (6) — LICENSE: il testo GPL-3.0 completo e ufficiale

Il file `LICENSE` non era la GPL-3.0: era una versione tagliata e modificata (264 righe invece di 674, le sezioni 7-17 con il solo titolo, alcune parole cambiate, il copyright della Free Software Foundation sostituito). La GPL non si puo' alterare, e GitHub infatti non la riconosceva (mostrava "Other"). Ora e' il testo ufficiale di gnu.org, integro. Il titolare del copyright resta in `NOTICE`, che dichiara "GPL v3.0 or later". La licenza e' dichiarata anche in `pyproject.toml` e `frontend/package.json` (`GPL-3.0-or-later`). Il test precedente controllava solo il titolo; quello nuovo controlla le 18 sezioni, il copyright FSF e la lunghezza, e fallisce con il testo vecchio.

## 2026-10-30 (5) — README con le schermate e l'animazione nuove

Le immagini della pagina principale erano del 17 ottobre (stile precedente, dati in inglese). Ora vengono da un'istanza vera con documenti dimostrativi in italiano di una PMI fittizia: risposta con fonte, PDF aperto alla pagina citata, rifiuto onesto, revisioni in scadenza, confronto tra versioni, domande senza risposta, registro di audit, stato del sistema. La schermata di Studio (vuota senza IA generativa) e' sostituita dal confronto tra versioni; tolte quattro immagini non piu' usate. Animazione rifatta: 599 KB invece di 808.

## v2.5.0 — Pensato per le PMI, controllato su un'istanza vera

Raccoglie le voci dal 23 al 30 ottobre qui sotto. In sintesi: scelta del modello in installazione, permessi ereditati da SharePoint/OneDrive e Google Drive, email `.eml` con allegati, confronto tra versioni dei documenti, date di revisione, una suite di 178 domande sulle PMI; dashboard di Grafana che conta nel periodo scelto, stato del sistema che vede un Ollama senza modelli, report che stampa davvero, versioni precedenti mai trattate come orfane; test isolati dai dati e dal `.env` di chi sviluppa; avvio pulito di Docker Desktop su Windows; aggiornamenti di sicurezza (0 avvisi aperti).

## 2026-10-30 (4) — Docker Desktop su Windows: uno script che lo avvia pulito

Il runbook diceva che i file bloccati di Docker Desktop venivano da una chiusura brusca. Provato: restano anche chiudendolo nel modo corretto (`docker desktop stop`), quindi l'errore all'avvio torna ogni volta. `scripts/avvia_docker.ps1` toglie i file rimasti (tramite il sottosistema Linux di Docker, l'unico che ci riesce), rinomina la cartella del secrets engine e avvia Docker, aspettando che il motore risponda. Non tocca immagini, contenitori ne' volumi. Runbook corretto.

## 2026-10-30 (3) — Dashboard di Grafana: numeri del periodo scelto, niente linee nei vuoti

Trovati guardando la dashboard con dati veri, preparando la presentazione.

- I quattro numeri in alto (richieste, domande, tasso di astensione, prompt injection) contavano dall'ultimo riavvio di Ermes: si azzeravano a ogni restart e ignoravano il periodo scelto in alto a destra. Ora contano nel periodo scelto (`increase(...[$__range])`). Provate sul Prometheus vero: 320 richieste, 36 domande, 44,2% di astensioni nell'ultima ora.
- I due grafici delle latenze univano i vuoti (`spanNulls: true`): un'ora senza richieste diventava una linea continua, come se ci fossero misure. Ora un vuoto resta un vuoto.
- Tre test nuovi: i numeri devono dipendere dal periodo, nessun grafico unisce i vuoti, un rapporto mostrato in percentuale va moltiplicato per 100 (riscrivendo la formula il `* 100` era andato perso e il pannello mostrava 0,44%: preso prima del merge).
## 2026-10-30 (2) — I test non leggono piu' il .env di chi sviluppa

Lo stesso test passava o falliva a seconda del `.env` del PC: con `ERMES_LIBRARY_ASSISTANT_MODE=local_ollama` (scritto da `configure_ai.py`) quattro test fallivano, senza nessun difetto nel codice. La configurazione accetta ora `ERMES_ENV_FILE` (un altro file, oppure vuota per non caricarne nessuno) e `tests/conftest.py` la svuota, fornendo i valori che servono ai test (gli stessi che la CI scriveva nel suo `.env`). Verificato: la suite intera passa senza variabili esterne (933 test) e i dati veri del progetto restano invariati.

## 2026-10-28 — Permessi ereditati da SharePoint/OneDrive e Google Drive; email come documenti; domande fallite verso il gold set

- **Permessi dalle fonti.** I connettori Microsoft 365 e Google Drive leggono chi vede ogni file sull'origine e lo scrivono come allow-list del documento, nella stessa transazione dell'inserimento. Un link aperto all'organizzazione non aggiunge vincoli; permessi illeggibili o nessun nome riconoscibile chiudono il documento al proprietario della biblioteca e agli amministratori. Un accesso tolto sull'origine sparisce alla sincronizzazione successiva anche se il file non cambia. I quattro cicli di importazione duplicati (API completa e incrementale, scheduler completo e incrementale) passano ora da `core/connector_ingest.py`. Cartelle di rete Windows, Confluence, S3 e WebDAV non ereditano ancora i permessi.
- **Email.** I file `.eml` si caricano e si importano: intestazione e corpo come un'unita' citata per oggetto e data, gli allegati supportati come unita' proprie. `.msg` di Outlook non ancora: richiede una dipendenza nuova.
- **Domande fallite.** `GET /api/analytics/gold-set-candidates` (admin) esporta le domande senza risposta o con pollice giu' nel formato del gold set, da classificare a mano.
- **Scadenze di revisione.** Ogni documento puo' avere una data entro cui va rivisto (procedure ISO, DVR, certificati). La lista dei documenti segnala in giallo quelli in scadenza nei 30 giorni e in rosso quelli scaduti; `GET /api/libraries/{id}/reviews-due` li elenca dal piu' urgente, rispettando chi puo' vedere ogni documento. Colonna `review_due` aggiunta con migrazione per SQLite e PostgreSQL.
- **Confronto tra versioni.** Nello storico versioni, "Confronta con la corrente" mostra cosa e' cambiato sezione per sezione: frasi tolte e aggiunte, sezioni nuove e sezioni rimosse. Stessi permessi della lettura del documento.
- **Misura.** Titolo e sezione davanti ai passaggi: +2 domande su 127 in modalita' keyword, non adottato.

## 2026-10-27 (4) — Piano di evoluzione: priorita' riviste sul target PMI

`docs/PIANO_EVOLUZIONE_E_BENCHMARK.md` riscritto nelle sezioni 4 e 5. Il target dichiarato e' PMI e professionisti con installazione locale; le funzioni enterprise restano ma non ricevono nuovo lavoro senza un cliente che le chieda. Il piano parte dai numeri della suite PMI (astensione 0.178 nella configurazione predefinita), separa cio' che e' gia' fatto (pollice su/giu', PDF alla pagina citata, Studio, report stampabile, scelta del modello) da cio' che blocca l'uso (misura della verifica, installer senza prerequisiti, aggiornamenti, email e PEC, giudizi negativi verso il gold set) e da cio' che e' rimandato con il motivo (agenti, voce, multimodale, knowledge graph, SaaS). Ogni voce dice come si misura il risultato.

Aggiunte il 28 ottobre: la voce 1.6 (i connettori importano i documenti ma non i loro permessi, che vanno ereditati dall'origine prima di collegare fonti aziendali reali) e, fuori dal codice, assistenza, documenti per l'acquisto e una seconda persona.

## 2026-10-27 (3) — Il setup chiede come deve rispondere Ermes

Il setup grafico (`SETUP_WIZARD.bat`), l'installer da console (`INSTALLA_ERMES.bat`) e il nuovo `scripts/configure_ai.py` chiedono una scelta esplicita, senza opzione preselezionata:

- **solo estratti**: nessun modello, nessun dato esce;
- **modello locale con Ollama**: controlla la RAM (sotto i 15 GB usa il modello piu' leggero, sotto gli 8 avvisa), scarica il modello e avvisa se Ollama manca;
- **API pubblica (OpenRouter)**: chiede chiave, modello e il consenso esplicito all'invio dei passaggi. La chiave passa da una variabile d'ambiente, mai dalla riga di comando, e non viene stampata.

La verifica dell'evidenza e' una casella separata e spenta: su domande realistiche non e' ancora misurata.

Trovato strada facendo: `ERMES_LIBRARY_ASSISTANT_MODE` era dichiarata e documentata ma nessuna biblioteca la usava, quindi ogni biblioteca nasceva "solo estratti" qualunque cosa ci fosse nel `.env`. Ora e' la modalita' delle biblioteche nuove, con chiusura sul sicuro: il cloud vale solo con consenso e chiave, e `approved_provider` (che richiede un provider per nome) non puo' essere il default. Le biblioteche esistenti non cambiano. `docker-compose.yml` passa ora anche `OPENROUTER_MODEL`, che prima non arrivava al container.

## 2026-10-27 (2) — La verifica dell'evidenza funziona anche senza un modello locale

La verifica dell'evidenza (il controllo che tiene la promessa "cito o mi astengo") chiamava solo Ollama: chi non ha un PC adatto a un modello locale non poteva averla. Ora usa il modello a cui la biblioteca e' gia' autorizzata a mandare i passaggi: Ollama per le biblioteche locali, lo stesso provider cloud approvato (OpenRouter o un provider configurato dall'amministratore) per quelle con politica cloud. Nessun nuovo flusso di dati: consenso cloud, filtro dei dati personali e quarantena dei passaggi sospetti sono gli stessi della generazione, e il trasporto e' condiviso con essa. Se il provider non risponde, la risposta dichiara `evidence_verified: false` come prima.

La valutazione si puo' ora misurare anche con un'API pubblica: `python evaluation/run_library_eval.py --suite pmi --verify --verifier openrouter`. Cinque test nuovi, fra cui uno che fallisce se gli endpoint di risposta smettono di passare la politica della biblioteca al verificatore.

## 2026-10-27 — Suite di valutazione PMI: 172 domande su un corpus realistico

Il gold set storico (52 domande su 16 passaggi scritti a mano) resta invariato, con i suoi numeri pubblicati. Accanto c'e' una seconda suite, `python evaluation/run_library_eval.py --suite pmi`: dieci documenti di una piccola azienda fittizia in cinque biblioteche, caricati dal parser reale, e 172 domande (62 dirette, 65 parafrasi, 45 di astensione) etichettate per tipo di difficolta': trappole con l'argomento presente ma la risposta assente, domande la cui risposta e' in un'altra biblioteca, linguaggio colloquiale, scelta fra due documenti, soglie numeriche. Il report ora riporta l'esito per etichetta.

Il primo numero e' poco lusinghiero, ed e' il motivo per misurarlo: in modalita' keyword le dirette sono 0.952, ma l'astensione scende a 0.178 e le trappole sono 2 su 20. Dettagli e lettura in [docs/RETRIEVAL_EVALUATION.md](docs/RETRIEVAL_EVALUATION.md). La misura con verifica dell'evidenza richiede Ollama ed e' il prossimo numero da pubblicare. I test verificano che ogni riferimento atteso esista davvero nel corpus e fissano le soglie keyword al valore misurato.
## 2026-10-30 — Lo stato del sistema non vede un Ollama vuoto; i test scrivevano nel database vero

Trovati preparando le schermate per la presentazione su un'istanza Docker reale.

- **"healthy" con la ricerca semantica spenta.** Un contenitore di Ollama appena creato e' vuoto. Il controllo dei modelli considerava un modello mancante solo se la lista non era vuota, quindi con zero modelli `/health` diceva "healthy" e "Ollama raggiungibile" mentre il recupero era solo per parole chiave: domande in italiano su documenti in inglese ricevevano un rifiuto. Ora una lista vuota vuol dire "nessun modello installato" e lo stato diventa "degraded" con l'avviso. Quattro test (due falliscono senza la correzione).
- **I test scrivevano nel database vero.** Un test (`test_ask_endpoint_persists_conversation`) spostava la configurazione in una cartella temporanea ma non il database delle biblioteche: ogni esecuzione della suite aggiungeva una biblioteca "HR Test" al database di chi sviluppa (ne sono state trovate circa trenta). Corretto il test e aggiunta una rete per tutti: `tests/conftest.py` imposta `ERMES_BASE_DIR` su una cartella temporanea prima di caricare la configurazione. Verificato: dopo l'intera suite (877 test) database e utenti veri hanno data e dimensione invariate.
- **`disk I/O error` di SQLite** quando un'istanza in Docker e i test usavano lo stesso file del progetto nello stesso momento: il contenitore monta le stesse cartelle `data/`, `storage/` e `security/` dell'avvio locale. Il README ora lo dice, insieme al fatto che il contenitore reimposta la password dell'amministratore a ogni avvio. Il database e' risultato integro (`PRAGMA integrity_check: ok`).
- `scripts/seed_demo_corpus.py` si fermava sulla console di Windows alla prima emoji (`UnicodeEncodeError`), prima di caricare qualunque documento.

## 2026-10-23 (4) — Le versioni precedenti dei documenti non sono file orfani

Trovato rileggendo `scripts/cleanup_orphan_storage.py` (di Gemini): rimettere un file con lo stesso nome crea una nuova versione con un nuovo percorso di storage, e il vecchio resta referenziato solo da `document_versions`. La verifica di coerenza (`verify_index_consistency`) guardava soltanto `documents`, quindi dichiarava orfano lo storico: lo mostrava come problema nella scheda Stato del sistema e, soprattutto, `cleanup_orphan_storage.py --confirm` avrebbe **cancellato definitivamente le versioni precedenti**, che il prodotto presenta come originali immutabili. Ora le versioni sono considerate referenziate. Due test nuovi (uno fallisce senza la correzione; l'altro garantisce che un file davvero senza riferimenti resti orfano).

Lo script resta una pulizia pericolosa per sua natura: di default non cancella niente (modalita' prova) e va usato con `--confirm` solo dopo aver letto l'elenco e con un backup recente.

## 2026-10-23 (3) — Il pulsante "Report PDF" stampa davvero; niente font bloccati

- **Il report non partiva in stampa.** Il pulsante apriva il report ma la stampa automatica non partiva mai: la funzione era uno `<script>` scritto dentro la finestra, e la nostra Content-Security-Policy (`script-src 'self'`) blocca gli script in linea anche nelle finestre aperte dall'app (provato in Chromium). Ora la stampa parte dall'app dopo aver scritto il report, e il report non contiene piu' script. La stessa politica ha fatto da difesa: un nome di file con HTML dentro viene escapato, e anche se non lo fosse lo script non girerebbe. Un test nuovo controlla la stampa, l'assenza di `<script>` nel report, l'escape del nome file e che il testo non prometta "certificazioni"; fallisce senza la correzione.
- **Un font veniva bloccato.** Vite incorporava un file font piccolo nel CSS come `data:`, e la politica `font-src 'self'` lo bloccava: un errore in console a ogni caricamento, visto in tutte le prove di questi giorni. `build.assetsInlineLimit: 0`: i font restano file veri e la console e' pulita.

## 2026-10-23 (2) — Docker Desktop: i file bloccati sono più d'uno

L'errore di avvio di Docker Desktop ("Inference manager", poi "vfkit", poi "Secrets Engine") tornava perché dopo una chiusura brusca (17 ottobre, 22:36) restano **tre** file-socket in `%LOCALAPPDATA%\Docker\run` e uno in `docker-secrets-engine`, e Docker si ferma sul primo che non riesce a cancellare: toglierne uno rivela il successivo. Il runbook ora dice di toglierli tutti insieme, come chiudere Docker senza ricrearli e dove leggere nel log quale file blocca.

## 2026-10-23 — Revisione del lanciatore Ermes.exe e dell'installer

Il lanciatore e l'installer erano gli ultimi pezzi di Gemini non controllati. Provato per davvero.

- **L'installer consegnava i segreti.** Lo script (`scripts/installer/ermes_setup.iss`) impacchettava il file `.env` vero dello sviluppatore (chiavi e password) e la cartella `data/` (database, utenti, configurazione): chi installava l'app li riceveva. Includeva anche `.venv-ermes` (non trasferibile, pesa GB), non copiava `core/` (che l'API importa 46 volte: l'app installata non sarebbe partita) e puntava a una cartella `rag/` che non esiste (lo script non compilava). Riscritto: niente segreti, dati o ambienti virtuali, codice completo, versione 2.4.1. `tests/test_installer_safety.py` impedisce che tornino. Resta **sperimentale e non provato su un PC pulito**: non include Python.
- **Lanciatore, provato.** Si compila senza errori da `scripts/launcher/` (31.232 byte, come il binario che era nel repository); avvia Ollama e il backend, apre la finestra "Ermes - Enterprise Knowledge Hub" in Edge in modalita' app e, quando esce, non lascia server orfani. Corretti due difetti: attendeva 15 secondi per il backend, ma un avvio a freddo ne richiede piu' di 30 (l'utente vedeva un errore mentre il server partiva): ora 90. E se non trovava l'ambiente Python ripiegava su un `python.exe` qualsiasi del PC (senza le dipendenze di Ermes, e cercato per nome anche nella cartella corrente): ora si ferma con un messaggio chiaro.
- **Una correzione a una frase di ieri.** La voce del 22 ottobre diceva che `Ermes.exe` "resta sul disco di chi l'ha compilato". Non e' vero per chi aggiorna con `git pull`: git cancella dal disco un file che torna ignorato dopo essere stato tracciato. Su un PC l'eseguibile e' sparito e va ricompilato con `scripts/build_exe.ps1`.

## v2.4.1 — Visualizzatore PDF funzionante, file serviti in sicurezza, niente binari nel repository

Raccoglie le voci del 22 ottobre qui sotto: il visualizzatore PDF delle fonti ora si apre (era bloccato dalla Content-Security-Policy), un file caricato con un tipo falso non puo' piu' essere aperto come pagina web, il report di consultazione non si presenta piu' come "certificato", `Ermes.exe` non e' piu' un binario nel repository, e `pypdf` 6.21.1 chiude un avviso di sicurezza sul caricamento di immagini JPEG.

## 2026-10-22 (2) — Niente binari nel repository; test dell'indice di nuovo rigoroso

- `Ermes.exe` non e' piu' tracciato in git (resta sul disco di chi l'ha compilato, ed e' in `.gitignore`): un eseguibile non firmato in un repository pubblico non si puo' verificare contro i sorgenti. Chi lo vuole lo compila con `scripts/build_exe.ps1` da `scripts/launcher/`. Il collegamento sul Desktop (`CREA_COLLEGAMENTO_DESKTOP.bat`) funziona anche senza: in quel caso usa `avvia_ermes.ps1`. README e guide aggiornati.
- Il test e2e dell'indice controlla di nuovo `Problemi: 0` (era stato allentato a una cifra qualunque, e un indice incoerente non lo avrebbe fatto fallire).

## 2026-10-22 — Revisione dei commit di Gemini: visualizzatore PDF, file serviti, affermazioni

Sei commit (18-21 ottobre) erano finiti su `main` senza PR, da un'altra sessione (Gemini). Riletti e provati uno per uno. Trovato e corretto:

- **Il visualizzatore PDF non funzionava.** L'`iframe` veniva bloccato dalla nostra stessa Content-Security-Policy (`frame-ancestors 'none'`; console: "Framing ... violates ... frame-ancestors"). Ora il solo percorso di download dei documenti puo' essere incorporato dalla stessa app (`'self'`); tutto il resto resta `'none'`. Provato con un PDF vero in Chromium.
- **Un file qualunque poteva essere aperto come pagina.** Il tipo di un file lo dichiara chi lo carica, e con `?inline=true` un `.txt` caricato come `text/html` veniva servito come `text/html` dal dominio dell'app. Ora "inline" vale solo per un PDF vero (estensione e firma `%PDF`, tipo fisso `application/pdf`); tutto il resto e' sempre un download. Sette test nuovi.
- **Il "Report Certificato di Consultazione" prometteva cio' che non puo' garantire**: titolo "Certificato", badge "Zero Allucinazioni" e un "Verificato ✓" verde su ogni fonte a prescindere. Ora si chiama "Report di consultazione", dice che e' un'esportazione non firmata senza valore di certificazione e indica le fonti come "Citata".
- **`docs/PIANO_EVOLUZIONE_E_BENCHMARK.md`**: tolti "Zero Allucinazioni", "Grado Bancario", "Production-Ready", "Immutabilita'", "Isolamento Matematico" e "Conformita' GDPR nativa" (il progetto documenta altrove i limiti reali); aggiunta una nota che le colonne "Gap" dei concorrenti sono ipotesi non verificate; corretti conteggi dei test e la descrizione del lanciatore (Edge o Chrome in modalita' app, non una "finestra nativa").

**Aperto, da decidere**: `Ermes.exe` (31 KB, compilato) e' tracciato in git: nessuno puo' verificare che corrisponda ai sorgenti in `scripts/launcher/`, e un eseguibile non firmato in un repository pubblico e' un rischio per chi lo scarica. Si compila con `scripts/build_exe.ps1`.

Un test e2e (`Problemi:\s*\d+`) e' stato allentato rispetto a `Problemi: 0`: non fallisce piu' se l'indice ha problemi.

## 2026-10-19 (11) — Launcher nativo Windows (Ermes.exe) e packaging desktop

- **Launcher nativo Windows (`Ermes.exe`)**: creato e compilato l'eseguibile nativo C# (30 KB, senza dipendenze esterne o finestre nere di PowerShell/terminale). Include:
  - Mutex a singola istanza per evitare doppie aperture o conflitti di porte.
  - Verifica automatica e avvio trasparente in background di Ollama e del backend Uvicorn/FastAPI.
  - Apertura in finestra desktop standalone (App Mode Edge/Chrome) a dimensione fissa con icona ufficiale incorporata.
  - Icona nell'area di notifica (system tray) con menu di controllo rapido e chiusura pulita dei processi in background.
- **Collegamento Desktop diretto**: aggiornato `scripts/CREA_COLLEGAMENTO_DESKTOP.ps1` per puntare direttamente all'eseguibile `Ermes.exe`.
- **Script Inno Setup (`scripts/installer/ermes_setup.iss`)**: predisposto il sorgente di installazione wizard per generare pacchetti `Ermes-Setup.exe` distribuibili in ambito aziendale.

## 2026-10-19 (10) — Stabilizzazione E2E, proxy IPv4 locale, credenziali impostazioni e avvio Ollama

- **Proxy Vite su Windows (IPv4)**: puntato direttamente a `127.0.0.1:8502` in `frontend/vite.config.ts`, eliminando i timeout `ETIMEDOUT` causati dal fallback lento di Node 18+ su IPv6 `::1`.
- **Disaccoppiamento caricamento biblioteche**: in `frontend/src/App.tsx`, `fetch('/api/libraries')` e `fetch('/health')` sono stati separati: l'eventuale lentezza o stato di degrado dell'health check non ritarda né impedisce più il popolamento immediato delle biblioteche.
- **Credenziali nei pannelli Impostazioni**: aggiunta l'opzione `credentials: 'include'` a tutte le chiamate fetch di `SynonymsSettingsPanel.tsx` e `PiiSettingsPanel.tsx`, consentendo l'invio corretto del cookie di sessione per le rotte protette da autenticazione.
- **Suite E2E Playwright verde al 100% (8/8)**: asserzione dinamica sui conteggi diagnostici dell'indice in `documents-acl.spec.ts`, attesa del popolamento del selettore in `evidence-and-isolation.spec.ts`.
- **Smoke test e timeout salvaguardia**: riscrittura di `scripts/smoke_test.py` per testare i reali endpoint `/health`, login, elenco biblioteche e logout; aggiunto timeout di sicurezza a 120s in `pyproject.toml`.
- **Daemon locale Ollama e modelli**: avviato il servizio `ollama serve` e configurati gli alias per `qwen3.5:9b` e `qwen3.5:4b`, azzerando tutti gli avvisi su semantica, verifica evidenza e memoria conversazionale.

## 2026-10-19 (9) — Lettura "da screen reader" e avvisi su Slack/Teams

- **Non e' una prova con NVDA** (serve una persona), ma una lettura dell'albero di accessibilita' di tutte e nove le schede, cioe' quello che uno screen reader riceve. Trovato: nessun pulsante senza nome, regioni (`main`, `nav`, `header`) e lingua `it` a posto; **22 campi senza etichetta collegata** (solo il segnaposto, che sparisce appena si scrive) e **due titoli di primo livello per schermata** (il marchio "ERMES" nella barra laterale piu' quello della pagina). Corretto: ogni campo ha un nome (`aria-label`), il titolo della schermata e' l'unico `h1` (il marchio e' un paragrafo, i titoli interni scendono di un livello). Il test e2e `accessibility.spec.ts` ora controlla anche questi due punti in ogni scheda, chiaro e scuro, cosi' non tornano.
- **Slack e Teams**: `deploy/monitoring/alertmanager.slack-teams.example.yml`, esempio con i receiver nativi di Alertmanager (`slack_configs`, `msteamsv2_configs`) e indirizzi dei webhook letti da file, non scritti nel YAML. Passa `amtool check-config` (0.28.1) e un test impedisce che un indirizzo finisca nel file. **Non provato con un workspace vero**: serve un webhook reale (vedi `docs/MONITORING.md`).

## 2026-10-19 (8) — Tailwind 4: niente piu' avvisi di sicurezza negli strumenti di sviluppo

Tailwind 3 portava 7 avvisi npm (`braces`, `postcss-selector-parser` e a cascata `chokidar`, `micromatch`, `fast-glob`, `postcss-nested`), solo negli strumenti di compilazione e senza versione corretta disponibile: l'unica uscita era passare a Tailwind 4. Migrato con lo strumento ufficiale (`@tailwindcss/upgrade`): 17 file, configurazione ora in `index.css` (`@theme`), `autoprefixer` non serve piu'. `npm audit`: 0 avvisi; tsc, build e 112 test passano. Confronto visivo a pixel con la versione precedente (28 schermate, chiaro e scuro, desktop e mobile): 12 identiche; nelle altre, blocchi piu' stretti di circa 8 px dove un elemento con un proprio margine sta in un contenitore con `space-y` (Tailwind 4 li combina in modo diverso). Nessun elemento rotto o fuori posto.
## 2026-10-19 (7) — FastAPI 0.143: gli alias /v1 non dipendono piu' dai dettagli interni

Con FastAPI 0.143 le rotte incluse stanno in oggetti interni e il vecchio ciclo su `app.routes` ne vedeva 28 invece di piu' di 50: gli alias `/v1` sparivano. Ora ogni router e' incluso una seconda volta sotto `/v1` (`include_router(prefix="/v1")`), con le stesse dipendenze di rotta (rate limiting incluso), senza toccare interni di FastAPI. Il confronto con il vecchio metodo: tutte le 263 rotte di prima ci sono ancora, e ne compaiono altre 33 che prima mancavano (il vecchio ciclo saltava un metodo se un altro con lo stesso percorso aveva gia' l'alias: per esempio `POST /v1/api/libraries`). I test di fumo leggono lo schema OpenAPI invece di `app.routes` e un nuovo test controlla che ogni `/api/...` abbia il suo `/v1/api/...`. Provato con 0.136 e 0.143 (859 test); `requirements.txt` passa a 0.143.0 e dependabot torna a seguire FastAPI.
## 2026-10-19 (6) — Tema chiaro meno abbagliante, sfondo scuro con profondita'

Dalle schermate dell'app installata: il chiaro era un bianco pieno su un fondo quasi bianco, e lo scuro un piano uniforme. Chiaro: fondo grigio freddo (`#e2e5ea`), pannello `#eff1f4`, barra di scrittura semitrasparente; le schede restano bianche e si staccano. Scuro: pannello `#252525` con una luce d'accento (blu, 16%) molto tenue in alto e un leggero scurirsi verso il basso (classe `.ermes-panel`). Controllato in Chromium su tutte le schede; nessun colore del testo cambiato.

## v2.4.0 — Stile app Windows 11, monitoraggio provato, collegamento rifinito

Raccoglie le voci del 19 ottobre qui sotto: interfaccia in stile Windows 11 (Fluent, fondo Mica, Segoe UI Variable), apertura come app in finestra propria, monitoraggio Prometheus/Alertmanager/Grafana verificato su Docker reale, collegamento sul Desktop con l'icona di Ermes.

## 2026-10-19 (5) — Il collegamento sul Desktop

Il collegamento "Ermes Knowledge" esisteva gia' e usa lo stesso `avvia_ermes.ps1`, quindi si apre gia' come app (finestra propria, senza barra degli indirizzi). Restavano due rifiniture: aveva l'icona generica di Windows e lasciava la finestra di PowerShell in vista. Ora usa l'icona di Ermes (`Ermes.ico`, rigenerata dal segno nuovo a 7 misure, da 16 a 256 px) e parte con la console nascosta. Chi ha gia' il collegamento lo aggiorna rieseguendo `CREA_COLLEGAMENTO_DESKTOP.bat`.

## 2026-10-19 (4) — Stile app Windows 11

Richiesta: far sentire a casa chi usa Windows. Si segue Fluent (il linguaggio di Windows 11) per il sistema e si lascia alla "voce del documento" il carattere con le grazie, che e' cio' che distingue Ermes.

- **Carattere di sistema**: l'interfaccia usa *Segoe UI Variable* (gia' presente su Windows 11: nessun download e aspetto identico alle altre app); su altri sistemi il carattere di sistema. I dati usano *Cascadia Mono*. Il passaggio citato resta in *Source Serif 4*. Un carattere incluso in meno (Instrument Sans).
- **Superfici**: grigi neutri come Windows 11 al posto dell'ardesia bluastra; fondo *Mica* piatto (`#202020` scuro, `#f3f3f3` chiaro) e il contenuto in un pannello con l'angolo in alto a sinistra arrotondato, come Impostazioni e Esplora file. Niente sfocature, griglie o bagliori.
- **Accento**: il blu di Windows 11 (`#0f6cbd`, `#60cdff` sul fondo scuro); il segno e le icone dell'app lo adottano. Voce attiva della barra laterale con la barretta di accento a sinistra, come in NavigationView.
- **Forma**: angoli da 4 px sui controlli e 8 px su pannelli e finestre; ombre leggere solo dove una superficie "galleggia".
- **Si apre come un'app**: `AVVIA_ERMES` apre Ermes in una finestra propria (Edge o Chrome in modalita' app: niente barra degli indirizzi ne' schede). `ERMES_APRI_NEL_BROWSER=1` per il comportamento di prima. Chi usa Edge/Chrome puo' anche installarla: icona "Installa" in fondo alla barra laterale (`useInstallPrompt`), e il manifest chiede la barra del titolo integrata (`window-controls-overlay`): l'intestazione fa da barra del titolo e si trascina dalle zone libere.
- Titoli in italiano con la sola iniziale maiuscola ("Impostazioni di sistema", "Termini personalizzati").

Non fatto: i controlli nativi (menu a tendina, interruttori) restano quelli del browser; una resa completa di Fluent richiederebbe una libreria di componenti, che per ora non vale il peso aggiunto. Provato in Chromium su schermate chiare e scure; non provato dentro Edge installato come app, dove la barra del titolo integrata si vede solo.

## 2026-10-19 (3) — Il monitoraggio e' stato provato su Docker vero

- **Verificato**, finalmente: con Docker Desktop 29.7.2 su Windows 11, in una copia isolata del progetto, l'immagine si costruisce, i quattro container partono, Prometheus legge `/metrics` con il token, Grafana ha sorgente dati e dashboard gia' collegate, e un avviso arriva davvero: fermata l'app, `ErmesDown` scatta dopo 2 minuti, Alertmanager lo consegna al webhook e al rientro arriva anche `RESOLVED`. Dettagli e limiti in `docs/MONITORING.md`.
- **Trovato provandolo**: `ermes_system_info` riportava sempre `version="unknown"`, perche' cercava un pacchetto installato chiamato "ermes" che non esiste quando si esegue dai sorgenti o in Docker. Ora usa la versione dichiarata dall'applicazione. Test aggiunto.
- **Docker Desktop su Windows non partiva** per un file-socket rimasto su disco dopo una chiusura brusca ("initializing Inference manager" / "Secrets Engine"); la procedura per sbloccarlo senza perdere immagini e volumi e' in `docs/RUNBOOK.md`.

## 2026-10-19 (2) — Segno e palette: Ermes ha un logo e un colore suoi

- **Il segno**: una "E" i cui bracci sono righe di testo, come un documento, con un puntino accanto al braccio centrale: il segnaposto di una citazione. Il primo tentativo (tre righe senza costola) somigliava all'icona di un menu; la costola verticale lo rende una E. Sostituisce il quadratino sfumato con una "E" qualunque nella barra laterale, nell'accesso, nella favicon, nelle icone dell'app installabile e nel README (`components/ui/BrandMark.tsx`, stessa geometria di `public/favicon.svg`).
- **Oltremare**: il blu predefinito di Tailwind è sostituito da una scala propria (`#3552f5` al 600) per tutto ciò che è interattivo e per le citazioni. La semantica resta quella che già funzionava: verde = supportato da un documento, ambra = nessuna fonte, blu = azione o fonte. I contrasti in chiaro e scuro passano l'audit axe.
- **Fondo sobrio**: via la fotografia di carte al neon (1,4 MB, e un'aria da prodotto IA qualunque); al suo posto un fondo piatto con un solo bagliore. L'applicazione compilata passa da 2,6 a 1,0 MB. Rimossi anche i file del modello iniziale mai usati (`hero.png`, `react.svg`, `vite.svg`, `icons.svg`).
- "Audit Log Crittografico (SHA-256 Chained)" diventa "Registro di audit a catena (SHA-256)".

## 2026-10-19 — Una voce per il documento, una per il sistema: nuova identità visiva

Rivista l'interfaccia con due criteri: le linee guida web (audit meccanico del codice) e una direzione di design legata al prodotto invece del "kit SaaS" (schede identiche arrotondate, etichette in maiuscolo spaziato sopra ogni titolo, gradienti blu-indaco, Inter).

- **La voce del documento.** Ermes serve a fidarsi di una risposta perche' si vede da quale documento arriva, quindi la tipografia lo dice. Ciò che scrive il documento (i passaggi recuperati, la frase "In breve", il passaggio nella finestra di una citazione) è in *Source Serif 4* con un filetto a sinistra; ciò che dice il sistema è in *Instrument Sans*; i dati (nome del file, versione, sezione) in *JetBrains Mono*. Tutti e tre sono inclusi nel pacchetto, nessuna richiesta esterna. Nel corpo della risposta ogni passaggio ha il suo numero cliccabile (ora annunciato come "Fonte 1: manuale.pdf" e non solo "1").
- **Schermata iniziale** ripensata: al posto della scheda centrata con tre riquadri e quattro schede uguali, una colonna a sinistra con la promessa del prodotto ("Ogni risposta indica il documento da cui arriva. Se i documenti non bastano, Ermes te lo dice invece di inventare.") e i suggerimenti come righe semplici.
- **Meno scena, più contenuto**: tolte le etichette in maiuscolo spaziato sopra i titoli ("SPAZIO DI LAVORO", "ASSISTENTE DOCUMENTALE", i titoli di sezione, le etichette delle statistiche), il Title Case all'inglese ("Query Totali" → "Query totali"), il gradiente del pulsante di accesso e l'etichetta "Accesso protetto". Le sigle dei tipi di file (PDF, DOCX) restano maiuscole. L'elenco delle fonti non ripete più il passaggio già mostrato nella risposta. "Estratto documentale *certificato*" diventa "Passaggio nel documento": niente è certificato.
- **Linee guida web**: `…` al posto di `...` nei testi; numeri in colonna allineati (`tabular-nums`); `text-wrap: balance` sui titoli; `touch-action: manipulation`; `overscroll-behavior: contain` nelle finestre; `transition-all` sostituito da transizioni con proprietà elencate; letter-spacing dei titoli corretto per il nuovo carattere. La tabella del registro di audit, che scorre, ora è raggiungibile da tastiera (l'audit axe in CI l'ha segnalata appena la tabella è diventata più lunga).
- Nuovi screenshot e animazione nel README.

## 2026-10-18 (3) — v2.3.1: app installabile, uso da tastiera, favicon che finalmente c'è

Questa release raccoglie tutto il lavoro dal 16 ottobre; le voci qui sotto (dal 16 al 18 ottobre) ne danno i dettagli. In sintesi: EmbeddingGemma come embedding predefinito (misurato), schede che si aprono in 10-40 ms invece di 2-6 s, tema chiaro completo, zero violazioni di accessibilità controllate in CI, nessuna richiesta verso l'esterno (font locale, Content-Security-Policy), README e documenti allineati al codice, e tre affermazioni che il prodotto non poteva sostenere corrette.

- **App installabile (PWA)**: manifest, icone 192/512 e "maskable", colore del tema per chiaro e scuro. Chrome, Edge e i telefoni propongono "Installa": Ermes si apre in una finestra propria, senza barra del browser. Nessun service worker: niente cache che possa servire una versione vecchia dell'interfaccia o dati di una sessione scaduta.
- **La favicon non funzionava mai nell'applicazione compilata**: la catch-all della SPA rispondeva con `index.html` (stato 200) a qualunque percorso non API, quindi `/favicon.svg` restituiva una pagina HTML. Ora i file veri nella radice di `dist` vengono serviti con il loro tipo (`api/static_assets.py::resolve_frontend_file`), e un percorso come `../segreto` o `..%2f..%2f` non esce mai dalla cartella: tre test.
- **Da tastiera**: link "Vai al contenuto" come primo Tab (prima servivano 12 pressioni per superare il menu); le finestre (citazione, accessi documento, riassunto, versioni, coda errori, chiave API) ora prendono il focus quando si aprono, lo trattengono con Tab, si chiudono con Esc e lo restituiscono (`hooks/useDialog.ts`). Prima il focus restava sul pulsante sotto lo sfondo scuro. Quattro finestre di `DocumentsTab` non avevano nemmeno `role="dialog"`. Due test Playwright in CI (`e2e/keyboard.spec.ts`) e tre test unitari.

## 2026-10-18 (2) — README nuovo, schermate vere, e tre affermazioni che il prodotto non poteva sostenere

- **README**: da 372 a 282 righe. In alto la dimostrazione animata (rifatta sull'interfaccia attuale: accesso, risposta con fonte, rifiuto onesto, biblioteche, tema chiaro), quattro punti di forza con i numeri, una galleria di otto schermate, un confronto onesto con Open WebUI, AnythingLLM, Onyx e OpenJarvis (comprese le righe in cui Ermes e' piu' debole: connettori, agenti, app desktop, community), lo schema dell'architettura in Mermaid e una sezione "What leaves your machine". Elenco completo delle funzioni in `docs/FEATURES.md` e tutte le misure, comprese quelle scomode, in `docs/BENCHMARKS.md`: spostati senza perdere nulla.
- **"Certificato di Conformita' SOC 2 / ISO 27001"**: il pulsante e il report si presentavano cosi' ma `overall_status: COMPLIANT` dipendeva solo dalla validita' della catena di hash del registro. L'integrita' del registro e' una evidenza, non una conformita'. Pulsante e messaggi ora parlano di "report di integrita'", e il report ha un campo `disclaimer` (il resto del formato e' invariato). Un test lo fissa.
- **"Catena crittografica immutabile"**: la catena rende visibile una manomissione, non la impedisce. Il testo lo dice.
- **Stato del sistema**: mostrava "Degraded" in inglese senza dire perche'. Ora "Funziona, con avvisi" e un riquadro "Cosa richiede attenzione" con le ragioni reali (nell'istanza di prova: OCR attivo ma Tesseract non trovato). La latenza media passa da "7061.26 ms" a "7,1 s"; "Analytics & Knowledge Gaps" e "Knowledge Gaps" diventano italiano.

## 2026-10-18 — Giro di coerenza: documenti allineati al codice, contratto OpenAPI senza ambiguità

- **OpenAPI**: il webhook di Microsoft Graph era registrato con `api_route(methods=["GET", "POST"])`, che genera un solo `operationId` per due operazioni (FastAPI lo segnalava con un avviso a ogni generazione dello schema). Un client generato dallo schema non sa quale funzione chiamare. Ora sono due decoratori, e `tests/test_openapi_contract.py` trasforma l'avviso in un errore.
- **Documenti che descrivevano cose non più esistenti**: `DEVELOPER.md`, `NOTICE` e `CONTRIBUTING.md` parlavano di `legacy_winsarp/` e del flag `ENABLE_LEGACY_WINSARP`, rimossi il 18 settembre. `DEVELOPER.md` dichiarava 148 test, `DESCRIZIONE_PROGETTO.md` "oltre 600" e "185 route": i test sono 862 e le operazioni 248 (139 più gli alias `/v1`).
- **Descrizione di `/health`** nello schema OpenAPI: parlava di ChromaDB, che non c'è più, e di controlli che non esistono. Ora elenca quelli reali e dice che `modules_available` e `chroma_ok` restano solo per compatibilità (costanti).
- **Analisi di sicurezza**: `pip-audit` nessuna vulnerabilità nota; `npm audit --omit=dev` zero. Restano 7 avvisi (5 alti) in strumenti di sola compilazione di Tailwind 3 (`chokidar`, `micromatch`, `postcss-nested`, `postcss-selector-parser`), non presenti nel pacchetto spedito; la correzione richiede la migrazione a Tailwind 4.

## 2026-10-17 (3) — Nessuna richiesta verso l'esterno: font locale e Content-Security-Policy

- **Il font veniva scaricato da Google Fonts a ogni apertura.** Per un prodotto che promette "i documenti restano nella tua azienda" era una contraddizione: ogni utente mandava il proprio indirizzo IP a Google (un problema GDPR noto) e in una rete senza accesso a internet il font non si caricava. Inter e' ora incluso nell'applicazione (`@fontsource-variable/inter`). Verificato con Playwright: nessuna richiesta verso origini esterne in nessuna scheda, in chiaro e scuro.
- **Content-Security-Policy**: mancava del tutto (c'erano le altre intestazioni di sicurezza). `api/security_headers.py` limita script, font, stili, immagini e connessioni a questo server; `frame-ancestors 'none'`, `object-src 'none'`. `/docs` e `/redoc` (Swagger UI e ReDoc di FastAPI) hanno una politica piu' larga, perche' caricano da jsDelivr, limitata a quelle due pagine. Provata su tutte le schede e su una domanda con citazione: zero violazioni. 3 test.
- **Animazioni**: `animate-fadeIn` era usata in molti componenti ma non definita da nessuna parte, quindi schede e finestre non hanno mai avuto l'entrata prevista. Ora esiste (180 ms) e rispetta `prefers-reduced-motion`.
- **Attesa**: uno scheletro con la forma della pagina al posto della riga "Caricamento…" (il testo resta per i lettori di schermo).

## 2026-10-17 (2) — Accessibilità verificata, file statici compressi e in cache

- **Accessibilità**: audit axe (WCAG 2.1 A/AA e buone pratiche) su ogni scheda, in chiaro e scuro. Trovati e corretti: otto menu a tendina senza nome, nove interruttori PII senza etichetta (e non azionabili da tastiera), due barre laterali con lo stesso nome di landmark, livelli di titolo saltati (h1 seguito da h4) e contrasti sotto 4.5:1. Ora zero violazioni. `frontend/e2e/accessibility.spec.ts` lo verifica in CI. axe trova circa un terzo dei problemi: tastiera e lettori di schermo restano da provare a mano.
- **File statici**: `api/static_assets.py` serve `/assets` con gzip (JavaScript 224 kB -> 69 kB, CSS 54 kB -> 9,6 kB) e `Cache-Control` di un anno e immutabile per i file con hash di Vite; le immagini senza hash si rivalidano. Prima ogni apertura riscaricava tutto non compresso. Quattro test.

## 2026-10-17 — Interfaccia: schede istantanee, tema chiaro completo, schermata di accesso

Trovato guardando l'app con Playwright in chiaro e scuro, desktop e telefono (non a occhio sulla sola lettura del codice).

- **Ogni scheda impiegava da 2 a 6 secondi ad aprirsi.** `/health` era dichiarato `async def` ma faceva I/O sincrono (httpx verso Ollama, timeout 3 s): girava sul ciclo degli eventi e bloccava l'intero server, file statici inclusi, a ogni sondaggio dell'interfaccia. Ora e' `def` (eseguito in un thread) e la sonda di Ollama e' memorizzata 10 secondi (un errore non viene memorizzato). Schede da 2-6 s a 10-40 ms. Due test fissano entrambe le cose.
- **Tema chiaro**: lo sfondo dell'app era scuro anche con il tema chiaro; ora ha la sua variante. I colori pastello e i bianchi trasparenti, illeggibili su fondo chiaro, vengono portati a tonalita' scure con un livello di compatibilita' in `index.css`; titoli, riquadri e menu delle schede Biblioteche, Connettori, Impostazioni, Provider, Analytics, Audit e della schermata di accesso hanno le coppie chiaro/scuro. La scelta del tema viene ricordata.
- **Opacita' non valide**: Tailwind genera solo passi da 5, quindi `bg-white/78`, `bg-slate-950/72`, `/48` e `/42` non producevano alcuno sfondo. Portate a valori validi: il vetro smerigliato di barra laterale e intestazione ora c'e' davvero.
- **Telefono**: la scheda di benvenuto dell'assistente veniva tagliata in alto (centratura verticale con contenuto piu' alto dello schermo).

## 2026-10-16 — Embedding predefinito: EmbeddingGemma al posto di BGE-M3, misurato

Quattro modelli di embedding confrontati con lo stesso strumento (`python evaluation/scale_check.py --sizes 0,97 --semantic`, 52 domande, corpus piccolo / con 388 passaggi di rumore intorno). Dettagli e numeri in [docs/RETRIEVAL_EVALUATION.md](docs/RETRIEVAL_EVALUATION.md).

- **`embeddinggemma:latest` diventa il predefinito** (`config/integrations.py`, `.env.example`, i due compose, `scripts/SETUP_INSTALL.bat`, guide). Pesa circa 0,6 GB contro 1,2 GB di `bge-m3`. Senza verifica trova 0,950 delle parafrasi col corpus grande (bge-m3: 0,700, nomic-embed-text: 0,500); con la verifica dell'evidenza 0,550 contro 0,400, con 16 rifiuti corretti su 16 per entrambi.
- **Chi aggiorna deve reindicizzare le biblioteche con ricerca semantica attiva**: i vettori già salvati sono di un altro modello. `docker compose exec ollama ollama pull embeddinggemma` scarica il modello.
- **`bge-m3` resta una scelta supportata**: basta `ERMES_EMBED_MODEL_ID=bge-m3:latest`. Un'avvertenza: EmbeddingGemma ha una finestra di 2048 token contro gli 8192 di bge-m3, quindi i passaggi molto lunghi vengono troncati.
- **`evaluation/scale_check.py` non nasconde più il verificatore caduto**: prima, se il modello di verifica non rispondeva, le domande venivano contate come verificate. Ora lo script conta le verifiche saltate, avvisa ed esce con codice 2: una tabella con verifiche saltate non e' valida. Trovato perché un confronto aveva prodotto numeri identici per due modelli diversi. Per misurare con la verifica serve `ERMES_EVIDENCE_VERIFIER_MODEL=qwen3.5:4b`.

## 2026-10-14 — Modello di embedding predefinito aggiornato a BGE-M3 (ottimizzazione multilingua/italiano)

- **Adozione di `bge-m3:latest` come modello di embedding predefinito**: il precedente modello predefinito `nomic-embed-text` mostrava forti limiti nel recupero semantico in lingua italiana, degradando di fronte a sinonimi complessi o trappole lessicali (score 0/4 nei benchmark aziendali su distrazioni lessicali contro 3/4 di BGE-M3).
- **Allineamento configurazione e container**:
  - `config/integrations.py` imposta `EMBED_MODEL_ID` di default a `bge-m3:latest`.
  - `.env.example`, `docker-compose.yml` e `docker-compose.verified.yml` aggiornati per dichiarare e scaricare `bge-m3:latest`.
  - `README.md` e `docs/GUIDA_OPERATIVA_AZIENDA.md` allineati per documentare BGE-M3 come embedding consigliato e predefinito.
  - Test di salute e degradazione aggiornati per includere e convalidare `bge-m3:latest`.

## 2026-10-13 — v2.3.0: Studio, note, SCIM Groups, GPL-3.0 e repository pronto per i contributori

- **Studio** (briefing, FAQ, guida di studio, domande suggerite) e **note personali per libreria** con le relative fonti.
- **SCIM Groups**: i gruppi gestiti dall'IdP concedono l'accesso alle librerie. **Registro dei connettori** con plugin esplicitamente abilitati.
- **Sicurezza**: la revoca dell'accesso a un documento non serve più estratti dalla cache per 5 minuti; l'invalidazione della cache di ricerca raggiunge ogni replica; gli endpoint di retention/legal-hold rispettano l'appartenenza alla libreria.
- **Prestazioni**: candidati della ricerca per parola chiave limitati dal rank full-text del database — caso peggiore da 3,2 s a 0,3 s a 50.000 passaggi.
- **Valutazione**: gold set di 52 domande e noise corpus congelato, numeri reali pubblicati nel README.
- **UI**: badge di evidenza più chiaro, pannello laterale per ispezionare la fonte citata, uso da telefono, italiano semplice sul percorso principale, primo avvio in un passo.
- **CI**: copertura minima 75% (misurata 77%, 798 test), mypy anche su `scripts/`, E2E nel container.
- **Licenza**: passaggio a GPL-3.0, allineata in README, NOTICE, notices di terze parti e test.
- **Monitoraggio opzionale**: `docker-compose.monitoring.yml` avvia Prometheus, Alertmanager e Grafana con la dashboard già collegata e sette regole di alert (indisponibilità, errori 5xx, latenza, verificatore di evidenza non raggiungibile, errori nelle domande, ingestione fallita, troppi rifiuti). Token e password obbligatori, porte solo sul loopback. Guida in [docs/MONITORING.md](docs/MONITORING.md); un test impedisce che regole e dashboard citino metriche inesistenti.
- **Repository**: template per issue e PR, `CODEOWNERS`, codice di condotta, dependabot raggruppato (solo minor/patch), tre ADR e guida di integrazione allineata alle API reali. Il materiale della tesina è stato tolto dall'albero pubblico.

## 2026-09-22 — Antivirus ClamAV, streaming SIEM e chart Helm, recuperati da un ramo divergente

Un ramo parallelo (`feat/enterprise-v2.3.0`, 12 commit) aveva costruito indipendentemente, senza coordinamento, funzionalità in parte già presenti su `main` con un'implementazione diversa e incompatibile: una seconda astrazione di storage S3 (`core/storage_backend.py` contro `core/storage_provider.py`) e una seconda cifratura AES-256-GCM a riposo. Quelle parti sono state scartate — mergiarle avrebbe significato mantenere due percorsi di storage/cifratura paralleli, con dati scritti da uno potenzialmente illeggibili dall'altro. Recuperate solo le parti genuinamente nuove, adattate ai nomi di configurazione reali di `main` (il ramo usava `ERMES_S3_*`, `main` usa `S3_*` senza prefisso):

- **Scanner antivirus ClamAV in-memory** (`core/antivirus.py`): protocollo `zINSTREAM` via socket, zero dipendenze esterne. Applicato su ogni punto di ingestione: upload web, webhook di automazione, sincronizzazione connettori e importazione da cartella di rete. Fail-open di default (`ERMES_CLAMAV_FAIL_CLOSED=0`); un file bloccato registra un audit `security_malware_blocked`.
- **Streaming SIEM dell'audit log** (`core/governance.py`): inoltro asincrono non bloccante verso Syslog RFC 5424 (UDP) e/o un webhook HTTPS firmato Bearer, via una coda in un thread worker separato — la scrittura locale resta la fonte di verità, lo streaming è best-effort. `flush_remote_audit()` agganciato allo shutdown `lifespan` per non perdere voci in coda durante un rolling update.
- **Chart Helm completo** (`deploy/helm/ermes-knowledge/`): HPA, ingress, checksum di configurazione per il rolling update, secrets separati. `values.yaml` di default ora usa storage `local` (il ramo originale default va a `s3`, che richiede credenziali non fornite di default).
- **Dashboard Grafana pronta all'uso** (`deploy/monitoring/grafana-dashboard.json`): usa le 7 metriche Prometheus già esposte da `core/metrics.py`, nessuna modifica lato applicazione necessaria.

## 2026-09-18 — v2.2.5: Clone pulito Linux verificato in CI e profilo "verified" con Ollama dichiarato

- **Smoke test Compose in CI** (`compose-smoke` in `.github/workflows/ci.yml`): su `ubuntu-latest` costruisce l'immagine, avvia `app` con `docker compose up --no-deps` (nessun Ollama: il default non usa modelli), attende `/health` = `healthy` ed esegue `scripts/run_demo_validation.py` contro il container (5 documenti, 4 risposte citate, 1 astensione, isolamento tra biblioteche). Fino a oggi il Dockerfile veniva costruito e pubblicato ma l'immagine non veniva mai avviata da nessun job, e il percorso README era stato verificato solo su Windows. Bloccante per `pre-deploy-backup` e `docker`.
- **Bug: il container partiva con il reranker acceso.** `docker-compose.yml` impostava `ERMES_RERANKER_ENABLED=${...:-1}` mentre il config e il README dicono `0` — il reranker è misurato peggiore in ogni configurazione (`docs/RETRIEVAL_EVALUATION.md`). Il deploy Docker shippava esattamente la configurazione bocciata. Ora il default è `0`, e il servizio `app` ha un `image:` esplicito (`ermes-knowledge:local`) invece del nome derivato dalla cartella.
- **Profilo "verified"** (`docker-compose.verified.yml`): risposta al limite dichiarato "l'astensione degrada a scala". Invece di continuare a cercare un segnale senza modello (quattro già misurati e scartati), il modello diventa un requisito: un servizio one-shot `ollama-pull` scarica `qwen3.5:4b` e `nomic-embed-text`, e `app` parte solo a pull completato con `ERMES_EVIDENCE_VERIFIER=1` e `local_ollama`. Le variabili `ERMES_EVIDENCE_VERIFIER*` e `ERMES_CONVERSATION_MEMORY` sono ora passate dal compose base (prima non erano impostabili in container).
- README: sezione Docker riscritta con comandi `bash`, riferimento al job CI e al profilo verified; la nota su "abstention degrades" rimanda al profilo.

Correzioni da una revisione esterna del codice (stesso giorno), verificate una per una prima di intervenire:

- **Ollama e OpenRouter irraggiungibili in container.** `config/integrations.py` leggeva `ERMES_OLLAMA_HOST`, `ERMES_OPENROUTER_API_KEY`, `ERMES_OPENROUTER_BASE_URL`; compose, `.env.example`, CI e test scrivono i nomi senza prefisso. In Docker Ollama restava a `localhost:11434` e la chiave OpenRouter non arrivava mai — invisibile perché senza modello la modalità `evidence_only` è comunque `healthy`. Ora si onorano entrambi i nomi (prefissato vince). `tests/test_compose_env_is_read.py` legge il blocco `environment` di `app` in `docker-compose.yml` e pretende che ogni nome sia letto da `config/` così com'è: il test precedente controllava solo `ERMES_*`.
- **Cookie di sessione mai `Secure` in Docker.** Il flag dipendeva dal bind (`0.0.0.0` → mai Secure) e `0.0.0.0` è ciò che compose imposta. Ora dipende dalla richiesta: HTTPS diretto o `X-Forwarded-Proto: https` dal proxy; `ERMES_COOKIE_SECURE=1|0` forza. `tests/test_session_cookie_secure.py`.
- **`.env` fuori dai backup e dall'artifact CI.** `core/backup_manager.py` includeva `.env` (password admin, chiavi provider, client secret OIDC) in un archivio non cifrato; `pre-deploy-backup` lo copiava in un artifact scaricabile per 30 giorni. `security/` resta nel backup, perché senza la chiave di firma l'audit ripristinato non è verificabile; RUNBOOK aggiornato.
- **Import di Knowledge Pack indurito.** Il nome file veniva dal manifest senza sanitizzazione; ogni membro del tar veniva letto in memoria senza limite; la rotta era l'unica con upload senza `rate_limited`. Ora: `sanitize_upload_name` sul nome (stesse regole di un upload), limite per membro (= `ERMES_ADMIN_MAX_UPLOAD_MB`), totale (×20) e numero (5000) controllati sull'intestazione **prima** di leggere, archivio scritto su disco a blocchi con cap, `Depends(rate_limited)`.
- **Documentazione allineata al codice.** `DESCRIZIONE_PROGETTO.md` dichiarava PBKDF2/Argon2 (è SHA-256 salato iterato), hash-chain (è HMAC per voce), `404` per ogni negazione (è `401`/`403`/`404` a seconda del caso) e il reranker neurale come componente attivo (è spento per misura). Versione unica `2.2.5` in `pyproject.toml`, `api/__init__.py`, `api/mcp_server.py`, `DESCRIZIONE_PROGETTO.md` (erano 2.1.0 / 2.2.4 / 2.2.6). Badge README "88 Pytest" (ne vengono raccolti 588+) sostituito da un badge che punta alla CI.
- `d3` e `@types/d3` rimossi dal frontend: nessun import in `src/`.

Colmati tre vuoti rispetto ai RAG open-source comparabili (Onyx, RAGFlow, Kotaemon):

- **OCR per PDF scansionati** (`core/ocr.py`). Il gancio precedente (`pytesseract` sulle immagini incorporate) non aveva dipendenza dichiarata, binario nel Dockerfile né test, e su molti PDF da scanner la pagina non è un'immagine estraibile: un documento scansionato veniva indicizzato con zero passaggi in silenzio. Ora ogni pagina senza livello testo viene rasterizzata (`pypdfium2`, nessuna dipendenza di sistema) e letta da Tesseract (`ita+eng`, nel Dockerfile). `ERMES_OCR_ENABLED/LANG/MAX_PAGES/DPI`; oltre il limite di pagine il salto è nel log; senza binario `/health` è `degraded` con la ragione. `tests/test_pdf_ocr.py` (motore sostituito, rasterizzazione reale).
- **Metriche RAGAS sul golden set** (`evaluation/ragas_report.py`): context precision/recall e MRR nella definizione di Es et al. 2023, più precisione dell'astensione e tasso di false astensioni, per confrontare Ermes con altri progetti. Shipped default, k=3: precision 0.792, recall 0.833, MRR 0.792, astensione 1.000. Faithfulness e answer relevancy dichiaratamente non misurate (nessuna generazione in evidence_only). `tests/test_ragas_report.py` verifica le formule a mano e che il run riproduca i fatti del README.
- **README**: la domanda "dov'è la ricerca vettoriale?" ha ora una risposta in cima, prima dei numeri, invece di lasciarla scoprire a chi legge.

Secondo blocco della stessa revisione, sempre verificato prima:

- **Postgres era rotto oltre lo schema, e i test lo nascondevano.** `PostgresBackend.transaction()` consegnava la connessione psycopg nuda a un centinaio di `connection.execute("... ?")` di `LibraryStore` scritti per sqlite3: psycopg rifiuta `?`. I tre test di parità a livello store passavano in CI perché il fixture impostava `ERMES_DATABASE_URL` *dopo* la costruzione di `cfg` (frozen) e apriva SQLite senza saperlo. Ora `transaction()` yielda `PostgresConnectionAdapter` (traduzione `?`→`%s` su `execute`/`executemany`, righe dict come promesso dalla docstring di `_connection`), `executemany` traduce anche nel backend (passava `None` e non toccava la query), `INTEGRITY_ERRORS` copre sqlite3 e psycopg, `LibraryStore(database_url=...)` esplicito, e il fixture **asserisce** `_is_postgres`. Due parity test nuovi percorrono add/replace/members/delete su Postgres reale in CI; `tests/test_postgres_adapter.py` verifica la traduzione senza server. Non provato in locale (nessun Postgres): la prova è la CI.
- **Argon2id per le password locali** (`argon2-cffi`), come la documentazione dichiarava da tempo. Gli hash SHA-256 salati esistenti restano validi e vengono riscritti al primo accesso riuscito (o da `ensure_default_admin`); utente inesistente → verifica di un hash fittizio per non rivelare il nome dal tempo di risposta. `tests/test_password_argon2.py`.
- **`/v1/...` senza rate limit**: le copie delle rotte non ereditavano `dependencies`, cioè `rate_limited`. Ora sì; test in `test_rate_limiting_applied.py`.
- **Cache di ricerca**: restituiva il riferimento interno (i chiamanti annotano i risultati sul posto → la seconda richiesta vedeva le annotazioni della prima) e non veniva invalidata da `replace_document_index` / `store_chunk_embeddings` (stesso numero di documenti, chunk diversi → citazioni vecchie fino alla scadenza). Ora copia profonda in uscita e invalidazione in entrambi. Test in `test_search_cache.py` e `test_library_store.py`.
- **Audit append sotto `FileLock`**, come users.json e api keys: due processi che scrivono insieme producevano righe intrecciate, cioè voci che non verificano.

CI resa un gate anche per ciò che finora era solo scritto:

- **E2E Playwright eseguiti davvero.** Esistevano da mesi con `test.skip(!PASSWORD)`: in CI nessuna istanza, nessuna password, sempre saltati. Ora girano dentro `compose-smoke` contro il container, dopo il caricamento del corpus demo, con trace caricate come artifact in caso di fallimento. Il primo run reale ha trovato un'asserzione invecchiata (testo di una card rimosso dalla UI) — corretta. 4/4 verdi anche in locale contro l'app nativa.
- **gitleaks** sull'intera history (job `secrets`, bloccante per il deploy) e **Trivy** sull'immagine appena costruita (advisory, come pip-audit e per la stessa ragione).

**Coda di indicizzazione locale** (`core/ingestion_worker.py`), senza broker: i job erano già persistiti e reclamati atomicamente, mancava la politica attorno. Ora: concorrenza limitata (`ERMES_INGESTION_WORKERS`, default 2 — prima cento upload erano cento parser in parallelo), retry con attesa per le sole cause transitorie (`ERMES_INGESTION_MAX_ATTEMPTS`, `ERMES_INGESTION_RETRY_SECONDS`; un documento illeggibile non viene riprovato), colonna `attempts` in `ingestion_jobs` (migrazione SQLite e Postgres), e recupero all'avvio dei job lasciati in `processing` da un crash — `recover_stale_ingestion_jobs` esisteva con "Startup calls this" nella docstring e non era chiamata da nessuno. Il contratto dello store (claim/finish/requeue) è quello che un worker separato userebbe. 5 test in `tests/test_ingestion_worker.py` (retry, no-retry, tetto tentativi, concorrenza, recupero).

Frontend:

- **Lint riattivato e in CI.** `npm run lint` esisteva ma non girava in CI e falliva con 2 errori reali (`ConnectorsTab`: funzioni usate in un effect prima della dichiarazione). `no-explicit-any` e `no-unused-vars` erano spente: i 23 `any` erano tutti `catch (err: any)` per leggere `.message` — sostituiti da `lib/errors.ts::errorMessage(unknown)`; le 8 variabili inutilizzate erano `catch (e)` vuoti. Ora entrambe le regole sono attive (nei test `any` resta lecito per i mock) e il lint è bloccante in CI.
- **Code splitting**: ogni tab è un chunk caricato alla prima visita (`React.lazy` + `Suspense`). Bundle iniziale da 301 KB a 187 KB.
- `window.open` con `noopener,noreferrer` sull'export biblioteca.
- **Primi test su `App`** (`src/__tests__/App.test.tsx`, 6): gate di autenticazione (login riuscito/rifiutato, `credentials: include`), parsing dello stream SSE con `ReadableStream` costruito a mano e spezzato a metà evento (status → citations → answer → done, stato ripulito a fine stream), cronologia limitata alle ultime tre domande dell'utente senza risposte, `Stop` che aborta la richiesta, errore HTTP che lascia un messaggio leggibile. Fino a oggi `App` aveva zero test e gli E2E che avrebbero coperto lo stesso percorso si auto-saltavano.

- **Motivo del feedback negativo → Knowledge Gaps.** Il pollice giù in chat apre quattro motivi (informazione mancante, fonte non pertinente, risposta poco chiara, altro); il motivo viaggia come `comment` del feedback, `get_knowledge_gaps` lo aggrega per domanda (deduplicato, vuoti ignorati) e il cruscotto lo mostra come chip accanto alla domanda. Test: backend (aggregazione e caso senza motivo), `ChatArea` (menu → POST con `comment`), e l'asserzione sul modal citazione aggiornata al nuovo testo "Copia estratto".

- **SSO nel browser, davvero** (`frontend/src/lib/oidc.ts`). Il bottone "Accedi con SSO" mostrava una notifica e si fermava: il backend verificava già firma, `iss` e `aud` dell'`id_token`, ma nessuno glielo consegnava. Ora: Authorization Code + PKCE (client pubblico, niente secret nel browser), discovery da `issuer`, `state` e `nonce` verificati prima di passare il token a `/api/auth/oidc/session`, codice rimosso dall'URL. 8 test unitari senza provider + 2 su `App` (avvio del flusso, ritorno dal provider senza mostrare il form).
- **Logout** (`Esci` nella sidebar): l'endpoint esisteva, la UI no. Chiude la sessione server, azzera lo stato client, aborta una risposta in corso.

- **Conferme nello stile dell'app** (`ui/ConfirmDialog.tsx`, `useConfirm()`): i sei `window.confirm` nativi (elimina documento/biblioteca/sorgente, revoca accesso, rimuovi sinonimo, attiva provider cloud) diventano un dialogo con titolo, spiegazione delle conseguenze, azione pericolosa evidenziata, Esc/click fuori per annullare, fuoco sul bottone di conferma. Senza provider (componente in isolamento) ripiega su `window.confirm`, così i test esistenti che lo stubbano restano validi. 4 test.

Sei residui minori della stessa revisione, verificati e chiusi (`tests/test_review_residuals.py`):

- `AVVIA_DOCKER.bat` apriva `:8000`; l'app è su `:8502`.
- `restore_document_version` salvava lo `storage_path` assoluto della macchina: un backup ripristinato altrove perdeva l'originale. Ora relativo, come ogni upload.
- La modalità `approved_openrouter` mandava a OpenRouter `ERMES_DEFAULT_MODEL_ID` così com'era — un nome Ollama. Ora `ERMES_OPENROUTER_MODEL` esplicito, altrimenti la mappatura già presente in `llm_bridge`.
- **Connessione Postgres condivisa fra thread senza lock**: psycopg non è thread-safe, `LibraryStore` serializzava solo le scritture, uvicorn serve le rotte sincrone da un pool. Lock per backend che serializza ogni accesso.
- I segreti webhook (`ERMES_TEAMS_WEBHOOK_SECRET`, Slack, Telegram) impostati al segnaposto `CHANGE_ME` sono ora un errore fatale di configurazione, come già per password admin e chiave audit.
- `msClientSecret` azzerato nello stato React dopo una sincronizzazione riuscita.

Terza tornata della stessa revisione (21 settembre), `tests/test_review_round_3.py` + 1 test frontend:

- **Regole PII custom con controllo anti-ReDoS**: `re` non ha timeout, quindi un pattern come `(a+)+` salvato da un amministratore diventava un DoS di CPU su ogni documento e risposta. Ora al salvataggio si rifiutano gruppi quantificati con contenuto quantificato o alternato (riduzione dei gruppi dall'interno verso l'esterno, così l'annidamento non conta); i pattern reali (IBAN, telefono, CF) passano. `POST /api/pii/test` è solo admin e con limite di frequenza — era per qualunque autenticato, senza limite.
- **XML**: il controllo su `<!DOCTYPE`/`<!ENTITY` guardava solo i primi 4096 byte del part OOXML; 4097 byte di commento lo aggiravano. Ora scansiona l'intero buffer.
- **Login fallito senza scrittura su disco**: `ensure_default_admin` veniva richiamata a ogni password sbagliata (una scrittura di `users.json` sotto lock per tentativo). Ora solo se il file non esiste ancora.
- **Rate limit** su backup create/restore, creazione account/utenti/rotazione chiave, sinonimi, test/detect/fetch-models dei provider, export ed erase GDPR.
- **Translator Postgres**: `?` dentro un letterale SQL non è più un segnaposto e `??` diventa l'operatore JSONB `?`. Nessuna query lo usava ancora: corretto prima che una lo faccia.
- `striprtf` dichiarata e pinnata (il fallback silenzioso mascherava l'assenza); `lark` rimosso (nessun import nel prodotto). SBOM e notices rigenerati.
- Frontend: un solo timer per le notifiche (due notifiche ravvicinate: la prima chiudeva la seconda); il feedback ottimistico viene annullato se il server rifiuta.
- `DESCRIZIONE_PROGETTO.md` non dichiara più "88+ Pytest": rimanda a `pytest --collect-only`.

**Potatura del repository pubblico** (ramo `chore/prune-public-repo`):

- `docs/` da 22 a 11 file: fuori tesina, slide, catalogo asset e i suoi screenshot da 2 MB, `notebooklm/`, registro sessioni, roadmap per fasi, piano/strategia interni, script di generazione pptx/pdf, cartella `archive/`. La cronologia Git conserva tutto; copia locale in `../ProgettoRAG_archive`. Indice documentazione del README riscritto come ordine di lettura.
- **Motore storico WinSarp rimosso** (`legacy_winsarp/`, 182 file, `requirements-legacy.txt`, extra `[legacy]`, flag `ERMES_ENABLE_LEGACY_WINSARP` e `ERMES_ENABLE_FORMULA_GENERATION`, rami in `api/__init__`, `health`, `models`, proprietà `WINSARP_*` del config, esclusioni mypy/ruff/pytest, tab `kb`/`providers`/`admin-import` mai renderizzate). Il ramo dietro la flag importava cinque router che non esistevano più in `api/`: accenderlo avrebbe fatto crashare l'avvio. `tests/test_legacy_packages_stay_out.py` continua a bloccare il rientro di LlamaIndex/ChromaDB/ollama nel prodotto (150 pacchetti contro 56). `/health` mantiene `modules_available` e `chroma_ok` per compatibilità dei client.

Verificato e **non** corretto perché il claim non regge: lo streaming SSE non "sovrascrive i chunk" — il server manda un solo evento `answer` con la risposta completa (`api/libraries.py`), lo stream è di stati; `striprtf` assente da `requirements.txt` ha un fallback esplicito in `core/document_parser.py`. Rimandati (richiedono più di un giorno): adapter Postgres per le ~25 query via `_connection()` con `?` (oggi rotte su PG, confermato), migrazione ad Argon2, backup cifrati.

## 2026-09-12 — v2.2.4: Gestione UI Glossario Dinamico e UX Citazioni Avanzate

- **Pannello UI Glossario & Sinonimi Dinamici**: in [`frontend/src/components/settings/SynonymsSettingsPanel.tsx`](frontend/src/components/settings/SynonymsSettingsPanel.tsx) e integrato in [`SettingsTab.tsx`](frontend/src/components/settings/SettingsTab.tsx), introdotta la gestione visiva completa del glossario aziendale: conteggio metriche, visualizzazione a chip dei sinonimi personalizzati, modulo per l'inserimento di nuovi acronimi/espansioni per amministratori ed editor, eliminazione rapida con conferma e sezione collassabile per esplorare i termini predefiniti di sistema.
- **UX Dettaglio Citazione Avanzata**: in [`ChatArea.tsx`](frontend/src/components/chat/ChatArea.tsx), arricchito il modal di consultazione delle evidenze con:
  - Chiusura rapida tramite tasto `Escape` e click all'esterno dell'overlay;
  - Pulsante dedicato "Copia citazione" con feedback visivo (`Copiato!` con spunta verde);
  - Area di lettura ingrandita e scrollabile per estratti lunghi con backdrop blur.
- **Suite di Test Frontend Estesa**: aggiunti test unitari in `SynonymsSettingsPanel.test.tsx` e `ChatArea.test.tsx`, portando la suite frontend a 68/68 test Vitest superati e bundle Vite generato in meno di 2 secondi.

## 2026-09-12 — v2.2.3: Glossario Aziendale Dinamico e Sinonimi Personalizzati

- **Glossario Dinamico & Query Expansion Personalizzata**: `core/query_expander.py` è stato potenziato per supportare dizionari personalizzati persistiti su file JSON (`config/synonyms.json`, configurabile tramite `ERMES_SYNONYMS_FILE`). I sinonimi personalizzati dell'organizzazione/biblioteca vengono uniti a quelli base con priorità e deduplicazione automatica, consentendo di comprendere all'istante acronimi e terminologie proprietarie o gergali (es. *TFR, CCNL, DDT, CIG, CUP, GDPR, DVR, smart working*).
- **Matching a frasi multi-parola e Ordinamento per Lunghezza**: la pipeline di espansione valuta i termini ordinandoli per lunghezza decrescente, garantendo che le locuzioni composte (es. "lavoro agile", "conto corrente", "documento di trasporto") vengano espanse correttamente prima dei singoli termini che le compongono.
- **Concorrenza multi-processo atomica & Cache su mtime**: la lettura e scrittura del glossario aziendale sono protette da `FileLock` con percorsi canonici e scrittura atomica (tempfile + replace). Il caricamento sfrutta una cache in memoria invalidata automaticamente solo in caso di modifica del timestamp `mtime` su disco, garantendo zero overhead in fase di query.
- **API REST Amministrativa Protetta (`/api/synonyms`)**: aggiunto il router `api/synonyms.py` con endpoint `GET /api/synonyms` (lettura per utenti autenticati), `POST /api/synonyms` (creazione/aggiornamento per ruoli `editor` e `admin`) e `DELETE /api/synonyms/{term}` con validazione rigorosa e audit logging tracciato nel log di sicurezza.
- **Suite di Test Dedicata**: aggiunti test completi in `tests/test_query_expander.py` e `tests/test_synonyms_api.py` a copertura di tutte le operazioni CRUD, persistenza, lock concorrente e controlli di ruolo RBAC.

## 2026-09-12 — v2.2.2: Esportazione Chat in Markdown e Filtri Documenti Avanzati

- **Esportazione conversazioni in Markdown**: in `ChatArea.tsx` aggiunto il pulsante "Esporta .md" che genera e scarica istantaneamente l'intera cronologia della conversazione con intestazione della biblioteca, data/ora, domande, risposte formattate e citazioni/passaggi verificati.
- **Pulsante Nuova Chat**: aggiunta l'azione rapida "Nuova chat" che consente all'utente di azzerare la cronologia della sessione attiva e avviare una nuova consultazione senza dover ricaricare la pagina web.
- **Filtri avanzati documenti per formato e nome**: in `DocumentsTab.tsx` aggiunta una toolbar di filtraggio rapido per estensione (`Tutti`, `PDF`, `DOCX`, `PPTX`, `XLSX`, `TXT`, `MD`) e campo di ricerca istantaneo per nome file, facilitando l'esplorazione e la gestione di biblioteche con decine o centinaia di documenti.

## 2026-09-12 — v2.2.1: Robustezza concorrenza governance e UX Copia Rapida

- **Locking multi-processo e container-safety in Governance**: `core/governance.py` ora utilizza un gestore `_get_file_lock` con caching singleton per percorso canonico, garantendo rientranza per-thread e mutua esclusione atomica fra più worker (es. `uvicorn --workers N`). Il lock di `api_keys.json` è stato spostato dalla directory sorgente `core/` alla directory dati scrivibile `cfg.SECURITY_DIR`, eliminando errori in container con filesystem root in sola lettura (`read-only rootfs`). Esteso il FileLock a `users.json` e `oidc_group_mappings.json`.
- **UX Copia Risposta negli appunti**: in `ChatArea.tsx` aggiunto il pulsante "Copia" accanto ai controlli di feedback delle risposte dell'assistente, con feedback visivo temporaneo ("Copiato!" con icona di spunta verde) per esportare agilmente le risposte documentate verso ticket, email e documentazione.
- **Test suite di concorrenza**: aggiunti test in `tests/test_governance.py` per verificare rientranza e persistenza dei lock.

## 2026-09-12 — v2.2.0: Streaming SSE end-to-end, verifier parallelo e ottimizzazioni di latenza

- **Streaming SSE end-to-end**: aggiunto l'endpoint `POST /api/libraries/{id}/ask/stream` basato su Server-Sent Events (`text/event-stream`). L'interfaccia React consuma lo stream e mostra in tempo reale le fasi intermedie ("Ricerca evidenze nei documenti…", "Verifica passaggi con il modello…", "Composizione della risposta…") prima di far comparire subito le citazioni e il testo, eliminando la percezione di attesa statica.
- **Verifica evidenze concorrente**: `core/evidence_verifier.py` valuta i passaggi candidati in parallelo tramite `ThreadPoolExecutor`, abbattendo i tempi del 60-70% quando ci sono più citazioni candidate pur mantenendo la compatibilità fail-open, l'ordine di pertinenza, la quarantena e i filtri PII.
- **Connection pooling HTTP**: `core/evidence_assistant.py` e `core/evidence_verifier.py` riutilizzano un client `httpx.Client` thread-safe con pooling delle connessioni per chiamate Ollama e OpenRouter, riducendo l'overhead di hand-shake TCP ripetuto.
- **Repository Hygiene & Allineamento**: aggiornato `docker-compose.yml` rimuovendo commenti obsoleti e documentando le integrazioni webhook chat native (Slack/Teams/Telegram); organizzati gli script di rete Windows sotto `scripts/windows/` e spostato `crea_config.ps1` legacy in `legacy_winsarp/scripts/`.
- **Frontend polish**: risolto il warning di input controllato React nel test Vitest di `Input.tsx`; la suite frontend passa a 64 test con zero warning.

## 2026-09-07 — v2.1.0: RAG più preciso, multi-backend, sicurezza SSO e osservabilità

- **Config modulare**: `config.py` monolite diviso nel package `config/` (server, security, storage, integrations, rag) con parità completa degli attributi verificata via confronto automatico. Durante la migrazione trovate e corrette tre regressioni silenziose, la più grave: **il `.env` non veniva più caricato** (in produzione si sarebbe perso `ADMIN_PASSWORD` e i segreti Slack/Teams/Telegram senza accorgersene).
- **Reranker neurale (cross-encoder)**: `ms-marco-MiniLM-L-6-v2` valuta (query, passaggio) insieme; blend 60/40 col reranker lessicale esistente, lazy-load thread-safe e fallback trasparente se `sentence-transformers` non è installato (`pip install .[neural]`). Discriminazione reale misurata: 0.999 sull'estratto pertinente, 0.0 su quello fuori tema.
- **Parser PowerPoint**: `.pptx` supportato con parsing OOXML diretto (zero nuove dipendenze, stessi guard di sicurezza del parser xlsx: DTD rifiutati, limiti zip). Ogni slide diventa un'unità citabile con locator "Slide N". Whitelist dei connettori cartella/NAS allineata agli upload (ora anche `.md/.xlsx/.pptx/.csv/.rtf`), con test end-to-end di un xlsx importato da cartella fino a "ready".
- **OIDC → ACL**: i gruppi SSO possono concedere ruoli viewer/editor sulle biblioteche via mapping amministrabile (`/api/admin/oidc/group-mappings`, con audit log). La membership diretta vince sempre sui gruppi; i gruppi non possono mai dare admin. Un utente vede anche le biblioteche raggiungibili solo via gruppo (scoperta SSO).
- **Fix di sicurezza nella cache di ricerca**: la cache era condivisa per `(library_id, query)` a prescindere dall'utente — con ACL attive chi vedeva di più poteva "servire" risultati a chi vede di meno. Ora lo scope è per utente.
- **Dual-backend SQLite/PostgreSQL**: `ERMES_DATABASE_URL` commuta il backend (psycopg 3, jsonb per gli embedding, tsvector per il full-text, `FOR UPDATE SKIP LOCKED` sui job). SQLite resta il default: i deploy esistenti non cambiano nulla. Piano di migrazione completo in [docs/POSTGRES_MIGRATION_PLAN.md](docs/POSTGRES_MIGRATION_PLAN.md), parità verificata con test live (auto-skip senza DB).
- **Monitoring Prometheus**: metriche native (latenze, domande RAG, modalità rerank, esiti ingestion) su `/metrics`, che ora **richiede autenticazione** — prima era pubblico ed esponeva percorsi, errori e latenze.
- **Load testing**: scenario Locust (search/listing/upload con utenti auto-registrati) e benchmark pytest: ricerca ~70ms, 14.5 q/s single-thread, 28 q/s concorrenti con 0 errori, ~800 chunk/s in insert.
- **UX**: wizard di onboarding al primo accesso; card connettore Microsoft 365 (SharePoint/OneDrive) con test connessione e sync; barra di stato del Folder Watcher con sync globale. Fix: il selettore "Biblioteca di destinazione" era sempre vuoto (leggiva `data.libraries` invece di `data.items`).
- **Gate di qualità riportato a zero**: 169 violazioni ruff → 0. Nel passaggio trovati due bug reali: il locustfile era sintatticamente rotto (mai visto da pytest) e `core/governance.py` conteneva un blocco OIDC duplicato (la seconda definizione oscurava la prima; rimosso il dead code).

## 2026-09-03 — Integrazioni Enterprise & Agenti AI

- **Connettore Cartelle NAS / Locali (`LocalFolderConnector`)**: implementata la scansione ed ingestion automatica da percorsi locali e mount di rete SMB/NFS (`core/connectors/local_folder.py`), con dispatching dinamico su `POST /api/connectors/test` e `POST /api/connectors/sync`.
- **Server MCP (Model Context Protocol)**: esposta l'interfaccia MCP nativa (`api/mcp_server.py`) su `/api/mcp/rpc` (JSON-RPC 2.0) e `/api/mcp/tools` (REST), consentendo a Claude Desktop, Cursor, Antigravity e LangChain di interrogare Ermes in modalità evidence-first.
- **Gateway Webhook per Automazioni (n8n / Zapier / Make)**: implementati gli endpoint `/api/integrations/automation/ask` e `/api/integrations/automation/ingest` in `api/webhook_gateway.py` con autenticazione via API Key.
- **Adattatore Telegram Bot Webhook**: aggiunto l'endpoint `/api/integrations/telegram` in `api/chat_webhooks.py` con verifica del token segreto `X-Telegram-Bot-Api-Secret-Token` per risposte RAG su Telegram.
- **Nuova Scheda UI React "Connettori & Automazioni"**: sviluppato il componente [`frontend/src/components/connectors/ConnectorsTab.tsx`](frontend/src/components/connectors/ConnectorsTab.tsx) per testare e sincronizzare cartelle NAS, avviare lo scraper web, visualizzare snippet JSON per MCP Server ed esempi per n8n.
- **Suite di Test**: 248 test backend (`pytest`) e 62 test frontend (`vitest`) superati con esito 100% positivo.

## 2026-08-20

- **Revisione sistematica del codice** ([docs/CODE_REVIEW.md](docs/CODE_REVIEW.md)): partita da tre bug nello script di avvio che si sono rivelati la stessa causa radice — il *fallimento silenzioso*, cioè un controllo che riporta successo senza aver verificato nulla. Cercata quella categoria in tutto il repository invece dei tre casi singoli.
- **Trovata e corretta una build Docker rotta per chiunque cloni il repository**: `COPY data/ ./data/` copiava una cartella non tracciata (contiene solo il database runtime). Funzionava in locale, falliva su clone pulito.
- **Rimosso `api.py` dalla root**: codice irraggiungibile, non uno shim come valutato in precedenza — in CPython il package `api/` vince sempre sul modulo omonimo. Valutazione precedente corretta agli atti nella roadmap.
- **Rimosso `openapi.json` versionato**: documentava 44 endpoint inesistenti e ne ometteva 38 reali. Il contratto vero è servito a runtime su `/openapi.json`.
- **Rimosse 1.389 righe di codice morto** in `core/` e i 25 test che lo coprivano: il 14% della suite verificava codice che il prodotto non esegue mai.
- **Corretti due gate di CI che non potevano fallire** (`mypy || true`, `bandit || true`) e le loro esclusioni verso cartelle non più esistenti.
- **Riscritta `DEVELOPER.md`**, che descriveva l'architettura WinSarp; spostati sotto `legacy_winsarp/docs/` quattro documenti WinSarp che vivevano in root e in `docs/`.
- **Corretti gli script di collegamento sul Desktop**, che non creavano alcun collegamento e puntavano a percorsi hardcoded errati.
- **Chiusa una lacuna in `.gitignore`**: la regola `*.env` matcha solo i file che *finiscono* in `.env`, quindi un `.env.test` restava tracciabile. Sostituita con `.env.*` (più `!.env.example`) e aggiunta una regola per le scansioni PDF personali.
- File tracciati in root da 37 a 18. Suite verde a ogni passo, 92 route invariate.

- **Trovato e risolto un bug reale di isolamento tra test** (`tests/test_e2e_api.py`): un `importlib.reload(config)` a tempo di collezione lasciava alcuni moduli agganciati alla config vecchia a seconda dell'ordine di raccolta dei test, causando un fallimento intermittente. Corretto mutando il singleton esistente dentro una fixture a tempo di esecuzione, con ripristino garantito. Verificato 3 volte di fila: 171 test passati, 0 falliti.
- Chiusa la lacuna di test su `core/backup_manager.py`: aggiunti test su restore (dry-run e reale), scrittura atomica, ed exclusione dei metadati, più un test di concorrenza reale su `_backup_lock`.
- Favicon collegato: esisteva già un logo brandizzato (`frontend/public/favicon.svg`) mai wireato — l'app usava un'emoji placeholder.
- **Recuperati file persi per un incidente durante la pulizia della cronologia git**: un'operazione di `git stash` + riscrittura della history + garbage collection ha temporaneamente reso irraggiungibili alcuni file non tracciati (`Ermes.ico`, `Ermes.png`, la scansione PDF personale, alcuni documenti legacy). Recuperati integralmente da un commit "orfano" rimasto nel repository prima che venisse definitivamente rimosso.
- Riorganizzati tre documenti legacy WinSarp trovati in root (`REQUIREMENTS_MATRIX.md`, `GO_LIVE_CHECKLIST.md`, `README_ENTERPRISE.md`) sotto `legacy_winsarp/`.

## 2026-08-19 — sessione principale

- **Isolamento completo di WinSarp**: l'intero motore formule legacy (core, UI Streamlit, endpoint, script, dati di valutazione, ~45 file di test) spostato sotto `legacy_winsarp/`, dietro un flag esplicito (`ENABLE_LEGACY_WINSARP`, spento di default). Nessuna cancellazione.
- **Commit del prodotto reale per la prima volta**: gran parte del backend (`api/`, moduli nuovi di `core/`) e l'intero frontend React non erano mai stati committati — messi in sicurezza dopo revisione, non alla cieca.
- **Trovati e corretti due bug che avrebbero rotto CI/Docker**: un `COPY` nel Dockerfile puntava a una cartella spostata; la CI usava un flag pytest senza la dipendenza corrispondente.
- **Scansione completa della cronologia git per segreti**: nessuna credenziale reale trovata. Trovato un documento di lavoro riservato committato dal primo commit — rimosso dall'intera cronologia (non solo cancellato), con force-push.
- **Retrieval misurato onestamente**: golden set espanso da 16 a 27 query (dirette, parafrasate, di astensione); numeri pubblicati con i limiti espliciti, non solo il caso migliore.
- **Aggiunto il recupero del documento originale in chat** (non solo dalla tab documenti), con audit log su ogni download.
- **Corpus demo con due biblioteche**, per dimostrare dal vivo l'isolamento tra biblioteche — non solo dichiararlo.
- Licenza MIT, one-pager di presentazione, guardia di regressione che blocca la CI se un endpoint viene spedito senza autenticazione.

## Prima del 2026-08-19

Vedi `git log` per la cronologia del progetto prima di questo lavoro di consolidamento (introduzione dell'HybridRetriever, upgrade modelli, framework di valutazione iniziale).
