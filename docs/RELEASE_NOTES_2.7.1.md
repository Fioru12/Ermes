# Ermes 2.7.1 — L'installazione su Windows funziona

**Se hai provato a installare la 2.7.0 su Windows, usa questa versione.** Se
aggiorni dalla 2.6.0 o precedenti, leggi prima le
[note della 2.7.0](https://github.com/Fioru12/Ermes/releases/tag/v2.7.0): alcune
impostazioni richiedono un intervento.

## Correzioni

- **`SETUP_WIZARD.bat` non installava nulla**, ma mostrava "Installazione
  completata con successo". Ora installa e, se un passo fallisce, dice quale e
  perche'. I dettagli sono in `logs/setup.log`.
- **`INSTALLA_ERMES.bat` poteva non installare l'interfaccia** (con npm 10) e
  dichiarava comunque successo. Ora la installa, o si ferma spiegando il motivo.
- Entrambi controllano che ci siano Node.js e Python 3.11 o successivo.
- Senza Ollama l'avvio non scrive piu' "FALLITO": serve solo per i modelli locali.
- Helm: con `values-enterprise.yaml` le istanze vengono messe su nodi diversi,
  se possibile.

Docker e l'immagine pubblicata non avevano questi difetti.

## Che cosa e' stato provato

- I due modi di installare, su un Windows appena creato dalla CI con Python e
  Node.js gia' presenti: installazione, avvio, caricamento di documenti,
  risposte con la fonte, arresto. Con la scelta "solo estratti".
- La chart Helm su tre nodi simulati nella stessa macchina: due istanze su nodi
  diversi, che rispondono anche dopo aver svuotato un nodo.

## Che cosa non e' stato provato

L'installer `.exe` (sperimentale), il setup grafico con Ollama, API pubblica o
Docker, nodi Kubernetes su macchine separate con un disco di rete, il carico
oltre 50 utenti attivi. Non c'e' stata una verifica di sicurezza di terzi.
