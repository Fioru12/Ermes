# Ermes 2.8.0 — Un solo file per installarlo su Windows

`Ermes-Setup-v2.8.0.exe`, allegato a questa versione, installa Ermes su un PC
Windows a 64 bit senza Python, Node.js o Tesseract e senza privilegi di
amministratore. Contiene gia' il riconoscimento dei testi scansionati in
italiano e in inglese.

## Come si usa

1. Scarica ed esegui `Ermes-Setup-v2.8.0.exe`. **Il file non e' firmato
   digitalmente**, quindi Windows puo' mostrare un avviso. Prima di eseguirlo
   confronta la sua impronta con quella nel file `.sha256` allegato:
   `Get-FileHash .\Ermes-Setup-v2.8.0.exe`.
2. Scegli come deve rispondere: solo estratti, un modello locale con Ollama (da
   installare a parte) oppure l'API pubblica di OpenRouter, con consenso.
3. Alla fine vedi le credenziali del primo accesso e si apre Ermes.

Per piu' PC: `Ermes-Setup-v2.8.0.exe /VERYSILENT`. Disinstallando, Ermes chiede
se cancellare i dati; senza risposta restano.

Chi aveva installato Ermes dalla cartella del progetto non viene aggiornato da
questo file: l'installer crea un'installazione separata, senza le biblioteche
esistenti.

## Correzioni

- `Ermes.exe` non apriva la finestra su un PC senza Ollama e, dopo alcuni
  minuti, mostrava un errore.
- `Ermes.exe` scrive l'avvio del server in `logs/lanciatore-backend.log` e
  segnala subito se il server si chiude.

## Che cosa e' stato provato

In automatico, su una macchina Windows della CI con Python, Node.js e Tesseract
non raggiungibili: installazione, lettura di un PDF scansionato con risposta e
fonte, reinstallazione sopra con dati conservati, disinstallazione. Uno script
ha usato le finestre dell'installer, compresa la scelta dell'API pubblica con
una chiave finta, e ha controllato che si apra quella di Ermes.

## Che cosa non e' stato provato

Un Windows appena installato, un modello scaricato davvero con Ollama
dall'installer, una risposta vera di OpenRouter. Non c'e' stata una verifica di
sicurezza di terzi.

## Licenza

PolyForm Noncommercial 1.0.0: l'uso commerciale non e' compreso e va concordato
con l'autore.
