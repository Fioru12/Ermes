# Ermes 2.11.0 — Ermes dagli altri PC dell'ufficio

Si installa sopra la versione precedente. Chiudi prima Ermes dall'icona vicino
all'orologio e fai una copia di sicurezza. Biblioteche, utenti e password
restano.

## Novita'

- **Ermes dagli altri PC dell'ufficio**, senza un server: la voce "Ermes sugli
  altri PC dell'ufficio" del menu Start apre un ingresso cifrato, solo per la
  rete locale. E' spento finche' non lo attivi. Istruzioni e limiti nella guida
  operativa, sezione 3.
- **Quando non sa rispondere, dice dove guardare**: se il controllo scarta tutti
  i passaggi, Ermes nomina le sezioni che potrebbero parlarne. Resta un "non lo
  so", e nomina solo documenti che la persona puo' leggere.

## Correzioni

- Con "Qualita' migliore" la risposta scritta quasi sempre non arrivava: dopo un
  minuto si vedevano solo gli estratti. Ora arriva in pochi secondi (circa 2,5
  sulla nostra scheda grafica da 12 GB).
- Il modello locale a volte concludeva il contrario del documento citato. Ora
  riporta la regola con le parole del documento, senza conclusioni sue.
- Il link per scegliere la password usa l'indirizzo che la persona puo'
  raggiungere.

## Misure

178 domande su documenti inventati, con "Qualita' migliore", lette a mano: 64
dirette giuste su 64; 68 a parole proprie: 42 giuste, 4 sbagliate, 22 "non
trovo"; 46 senza risposta: 42 rifiutate. Nel documento RETRIEVAL_EVALUATION.md
c'e' anche il confronto con AnythingLLM, con i suoi limiti.

## Che cosa non e' stato provato

- L'ingresso per i colleghi fra due PC veri, e la finestra di Windows che chiede
  di accettare il certificato. In automatico sono provati, su un solo computer,
  installazione, firewall, accesso cifrato, browser e spegnimento.
- "Qualita' migliore" senza scheda grafica, e installata da zero con il download
  dei modelli.
- Il nuovo modo di scrivere con altri modelli. Con i provider cloud non cambia.
- Una cartella di rete aziendale vera, e i connettori con account veri di
  Microsoft 365, Google Drive o Confluence.
- Un'azienda vera. L'installer non e' firmato digitalmente e non c'e' stata una
  verifica di sicurezza di terzi.

Controlla sempre la fonte.

## Licenza

PolyForm Noncommercial 1.0.0: l'uso in azienda, prove comprese, va concordato per
iscritto con l'autore.
