# Guida Operativa di Distribuzione Aziendale — Ermes Knowledge

Questa guida fornisce al reparto IT, ai sistemisti e agli amministratori di sistema tutte le istruzioni necessarie per installare, configurare, proteggere e mantenere operativo **Ermes Knowledge** in ambiente aziendale.

---

## 1. Architettura e Componenti

Ermes Knowledge è una piattaforma documentale enterprise progettata secondo il paradigma **local-first** ed **evidence-first**:
- **Backend**: API REST e SSE asincrone su FastAPI / Python 3.11+.
- **Frontend**: Single Page Application reattiva in React 18 / TypeScript / Vite con TailwindCSS.
- **Motore di Ricerca Ibrido**: BM25/FTS5 (lessicale) integrato con embedding semantici e reranker neuronale/lessicale.
- **Motore di Inference (LLM)**:
  - *Default (Zero-Hardware)*: Modalità `evidence_only` (estrae solo i passaggi documentali verificati con citazioni, senza usare modelli generativi).
  - *Consigliato Locale (Massima Privacy)*: Istanza [Ollama](https://ollama.com/) on-premise con modello `qwen3.5:9b` o `qwen3.5:4b` + `embeddinggemma` (predefinito per embedding; alternativa multilingua: `bge-m3`).
  - *Cloud Approvato*: OpenRouter, Azure OpenAI, Groq (richiede consenso esplicito).
- **Persistenza**:
  - *Singolo Server / On-Premise*: SQLite WAL locale (zero-config, predefinito).
  - *Cluster Distribuito*: PostgreSQL 16+ (attivabile con `ERMES_DATABASE_URL`).

---

## 2. Requisiti di Sistema

### Requisiti Minimi (Modalità Evidence-Only o con Cloud LLM)
- **CPU**: 4 vCPU
- **RAM**: 4–8 GB RAM
- **Disco**: 20 GB SSD
- **SO**: Linux (Ubuntu 22.04+ / Debian 12 / RHEL 9) oppure Windows Server 2022+ / Windows 11.

### Requisiti Consigliati (Inference Locale con Ollama)
- **CPU**: 8 vCPU
- **RAM**: 16–32 GB RAM
- **GPU**: NVIDIA RTX (minimo 8–12 GB VRAM per `qwen3.5:4b` / 16 GB per `qwen3.5:9b`) con CUDA 12+.
- **Disco**: 50–100 GB NVMe SSD.

---

## 3. Installazione e Avvio

### Opzione A: Distribuzione con Docker & Docker Compose (Consigliata)

1. Clonare il repository o copiare il pacchetto di rilascio sul server di destinazione:
   ```bash
   git clone <URL_REPOSITORY> ermes-knowledge
   cd ermes-knowledge
   ```

2. Creare e configurare il file di ambiente:
   ```bash
   cp .env.example .env
   ```

3. Modificare `.env` impostando una password amministrativa sicura:
   ```env
   ERMES_ADMIN_PASSWORD=TuaPasswordMoltoSicura!2026
   ERMES_API_KEY=ermes_chiave_segreta_generata_random
   ```

4. Avviare i container:
   ```bash
   # Avvio standard con SQLite locale:
   docker compose up -d

   # Oppure con PostgreSQL, SeaweedFS (S3) e worker (prima impostare il .env come in
   # docs/DELIVERY_AND_OPERATIONS_PLAYBOOK.md):
   docker compose --profile enterprise up -d
   ```

5. L'interfaccia sarà raggiungibile su `http://IP_SERVER:8502`.

---

### Opzione B: Installazione Diretta su Host / Windows Server

1. Assicurarsi di avere Python 3.11+ e Node.js 18+ installati.
2. Installare le dipendenze Python:
   ```bash
   pip install -e .
   ```
3. Compilare il frontend React:
   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```
4. Verificare la configurazione:
   ```bash
   python -m config.validation
   ```
5. Avviare il server applicativo:
   ```bash
   uvicorn api:app --host 0.0.0.0 --port 8502 --workers 2
   ```

---

### Opzione C: Distribuzione Desktop Standalone Windows (Ermes.exe)

Per postazioni workstation o singoli professionisti/reparti:
1. Eseguire `Ermes-Setup.exe`: contiene Python, l'interfaccia e Tesseract (italiano e inglese), non chiede privilegi di amministratore e fa scegliere come rispondere (solo estratti, Ollama gia' installato, API pubblica). La CI lo costruisce a ogni modifica e lo prova: installazione, PDF scansionato, reinstallazione sopra, disinstallazione. **Non e' firmato digitalmente**: Windows SmartScreen puo' mostrare un avviso. Per piu' PC: `Ermes-Setup.exe /VERYSILENT`.
2. L'utente avvia l'applicazione dall'icona sul Desktop o dal menu Start. Le credenziali del primo accesso sono in `LOCAL_LOGIN.txt`, nella cartella di installazione (`%LOCALAPPDATA%\Programs\Ermes`).
   Per cambiare come risponde Ermes (solo estratti, Ollama, API pubblica): menu Start, "Cambia come risponde Ermes", poi riavviarlo.
   Fuori dal profilo dell'utente (per esempio `C:\Ermes`) l'installer toglie agli altri utenti del computer l'accesso alla cartella.
   La disinstallazione chiede se cancellare documenti, utenti e backup; se non si risponde, restano.
3. L'eseguibile gestisce l'intero ciclo di vita in background (motore AI locale e API di retrieval) e apre l'interfaccia in una finestra propria (Edge o Chrome in modalita' app, senza barra degli indirizzi) e un'icona vicino all'orologio; non mostra finestre di terminale.
4. **Per chiudere basta la X della finestra**: si spengono anche il motore e Ollama, se l'ha avviato Ermes (un Ollama gia' acceso prima resta acceso). Lo stesso fa "Esci da Ermes" dall'icona vicino all'orologio. Fa eccezione il PC che serve i colleghi (sotto): li' la X chiude solo la finestra e Ermes lo dice. Prima di chiudere, aspettare la fine dei caricamenti e delle sincronizzazioni in corso.

#### Usarlo anche dagli altri PC dell'ufficio

Appena installato, Ermes risponde solo sul PC dove si trova. Per farlo usare ai colleghi, senza un server con Docker:

1. Su quel PC: menu Start, "Ermes sugli altri PC dell'ufficio", rispondere `s`. Windows chiede il permesso di un amministratore per aprire il firewall. Poi chiudere Ermes dall'icona vicino all'orologio e riaprirlo.
2. Dare ai colleghi la cartella `per-i-colleghi` (in quella di installazione). Ognuno apre una volta "Collega questo PC a Ermes.bat" e confronta l'identificazione mostrata da Windows con quella comunicata a voce. Senza questo passaggio Ermes si apre lo stesso, ma il browser mostra un avviso.
3. Creare gli accessi da "Accessi e chiavi API": il link per scegliere la password contiene gia' l'indirizzo giusto.

Che cosa si apre: solo `https://<nome del PC>:8543`, cifrato, sulle reti che Windows considera private o di dominio e solo dalla stessa sottorete. L'indirizzo locale `http://127.0.0.1:8502` resta chiuso agli altri. Si entra soltanto con nome utente e password; con una password dell'amministratore debole l'attivazione si rifiuta. Il certificato vale solo per quel PC e non puo' firmarne altri; la chiave privata resta in `security\rete`. Dura 825 giorni: dopo si riattiva la funzione e si ridistribuisce la cartella.

Per spegnerlo: la stessa voce del menu Start. Farlo anche prima di disinstallare, cosi' si toglie la regola del firewall. Se il firewall lo gestisce l'IT: `python\python.exe scripts\rete_ufficio.py --attiva --senza-firewall`.

Limiti: il PC deve restare acceso, non sospeso e con Ermes aperto; da altre sedi o sottoreti serve una regola dell'IT; se il PC cambia nome i colleghi vanno ricollegati. Per molte persone, o se Ermes deve rispondere sempre, resta consigliato un server (opzione A).

---

## 4. Configurazione della Sicurezza e Conformità GDPR

### Autenticazione & Ruoli (RBAC)
- **admin**: Accesso completo a gestione utenti, chiavi API, impostazioni DLP, provider LLM e backup.
- **editor**: Creazione biblioteche, caricamento/eliminazione documenti, gestione glossario.
- **viewer**: Sola consultazione e ricerca documentale sulle biblioteche assegnate.

### Protezione Dati Personali (DLP & Filtri PII)
In `.env` è possibile abilitare il mascheramento preventivo dei dati sensibili prima di qualsiasi elaborazione:
```env
ERMES_PII_FILTER_ENABLED=1
ERMES_DLP_AUDIT_ENABLED=1
```
Il modulo maschera in tempo reale:
- Codici Fiscali italiani
- Numeri di carta di credito (con validazione algoritmo di Luhn)
- Codici IBAN
- Token JWT e API Key
- Indirizzi email e numeri di telefono

### Autenticazione Centralizzata SSO / OIDC (Microsoft Entra ID / Azure AD)
Per consentire l'accesso aziendale con credenziali Microsoft 365:
```env
ERMES_OIDC_ENABLED=1
ERMES_OIDC_ISSUER=https://login.microsoftonline.com/<TENANT_ID>/v2.0
ERMES_OIDC_CLIENT_ID=<CLIENT_ID_APP>
ERMES_OIDC_CLIENT_SECRET=<CLIENT_SECRET>
ERMES_OIDC_AUDIENCE=<CLIENT_ID_APP>
```
I gruppi di sicurezza Azure AD possono essere mappati direttamente su ruoli e biblioteche tramite il pannello amministrativo.

---

## 5. Gestione del Glossario Aziendale & Sinonimi

Per far comprendere a Ermes la terminologia interna (sigle, acronimi, gergo contrattuale come *DDT, TFR, CCNL, WFH, DVR*):
1. Accedere a **Impostazioni Sistema** > **Glossario Aziendale & Sinonimi Dinamici**.
2. Inserire il termine e le sue espansioni equivalenti (es. `DDT` -> `documento di trasporto, bolla di consegna`).
3. Il motore espanderà automaticamente le query degli utenti durante la ricerca, massimizzando il ritrovamento dei documenti.
4. Il file è persistito in `config/synonyms.json` (personalizzabile con `ERMES_SYNONYMS_FILE`).

---

## 6. Connessione a Cartelle di Rete (NAS / SMB / SharePoint)

1. **Cartelle Condivise di Rete**:
   - Nel tab **Connettori**, inserire il percorso UNC o il mount locale (es. `\\nas-server\procedure_aziendali` o `/mnt/nas/procedure`).
   - Il daemon **Folder Watcher** integrato esegue periodicamente la scansione rilevando nuovi file o revisioni aggiornate in background.
   - **Chi vede cosa.** Il **connettore cartelle** (tab Connettori) legge i permessi NTFS di ogni file: un documento che sulla condivisione possono leggere solo alcune persone resta visibile in Ermes solo a loro (se esiste un utente Ermes con lo stesso nome) e agli amministratori. Un file leggibile da tutti (Everyone, Domain Users e simili) segue le regole della biblioteca.
   - **Se i permessi non si leggono, il documento resta chiuso**: visibile solo al proprietario della biblioteca e agli amministratori. Succede se Ermes non gira su Windows (per esempio in Docker su Linux), oppure se l'account di Ermes non puo' leggere i permessi. La prova di connessione del connettore lo segnala. Per tornare alle sole regole della biblioteca, impostare `inherit_permissions: false` nella configurazione del connettore.
   - **Gruppi.** Un permesso dato a un gruppo Windows (es. `AZIENDA\Contabilita`) vale solo se in Ermes esiste un utente con lo stesso nome: i gruppi non vengono espansi nei loro membri. Conviene dare i permessi alle persone, o verificare chi vede cosa dopo la prima sincronizzazione.
   - Le stesse regole valgono per le cartelle registrate come **fonti** con la scansione automatica (Folder Watcher). Per spegnerle: `ERMES_FOLDER_SOURCES_INHERIT_PERMISSIONS=0` nel file `.env`.
   - **File cancellati o rinominati.** Un file tolto dalla cartella sparisce anche da Ermes alla sincronizzazione o scansione successiva, sia per il connettore sia per le fonti; un file rinominato resta solo con il nome nuovo. Se la cartella non e' raggiungibile, o l'elenco si interrompe, Ermes non toglie niente. I documenti caricati a mano non vengono mai tolti. I documenti importati prima del 28 novembre 2026 non sono collegati al loro file: se spariscono dalla cartella vanno tolti a mano.
   - **Da sapere:** un file che diventa leggibile da tutti dopo essere stato riservato resta riservato in Ermes finche' un amministratore non toglie la restrizione dal menu del documento. Nel dubbio Ermes chiude, non apre.
2. **Microsoft SharePoint / OneDrive**:
   - Nella pagina **Collegamenti esterni** inserire Tenant ID, Client ID, Client Secret e **Drive ID** (l'identificativo della raccolta documenti, obbligatorio). L'applicazione registrata in Microsoft Entra deve poter leggere quel drive.
   - **Cartella**: con un percorso (es. `/Personale`) si importano solo quella cartella e le sue sottocartelle; con `/` tutto il drive.
   - Ogni file porta con se' chi lo puo' vedere su SharePoint, come per le cartelle di rete. Un file cancellato li' sparisce da Ermes alla sincronizzazione successiva.
3. **Google Drive** (solo tramite API): si importano anche i documenti creati in Google (Documenti, Fogli e Presentazioni, convertiti in Word, Excel e PowerPoint; Google limita questa conversione a 10 MB per file). Il token di accesso va fornito da chi collega e scade: per ora non e' adatto a una sincronizzazione automatica.
4. **Cosa succede se qualcosa va storto.**
   - Se il servizio risponde "troppe richieste", Ermes attende quanto gli viene chiesto e riprova.
   - I file non importati vengono elencati con il motivo; gli altri proseguono. Una sincronizzazione automatica con dei file mancanti risulta `partial`, non `success`.
   - Una sincronizzazione interrotta riprende da dov'era: i file gia' importati e non cambiati non si riscaricano, ma i loro permessi si rileggono sempre. Nelle cartelle di rete un file si considera non cambiato se data di modifica e dimensione sono le stesse.

---

## 7. Backup, Disaster Recovery e Monitoraggio

### Backup Automatico
Il sistema include uno scheduler di backup automatico configurato in `.env`:
```env
ERMES_BACKUP_ENABLED=1
ERMES_BACKUP_INTERVAL_HOURS=24
```
Gli archivi (`.tar.gz`, **non cifrati**) vengono salvati in `backups/` o in `ERMES_BACKUP_DIR` e contengono il database (SQLite o PostgreSQL), i file su disco locale, le impostazioni, gli utenti e la chiave di firma dell'audit. Vanno protetti e copiati su un'altra macchina. Non contengono `.env`, la chiave di cifratura e gli originali su S3.

### Monitoraggio Prometheus
Ermes espone metriche native per Prometheus su `/metrics`:
- Latenza di ricerca e recupero passaggi (`ermes_rag_retrieval_seconds`).
- Numero di query e tasso di astensione (`ermes_rag_questions_total`).
- Frequenza richieste HTTP e codici di stato (`http_requests_total`).
```env
ERMES_METRICS_TOKEN=tuo_token_segreto_prometheus
```

---

## 8. Checklist di Collaudo Finale prima del Go-Live

- [ ] `.env` configurato con password non di default (`CHANGE_ME` rimosso).
- [ ] Test di configurazione superato (`python -m config.validation`).
- [ ] Almeno una biblioteca tematica creata e popolata con documenti aziendali.
- [ ] Eseguita una query di test verificando la presenza delle citazioni e l'assenza di allucinazioni.
- [ ] Testata l'astensione (domanda fuori contesto: l'assistente deve dichiarare l'assenza di evidenza).
- [ ] Account utenti/editor configurati o SSO OIDC abilitato.
- [ ] Backup schedulato e verificato copiandolo su un'altra macchina e provando un ripristino.
