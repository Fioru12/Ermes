# Ermes Knowledge in una pagina

## Il problema

Le regole di un'azienda sono sparse fra cartelle, versioni ed email. Un assistente generico risponde con sicurezza anche quando sbaglia, e non c'è modo di controllare.

## L'idea

Una risposta vale quanto il documento che la sostiene. Ermes cerca solo nei documenti che la persona può leggere, mostra la fonte e, con la verifica attiva, dice "non lo so" quando la fonte non c'è. Tutto può restare sul computer dell'azienda.

## Misurato, non dichiarato

178 domande su documenti inventati di una piccola azienda manifatturiera:

| | Appena installato, senza modelli | "Qualità migliore" (`qwen3.5:9b`) |
|---|---:|---:|
| Domande dirette, passaggio giusto | 61 su 64 | 64 su 64 |
| Domande a parole proprie, passaggio giusto | 40 su 68 | 47 su 68 |
| Domande senza risposta, rifiutate | 8 su 46 | 41 su 46 |

Domande, documenti e comandi per rifare le misure sono nel repository: [RETRIEVAL_EVALUATION.md](RETRIEVAL_EVALUATION.md).

## Che cosa manca

Nessuna azienda lo usa ancora. Nessuna certificazione, nessuna verifica di sicurezza esterna, installatore senza firma digitale. Interfaccia solo in italiano.

## Costruito con

FastAPI, React e TypeScript, SQLite o PostgreSQL, Ollama per i modelli locali, Docker, GitHub Actions.

## Link

- Repository: [github.com/Fioru12/Ermes](https://github.com/Fioru12/Ermes)
- Novità di ogni versione: [CHANGELOG.md](../CHANGELOG.md)
- Descrizione completa: [DESCRIZIONE_PROGETTO.md](DESCRIZIONE_PROGETTO.md)
- Rischi noti: [THREAT_MODEL.md](THREAT_MODEL.md)

Licenza PolyForm Noncommercial 1.0.0: codice visibile, uso commerciale solo con un accordo scritto con l'autore.
