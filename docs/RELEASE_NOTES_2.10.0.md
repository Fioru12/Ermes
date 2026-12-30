# Ermes 2.10.0 — Ermes dentro gli strumenti che usi gia'

Si installa sopra la versione precedente. Chiudi prima Ermes dall'icona vicino
all'orologio e fai una copia di sicurezza. Biblioteche, utenti e password
restano. Nessuna impostazione predefinita cambia.

## Novita'

- **Strumenti compatibili con OpenAI**: un programma che accetta un indirizzo
  "compatibile con OpenAI" puo' interrogare le biblioteche di Ermes, con gli
  stessi permessi, controlli e fonti della pagina web. Ogni biblioteca compare
  come un modello. Istruzioni nella guida alle integrazioni, sezione 10.
- **Modelli decisori per controllare le risposte** (facoltativo, da impostare a
  mano): con `nemotron-3.5-decision:8b` la nostra prova passa da 152 a 167
  domande corrette su 178, in circa il doppio del tempo. "Qualita' migliore"
  dell'installer usa ancora `qwen3.5:9b`.

## Correzione

- Un modello che non rispondeva durante il controllo veniva letto come un "no":
  Ermes scartava tutte le fonti e segnava la risposta come controllata. Ora la
  verifica risulta non eseguita e chi legge vede l'avviso.

## Che cosa e' stato provato

In automatico la suite completa, anche con PostgreSQL e con l'installer su
Windows. A mano, su un server acceso: accesso, elenco delle biblioteche, domanda
senza risposta, risposta a pezzi e rifiuto senza chiave dell'indirizzo
compatibile con OpenAI.

## Che cosa non e' stato provato

- L'indirizzo compatibile con OpenAI con un programma di terzi.
- I modelli decisori su un computer senza scheda grafica: i tempi possono essere
  molto piu' lunghi.
- I connettori con account veri di Microsoft 365, Google Drive o Confluence:
  solo con servizi simulati.
- "Qualita' migliore" installata da zero con il download dei modelli.
- Un'azienda vera. L'installer non e' firmato digitalmente e non c'e' stata una
  verifica di sicurezza di terzi.

Senza "Qualita' migliore" Ermes puo' citare un passaggio fuori tema quando la
domanda ha parole in comune. Controlla sempre la fonte.

## Licenza

PolyForm Noncommercial 1.0.0: l'uso in azienda, prove comprese, va concordato per
iscritto con l'autore.
