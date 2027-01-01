# Ermes 2.11.1 — La X spegne davvero Ermes

Si installa sopra la versione precedente. Prima chiudi Ermes con "Esci da Ermes"
dall'icona vicino all'orologio. Biblioteche, utenti e password restano.

## Correzione

- Chiudendo la finestra con la X restavano accesi, nascosti, il motore di Ermes e
  Ollama; "Esci da Ermes" lasciava acceso Ollama. Ora in entrambi i casi si
  spegne tutto cio' che Ermes ha avviato, anche se il programma si blocca.
- Un Ollama gia' acceso prima di Ermes non viene toccato.
- Sul PC che serve i colleghi la X chiude solo la finestra, con un avviso: per
  spegnere si usa "Esci da Ermes".

## Da sapere

- Dopo l'aggiornamento va rifatto l'accesso una volta: la finestra di Ermes ora
  e' separata dal browser.
- Chiudere durante un caricamento o una sincronizzazione li interrompe.
- Provato con Edge, non con Chrome. I limiti della 2.11.0 restano validi:
  vedi le sue note di versione.

## Licenza

PolyForm Noncommercial 1.0.0: l'uso in azienda, prove comprese, va concordato per
iscritto con l'autore.
