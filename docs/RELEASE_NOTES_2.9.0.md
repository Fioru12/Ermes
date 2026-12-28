# Ermes 2.9.0 — Connettori affidabili e risposte piu' controllate

Si installa sopra la versione precedente. Chiudi prima Ermes dall'icona vicino
all'orologio e fai una copia di sicurezza: al primo avvio il database si
aggiorna da solo e la 2.8.1 non e' stata provata su un database aggiornato.
Biblioteche, utenti e password restano.

## Novita'

- **Qualita' migliore** (scelta nell'installer, consigliata con almeno 16 GB di
  memoria): cerca anche per significato e controlla ogni risposta con un modello
  sul tuo computer. Nella nostra prova risponde bene a 152 domande su 178,
  contro 109 della ricerca per parole. La scelta predefinita non cambia.
- Un avviso compare quando una risposta non e' stata controllata.
- **Non usare nelle risposte**: un documento si conserva senza essere citato.
- Ogni biblioteca puo' dire a chi rivolgersi quando la risposta non c'e'.
- **Ognuno sceglie la propria password** con un link valido una volta sola. Serve
  anche a chi l'ha dimenticata.

## Correzioni importanti nei connettori

- Microsoft 365 leggeva solo la prima pagina della cartella principale; Google
  Drive non importava i documenti nati in Google; cartelle di rete, S3 e
  Nextcloud si fermavano ai primi 200 file. **Se usi un connettore, dopo
  l'aggiornamento arriveranno documenti che prima mancavano.**
- Un accesso scaduto risultava "sincronizzazione riuscita". Ora si vede quali
  file mancano e perche'.
- La sincronizzazione automatica non passava l'antivirus configurato.
- Documenti gia' spariti da Microsoft 365, Google Drive o Confluence prima di
  questa versione vanno tolti a mano una volta.
- `max_files` senza un valore impostato ora vuol dire nessun limite, non 200.

## Che cosa e' stato provato

In automatico la suite completa, anche con PostgreSQL e con l'installer su
Windows. A mano, dal browser: importazione da una cartella, documento escluso,
consiglio della biblioteca, link per la password.

## Che cosa non e' stato provato

- I connettori con account veri di Microsoft 365, Google Drive o Confluence:
  solo con servizi simulati. Il token di Google Drive scade, quindi non e'
  adatto a una sincronizzazione automatica.
- "Qualita' migliore" installata da zero con il download dei modelli, e i suoi
  tempi su un normale computer d'ufficio.
- Un'azienda vera. L'installer non e' firmato digitalmente e non c'e' stata una
  verifica di sicurezza di terzi.

Senza "Qualita' migliore" Ermes puo' citare un passaggio fuori tema quando la
domanda ha parole in comune. Controlla sempre la fonte.

## Licenza

PolyForm Noncommercial 1.0.0: l'uso in azienda, prove comprese, va concordato per
iscritto con l'autore.
