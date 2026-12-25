# Ermes 2.8.1 — Installer: Python aggiornato e cartella protetta

**Se hai installato la 2.8.0 con `Ermes-Setup`, installa questa versione sopra
quella.** Chiudi prima Ermes dall'icona vicino all'orologio. Biblioteche, utenti
e password restano. Docker e l'installazione dai sorgenti non cambiano.

## Sicurezza

- L'installer 2.8.0 conteneva Python 3.11.9, di aprile 2024, con decine di
  vulnerabilita' note, alcune critiche. Non e' stato verificato quali fossero
  sfruttabili attraverso Ermes. Ora contiene Python 3.14.11.
- Installando fuori dal proprio profilo, per esempio in `C:\Ermes`, gli altri
  utenti dello stesso computer potevano leggere password, chiavi e documenti.
  Ora la cartella e' riservata a chi installa e agli amministratori. Vale anche
  installando sopra la 2.8.0. **Se eri in questo caso, cambia la password e le
  chiavi API.** La cartella proposta dall'installer non aveva il problema.

## Novita'

- Menu Start, "Cambia come risponde Ermes": passa da solo estratti a Ollama o
  all'API pubblica senza usare il terminale.

## Che cosa e' stato provato

In automatico su Windows: tutta la suite di test con Python 3.14 e le prove
dell'installer della 2.8.0, piu' i permessi della cartella e la voce del menu
Start.

## Che cosa non e' stato provato

Un Windows appena installato, un modello scaricato davvero con Ollama
dall'installer, una risposta vera di OpenRouter. L'installer non e' firmato
digitalmente. Non c'e' stata una verifica di sicurezza di terzi.

## Licenza

PolyForm Noncommercial 1.0.0: l'uso commerciale non e' compreso e va concordato
con l'autore.
