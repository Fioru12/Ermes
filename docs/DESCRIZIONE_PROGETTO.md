# Ermes Knowledge — descrizione del progetto

Ermes risponde alle domande sui documenti di un'azienda, mostra da quale documento viene la risposta e, quando la verifica è attiva, dichiara di non sapere se i documenti non bastano. Gira sul computer o sul server dell'azienda.

- Repository: <https://github.com/Fioru12/Ermes>
- Versioni e novità: [CHANGELOG.md](../CHANGELOG.md)
- Licenza: PolyForm Noncommercial 1.0.0. Il codice è leggibile; l'uso in azienda richiede un accordo scritto con l'autore.

> Riscritto il 1 gennaio 2027. La versione precedente nominava librerie mai usate dal prodotto, una fusione dei risultati tolta dal codice e risposte "prive di allucinazioni", che nessuno può promettere.

## Il problema

Regolamenti, procedure, contratti ed email stanno in cartelle diverse e in più versioni. Trovare la regola giusta richiede tempo, e un assistente generico può rispondere con sicurezza anche quando sbaglia, senza dire da dove viene la risposta.

## Cinque regole

1. **Locale prima di tutto.** Una chiave API da sola non accende il cloud: serve un consenso esplicito, biblioteca per biblioteca.
2. **Prima la prova, poi la risposta.** Ogni risposta rimanda a documento, versione e sezione.
3. **Biblioteche separate.** La ricerca avviene solo nella biblioteca scelta e solo sui documenti che la persona può leggere.
4. **I documenti sono dati, non ordini.** Un testo che contiene istruzioni per l'assistente viene messo in quarantena quando è riconosciuto.
5. **Gli originali restano disponibili.** La citazione apre il documento, nei PDF alla pagina giusta.

## Come nasce una risposta

1. **Lettura.** PDF (con OCR per le scansioni), DOCX, XLSX, PPTX, CSV, RTF, TXT, Markdown, email `.eml` e `.msg`. Ogni passaggio conserva pagina, sezione o cella.
2. **Ricerca.** Per parole, con i sinonimi decisi dall'azienda. Facoltativa: anche per significato, con un modello locale.
3. **Verifica** (facoltativa). Un modello controlla se ogni passaggio risponde davvero alla domanda; quelli che non rispondono vengono scartati. Se non ne resta nessuno, Ermes lo dice.
4. **Risposta.** Senza modelli, Ermes mostra la frase più pertinente e i passaggi. Con un modello, la scrive citando i passaggi; se le citazioni non tornano, mostra i passaggi.

## Che cosa è acceso appena installato

Solo la ricerca per parole, senza modelli: funziona su qualsiasi PC, ma **si astiene poco**. Sulle 178 domande di prova rifiuta correttamente 8 domande senza risposta su 46. Con "Qualità migliore" (ricerca per significato e verifica, modello da scaricare, almeno 16 GB di memoria) sono 41 su 46. Tutte le misure, anche quelle sfavorevoli, sono in [RETRIEVAL_EVALUATION.md](RETRIEVAL_EVALUATION.md).

Il riordino neurale dei risultati esiste ma è spento, perché nelle misure peggiorava.

## Per l'azienda

- **Accessi.** Ruoli `admin`, `editor` e `viewer`; biblioteche private o condivise; permessi sul singolo documento; accesso unico (OIDC) e sincronizzazione dei gruppi (SCIM).
- **Fonti.** Cartelle di rete con i loro permessi Windows, siti web, Microsoft 365, Google Drive, Confluence, archivi S3 e WebDAV. I collegamenti cloud sono provati con risposte simulate, non ancora con l'account di un'azienda vera.
- **Dati personali.** Codici fiscali, IBAN, carte e altri dati riconosciuti vengono mascherati prima di raggiungere un modello. Esportazione e cancellazione dei dati di una persona.
- **Registro.** Ogni operazione è firmata e concatenata alla precedente: una modifica si vede.
- **Integrazioni.** API REST, endpoint compatibile OpenAI, MCP, Slack, Teams e Telegram.

## Come si installa

| Situazione | Strada |
|---|---|
| Una persona o un piccolo ufficio, su Windows | `Ermes-Setup.exe`, senza altri programmi; gli altri PC dell'ufficio si collegano con una voce del menu Start |
| Molte persone, o deve rispondere sempre | Server con Docker, anche con PostgreSQL |

Istruzioni: [GUIDA_OPERATIVA_AZIENDA.md](GUIDA_OPERATIVA_AZIENDA.md).

## Com'è fatto

Un solo servizio FastAPI (Python 3.11) che serve anche l'interfaccia React e TypeScript. I dati stanno in SQLite oppure in PostgreSQL con pgvector, i file originali su disco o su S3. I modelli locali passano da Ollama; quelli cloud sono facoltativi. Lo schema è nel [README](../README.md#architecture).

Ogni modifica passa in CI dai test del backend e dell'interfaccia, dalle prove nel browser, da PostgreSQL vero e dall'installazione su Windows.

## Limiti da conoscere

- Nessuna azienda lo usa ancora: documenti e domande delle misure sono scritti da noi.
- Un modello può sbagliare anche citando il documento giusto: la fonte va aperta quando la risposta conta.
- L'installatore non ha la firma digitale: Windows può mostrare un avviso.
- Nessuna certificazione e nessun controllo di sicurezza esterno. I rischi noti sono in [THREAT_MODEL.md](THREAT_MODEL.md).
- L'interfaccia è solo in italiano.
