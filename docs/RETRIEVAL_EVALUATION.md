# Valutazione del retrieval locale

> **Rimisura del 25–26 settembre 2026 — leggere prima di tutto il resto.**
> Le sezioni successive sono la storia delle misure e restano come erano: i
> loro numeri vengono da **27 domande** e da un rumore letto dal vivo dalla
> documentazione. Due difetti di quella base:
>
> 1. **Campione troppo piccolo.** Le domande di astensione erano tre: un
>    errore valeva 33 punti, e l'1.000 pubblicato era fragile. Il gold set ora
>    ha 52 domande: 16 dirette, 20 parafrasi, 16 di astensione, diverse delle
>    quali sono trappole lessicali (condividono parole con un passaggio vero
>    ma non hanno risposta, es. *"le ferie non godute si possono convertire in
>    denaro?"*). Le domande nuove sono state scritte prima di misurarle.
> 2. **Rumore non riproducibile e contaminato.** `scale_check.py` leggeva i
>    `.md` del repository a ogni esecuzione: cambiava a ogni modifica dei
>    documenti (due misure dello stesso codice davano 0.704 e 0.667) e
>    includeva questo stesso documento, che cita gli argomenti delle domande di
>    astensione. Ora il rumore e' congelato in `evaluation/noise_corpus.json`
>    (245 paragrafi, generato da `build_noise_corpus.py`, esclusi i documenti
>    che parlano della valutazione).
>
> Numeri attuali, corpus demo / con 388 passaggi estranei
> (`python evaluation/scale_check.py --sizes 0,97 [--semantic] [--verify]`):
>
> | | Lessicale | Ibrida | Lessicale + verifica | Ibrida + verifica |
> |---|---|---|---|---|
> | Dirette | 1.000 / 0.938 | 1.000 / 1.000 | 1.000 / 0.938 | 1.000 / 0.625 |
> | Parafrasi | 0.450 / 0.250 | 0.900 / 0.500 | 0.350 / 0.200 | 0.350 / 0.050 |
> | Astensione | 0.375 / 0.062 | 0.000 / 0.000 | 1.000 / 1.000 | 1.000 / 1.000 |
>
> Verificatore `qwen3.5:4b`, temperatura 0. La corsa "ibrida + verifica" ha
> avuto 3 errori del modello su diverse centinaia di chiamate; una prima corsa
> con 9 errori dava 1.000 / 0.350 sulle ultime due righe a destra, perche' in
> caso di errore il verificatore lascia passare i passaggi senza controllo —
> gli errori gonfiano il recall, non l'astensione.
>
> Lettura: la verifica e' l'unica configurazione che si astiene 16/16 a
> entrambe le taglie senza perdere le domande dirette. Con l'ibrida sotto, il
> verificatore da 4B scarta anche passaggi corretti sull'archivio grande: il
> suo 1.000 di astensione e' in parte astenersi da tutto. Le parafrasi restano
> il punto debole di ogni configurazione che si astiene bene; il prossimo
> esperimento e' un verificatore piu' forte (`qwen3.5:9b`).

`evaluation/library_gold_set.json` e' il dataset fittizio per verificare il bibliotecario Ermes senza documenti aziendali reali. Copre quattro biblioteche indipendenti: HR, IT, Qualita e Amministrazione, con 27 query in tre categorie (`type`):

- **`direct`** (16 query): la domanda usa parole vicine al testo sorgente — il caso base che qualunque ricerca a parole chiave deve gestire.
- **`paraphrase`** (8 query): stessa domanda, parole diverse dal testo sorgente, zero o quasi zero sovrapposizione lessicale — pensate apposta per essere difficili per il solo keyword matching, il caso in cui la ricerca semantica dovrebbe fare la differenza.
- **`abstention`** (3 query): argomenti plausibili ma assenti dal corpus demo — il comportamento corretto e' restituire zero citazioni, non indovinare.

## Come eseguirlo

```powershell
python evaluation/run_library_eval.py
```

crea un database temporaneo, carica il corpus demo e misura se il passaggio atteso appare nelle prime tre citazioni, in modalita' keyword (nessuna dipendenza esterna, sicuro per la CI).

```powershell
python evaluation/run_library_eval.py --semantic
```

attiva anche la componente semantica locale (`core/library_embeddings.py`, embedding via Ollama). Se Ollama non e' raggiungibile, lo script degrada automaticamente a keyword-only e lo segnala esplicitamente a schermo (`semantic_search_active: false` nel report) — non fallisce in silenzio e non finge un numero che non ha misurato.

## Numero reale, modalita' keyword (misurato 20 agosto 2026, ricorretto e rimisurato 29 agosto 2026)

```json
{
  "queries": 27,
  "passed": 23,
  "recall_at_3": 0.852,
  "recall_at_3_direct": 1.0,
  "recall_at_3_paraphrase": 0.5,
  "abstention_accuracy": 1.0,
  "citation_coverage": 0.958
}
```

Letto onestamente, non solo il numero migliore:

- **`recall_at_3_direct = 1.0`**: sulle query dirette, la ricerca a parole chiave trova sempre il passaggio giusto nei primi tre risultati. E' la baseline attesa — un corpus di 16 chunk con query che condividono lessico col testo non e' una prova severa.
- **`recall_at_3_paraphrase = 0.5`**: su metà delle query parafrasate, il solo keyword matching non basta.
- **`abstention_accuracy = 1.0`** (era 0.667, 2 su 3): la query di astensione che falliva ("un collega lavora sempre da casa...") ora passa. Causa del bug, trovata e corretta il 29 agosto 2026: lo stemmer naive in `core/library_store.py::_search_token` troncava *qualsiasi* vocale finale delle parole >4 caratteri, quindi "lavora" (verbo) e "lavoro" (sostantivo) collassavano entrambi sulla radice "lavor" pur finendo in vocali diverse. Corretto restringendo il troncamento alle sole coppie singolare/plurale femminili reali (finale in `a`/`e`, es. richiesta/richieste) — verificato con un test che riproduce il bug (fallisce sul codice vecchio, passa su quello nuovo) e uno che conferma che richiesta/richieste continuano a corrispondere.
- **`citation_coverage = 0.958`** (era 1.0): una query parafrasata che falliva gia' prima del fix (citava per errore un passaggio sbagliato, per la stessa causa del bug sopra) ora non cita piu' nulla invece di citare qualcosa di sbagliato — il numero grezzo scende leggermente, ma e' un fallimento piu' onesto (astenersi) al posto di uno silenzioso (citare la fonte sbagliata). Nessun'altra query e' passata da superata a fallita: verificato confrontando l'esito di tutte e 27 le query prima/dopo il fix, una sola e' cambiata (quella del bug, da fallita a superata).

## Numero reale, modalita' `--semantic` (misurato 29 agosto 2026, con Ollama locale attivo — `nomic-embed-text`)

```json
{
  "queries": 27,
  "passed": 22,
  "recall_at_3": 0.815,
  "recall_at_3_direct": 1.0,
  "recall_at_3_paraphrase": 0.75,
  "abstention_accuracy": 0.0,
  "citation_coverage": 1.0
}
```

Prima misurazione reale di questa modalita' — e il risultato non e' univocamente positivo, riportato per intero:

- **`recall_at_3_paraphrase` sale da 0.5 a 0.75**: la ricerca semantica recupera 2 delle 4 query parafrasate che il solo keyword matching perdeva — l'effetto per cui e' stata aggiunta.
- **`abstention_accuracy` crolla da 1.0 (keyword, dopo il fix dello stemmer sopra) a 0.0**: tutte e tre le query che dovrebbero astenersi ora trovano un passaggio "abbastanza simile" da superare la soglia di coseno-similarita' (0.35 in `core/library_embeddings.py::min_semantic_score`), anche quando l'argomento non e' davvero nel corpus. La ricerca semantica, cosi' com'e' configurata, e' piu' brava a trovare cose vagamente correlate e piu' incline a farlo anche quando non dovrebbe — un compromesso reale, non un dettaglio da correggere in un futuro imprecisato. Non e' lo stesso bug dello stemmer: qui la causa e' la soglia di similarita', un meccanismo indipendente.
- **Bug trovato misurando questo numero, non nell'algoritmo di retrieval ma nello script di valutazione**: `build_demo_store` in `evaluation/run_library_eval.py` costruiva il database demo senza mai generare embedding per i chunk (solo `core/ingestion_service.py`, il percorso di caricamento reale, lo faceva) — il flag `--semantic` non aveva mai avuto un vettore da confrontare, quindi restava silenziosamente in modalita' keyword indipendentemente da Ollama. Corretto imitando esattamente il percorso di ingestion reale (embed dei chunk + `store_chunk_embeddings`, stesso ordine e stesso modello configurato).
- **Secondo bug trovato nello stesso punto**: il flag `LIBRARY_SEMANTIC_SEARCH_ENABLED` veniva impostato a `True` solo se `--semantic` era passato, mai esplicitamente a `False` altrimenti — un `.env` locale con `ERMES_LIBRARY_SEMANTIC_SEARCH=1` (lasciato attivo da altri test manuali di sessione) faceva quindi "trapelare" la modalita' semantica anche nella corsa di default, silenziosamente. La valutazione "sempre sicura per la CI, senza Ollama" dipendeva in realta' da una variabile d'ambiente ambientale, non dal flag passato. Corretto impostando il flag esplicitamente in entrambe le direzioni.

**Implicazione pratica**: prima di attivare `ERMES_LIBRARY_SEMANTIC_SEARCH=1` per un utente reale, la soglia di coseno-similarita' andrebbe alzata sopra 0.35, o l'astensione andrebbe ricontrollata con un secondo segnale — attivarla cosi' com'e' oggi scambia "trova piu' parafrasi" con "inventa citazioni quando non dovrebbe rispondere", che per un prodotto evidence-first e' il compromesso sbagliato di default.

## Il secondo segnale: verifica dell'evidenza (misurato 9 settembre 2026)

La tabella sopra lascia una domanda aperta: la componente semantica porta le
parafrasi da 0.500 a 0.875 e azzera l'astensione, e nessuna soglia intermedia
concilia le due cose perche' i punteggi si sovrappongono. Serve un secondo
segnale, indipendente dal coseno. Quale?

Ne sono stati misurati quattro sullo stesso golden set, confrontando le
parafrasi corrette con i falsi positivi dell'astensione:

| Segnale | Parafrasi corrette | Falsi positivi | Separa? |
|---|---|---|---|
| Coseno | 0.587 – 0.761 | 0.635 – 0.656 | no |
| Margine fra 1° e 2° | 0.010 – 0.130 | 0.024 – 0.030 | no |
| Rapporto 1°/2° | 1.016 – 1.206 | 1.038 – 1.050 | no |
| Scarto dalla media (z) | 1.154 – 1.708 | 1.108 – 1.711 | no |
| Copertura lessicale | 0.000 – 0.167 | 0.000 – 0.000 | apparentemente sì |

La copertura lessicale sembrava la risposta: **nessun** falso positivo ha una
sola parola in comune con la domanda. Ma le quattro parafrasi che superavano
quel filtro sono **esattamente** le quattro che la ricerca per parole gia'
risolve. Guadagno netto: zero. E sulle altre quattro — quelle dove il
semantico servirebbe davvero — la copertura e' 0.000, identica a quella delle
domande fuori tema, perche' "nessun aggancio lessicale" e' precisamente la
proprieta' che le accomuna.

**Il segnale mancante non era un punteggio: era una domanda.** Chiedere a un
modello se il passaggio contenga la risposta separa le due popolazioni dove
nessuna statistica riesce.

| Configurazione | recall@3 | dirette | parafrasi | astensione |
|---|---|---|---|---|
| Lessicale (default attuale) | 0.852 | 1.000 | 0.500 | 1.000 |
| Ibrida senza verifica | 0.852 | 1.000 | 0.875 | 0.000 |
| **Ibrida + verifica dell'evidenza** | **0.889** | **1.000** | **0.625** | **1.000** |

E' l'unica configurazione misurata che migliora le parafrasi senza sacrificare
l'astensione, e ha il recall complessivo piu' alto della tabella. Le domande
dirette restano a 1.000: la verifica non scarta risposte corrette.

Un dettaglio metodologico che vale la pena raccontare, perche' la prima
misura era sbagliata: mostrando al verificatore **solo il primo** passaggio, il
risultato era 3 parafrasi su 8. Ma in quattro casi su otto il passaggio
corretto non e' il primo, quindi il modello stava giustamente rifiutando un
testo che davvero non rispondeva. Giudicando i primi tre — cioe' esattamente
quelli che il sistema restituisce — il risultato sale a 5 su 8. La differenza
non era il modello, era la domanda che gli veniva posta.

Il modello grande e quello piccolo (qwen3.5:9b e qwen3.5:4b) danno lo stesso
risultato, quindi il costo del verificatore puo' restare basso.

### Come riprodurre questi numeri

```powershell
python evaluation/run_library_eval.py --semantic --verify
```

Richiede Ollama con un modello locale. Senza, la verifica viene saltata e il
report lo dichiara con `evidence_verification_active: false` invece di
spacciare per verificati numeri che non lo sono — lo stesso avviso che gia'
esiste per `--semantic`. La configurazione compare anche nella tabella di
`--compare`, come ultima riga.

### Perche' resta spenta di default

Costa una chiamata al modello per ogni passaggio candidato, fino a tre per
domanda, e richiede un modello raggiungibile — che nella modalita' predefinita
`evidence_only` non c'e' per scelta progettuale. Si attiva con
`ERMES_EVIDENCE_VERIFIER=1` insieme alla ricerca semantica.

Se il modello non risponde, la verifica viene saltata e i passaggi passano
invariati: il sistema torna al comportamento documentato senza verifica. Non
avviene in silenzio — la risposta porta `evidence_verified: false`, cosi' chi
la legge sa che quel controllo non e' passato.

### Limiti di questa misura

27 query su 16 passaggi, corpus sintetico. Il verificatore e' stato provato
con un solo prompt e due modelli della stessa famiglia. Il risultato indica
una direzione, non chiude la questione: su un corpus reale va rimisurato.

## Il numero regge alla scala? (misurato 9 settembre 2026)

Tutti i numeri sopra vengono da **16 passaggi**. Trovare quello giusto fra tre
risultati su sedici candidati e' molto piu' facile che farlo su un archivio
aziendale vero, e finche' non e' misurato `recall@3 = 0.852` non dice niente
sulla scala. E' la prima obiezione che farebbe chiunque valuti il progetto sul
serio, quindi e' meglio farsela da soli.

`evaluation/scale_check.py` isola una variabile sola: la dimensione del
corpus. Stesse 27 domande, stesse risposte attese, stesso codice. Cambia solo
quanto testo estraneo circonda la risposta corretta — e il testo estraneo non
e' inventato, sono paragrafi reali della documentazione di questo repository,
a tema tecnico-aziendale, quindi non rumore facile da scartare.

```powershell
python evaluation/scale_check.py --sizes 0,25,97
```

### Configurazione predefinita (lessicale)

| Rumore per biblioteca | Passaggi aggiunti | recall@3 | dirette | parafrasi | astensione |
|---|---|---|---|---|---|
| 0 | 0 | 0.852 | 1.000 | 0.500 | 1.000 |
| 5 | 20 | 0.778 | 1.000 | 0.375 | 0.667 |
| 10 | 40 | 0.778 | 1.000 | 0.375 | 0.667 |
| 25 | 100 | 0.704 | 0.938 | 0.375 | 0.333 |
| 50 | 200 | 0.667 | 0.875 | 0.375 | 0.333 |
| 97 | 388 | 0.667 | 0.875 | 0.375 | 0.333 |

Due letture, e la seconda e' seria.

**Le domande dirette reggono**: 1.000 → 0.875 con ventiquattro volte il
corpus. La capacita' principale del prodotto non crolla.

**L'astensione crolla, e crolla subito**: 1.000 → 0.667 con soli venti
passaggi aggiunti, → 0.333 a cento. Poi si stabilizza: fra 200 e 388 non
cambia piu' niente. Non e' quindi un effetto della scala in se', e' la
semplice presenza di testo concorrente. Con sedici passaggi non c'era nulla
con cui collidere.

### Perche' l'astensione si rompe

Guardando cosa viene citato per errore la causa e' evidente, e non e'
statistica:

- alla domanda *"un collega lavora **sempre** da casa **senza** **mai** venire
  in sede"* il sistema cita un paragrafo tecnico qualunque, perche' condivide
  **sempre**, **senza** e **mai**: tre parole che non significano niente,
  sopravvissute alla lista di esclusione;
- alla domanda sul *"**codice** etico"* cita *"il **codice** sembrava
  corretto"*, cioe' codice sorgente — questa e' una polisemia vera.

> **Correzione.** Una prima versione di questa sezione attribuiva il primo caso
> a una collisione dello stemmer fra *casa* e *casi*. E' falso: lo stemmer taglia
> solo `a`/`e` finali oltre i quattro caratteri, quindi non tocca ne' l'una ne'
> l'altra. La causa vera e' emersa stampando quali termini corrispondessero
> davvero, invece di dedurla dal testo del passaggio.

La regola di ammissione in `core/library_store/search.py` e'
`if phrase_score or token_score or ...`: **un solo termine in comune basta**
per essere restituito come evidenza, e tutti i termini pesano uguale.

### Una correzione tentata e scartata

L'idea ovvia e' pretendere che una frazione minima dei termini della domanda
compaia nel passaggio. Misurata, non funziona:

| Soglia di copertura | recall@3 (0 rumore) | dirette | parafrasi | astensione (100 passaggi) |
|---|---|---|---|---|
| 0.0 (attuale) | 0.852 | 1.000 | 0.500 | 0.333 |
| 0.2 | 0.741 | 1.000 | 0.125 | 0.333 |
| 0.3 | 0.593 | 0.812 | 0.000 | 0.667 |
| 0.34 | 0.444 | 0.562 | 0.000 | 1.000 |
| 0.5 | 0.370 | 0.438 | 0.000 | 1.000 |

A 0.2 peggiora tutto senza recuperare niente; da 0.34 l'astensione torna a
1.000 ma le dirette scendono a 0.562. Nessun valore e' utile, quindi la
manopola non e' stata aggiunta: il problema non e' *quanti* termini
coincidono ma *quali*. "Codice" e "casi" sono comuni nel rumore, "ferie" no.
La direzione indicata e' una pesatura per rarita' del termine (IDF), che oggi
non c'e': ogni token vale 10 punti, raro o comunissimo che sia.

### Cosa invece funziona: la verifica dell'evidenza

| Rumore | recall@3 senza | recall@3 con | astensione senza | astensione con |
|---|---|---|---|---|
| 0 | 0.852 | 0.815 | 1.000 | 1.000 |
| 100 passaggi | 0.704 | **0.741** | 0.333 | **1.000** |
| 388 passaggi | 0.667 | **0.704** | 0.333 | **1.000** |

**Il valore della verifica cresce con la dimensione del corpus.** Sui sedici
passaggi di prova sembrava un compromesso — qualche parafrasi persa in cambio
dell'astensione. Con rumore realistico e' migliore su entrambe le colonne, e
l'astensione resta a 1.000 anche con 388 passaggi estranei: il modello
riconosce che un paragrafo su `config.py` non risponde a una domanda sul
lavoro da casa, dove il punteggio lessicale non ci arriva.

Riproducibile con `python evaluation/scale_check.py --sizes 0,25,97 --verify`.

### Pesatura per rarita' del termine, e cosa non ha risolto

La sezione precedente indicava la direzione: il problema non e' *quanti*
termini coincidono ma *quali*, perche' ogni token valeva 10 punti, raro o
comunissimo che fosse. La pesatura e' stata implementata e misurata.

Il peso di un termine e' `log(1 + N/df) / log(1 + N)`, con `df` il numero di
candidati che lo contengono: circa 1 per un termine che compare in un solo
passaggio, vicino a 0 per uno presente ovunque. Si calcola sui candidati gia'
caricati, quindi nessuno schema nuovo e nessuna cache da invalidare.

**Quello che migliora — il ranking:**

| Passaggi aggiunti | recall@3 prima | dopo | dirette prima | dopo |
|---|---|---|---|---|
| 0 | 0.852 | 0.852 | 1.000 | 1.000 |
| 100 | 0.704 | **0.741** | 0.938 | **1.000** |
| 388 | 0.667 | 0.667 | 0.875 | 0.875 |

Con cento passaggi estranei le domande dirette tornano a 1.000. Sul corpus
senza rumore non cambia niente, come deve essere.

**Quello che NON risolve — l'astensione**, che resta a 0.333. Sono state
provate tutte le combinazioni sensate:

| Variante | Astensione con 100 passaggi |
|---|---|
| Frequenza sui soli candidati | 0.333 |
| Frequenza sull'intera biblioteca | 0.333 |
| Con soglia minima di punteggio, da 1 a 8 | 0.333 |

La frequenza calcolata sull'intera biblioteca — piu' corretta in teoria, e che
costerebbe una scansione completa a ogni interrogazione — da' risultati
**identici**, quindi e' stata scartata: costo reale, beneficio zero. Anche la
soglia minima non e' stata aggiunta: nessun valore aiuta, e sopra 5 le domande
dirette scendono a 0.875.

La ragione e' che i termini che causano le citazioni sbagliate non sono comuni
nella biblioteca: sono **parole vuote** sopravvissute alla lista di esclusione
(*sempre*, *senza*, *mai*) e **polisemie** (*codice* etico contro *codice*
sorgente). La
frequenza non puo' distinguerle, perche' il problema non e' quanto un termine
sia diffuso ma che significhi due cose diverse.

Resta quindi vero quanto misurato sopra: per l'astensione su un corpus con
altro testo dentro, l'unico meccanismo che funziona e' la verifica
dell'evidenza.

### Cosa questa misura NON dimostra

Le domande restano scritte da noi e il corpus di partenza resta sintetico.
Questo misura la robustezza al rumore, non l'aderenza a un dominio reale.
Prima di promettere qualcosa a un'azienda, va rimisurato sui suoi documenti.

## Quanto regge su un archivio vero (misurato 10 settembre 2026)

Le sezioni precedenti misurano la *qualita'* del recupero su corpus piccoli.
Questa misura una cosa diversa e altrettanto decisiva per l'uso in ufficio:
**quanto ci mette**, e come cresce quel tempo con l'archivio.

Serviva perche' il test di prestazioni piu' grande del progetto usava 60
passaggi. Un archivio aziendale ne ha decine di migliaia, e finche' non e'
misurato "la ricerca e' veloce" e' un'impressione presa su un corpus
giocattolo.

```powershell
python evaluation/archive_scale.py --sizes 1000,10000,50000
```

| Passaggi | Indicizzazione | per 1000 | Ricerca (mediana) | Ricerca (peggiore) | Database |
|---|---|---|---|---|---|
| 1.000 | 1,0 s | 1,0 s | 1,0 ms | 20 ms | 1,4 MB |
| 10.000 | 11,5 s | 1,15 s | 1,4 ms | 281 ms | 12,3 MB |
| 50.000 | 68,8 s | 1,38 s | 3,2 ms | 3.294 ms | 61,0 MB |

**La ricerca tipica resta istantanea anche a cinquantamila passaggi**: tre
millisecondi. L'indicizzazione cresce in modo lineare, circa un secondo e
mezzo ogni mille passaggi, quindi caricare un archivio di cinquantamila si
misura in minuti, una volta sola.

**Il caso peggiore invece cresce, e parecchio.** Una parola presente in quasi
tutti i documenti fa caricare e valutare in memoria ogni riga corrispondente:
tre secondi a cinquantamila. La causa e' architetturale — il punteggio viene
calcolato in Python su tutti i candidati, non nel database — e a duecentomila
passaggi sarebbero una decina di secondi. La direzione indicata e' limitare i
candidati usando il ranking dell'indice full-text (`bm25()` su SQLite,
`ts_rank` su PostgreSQL) invece di prenderli tutti.

**Corretto il 25 settembre 2026.** I candidati lessicali sono ora al massimo
1.000 per interrogazione (`_MAX_KEYWORD_CANDIDATES`), scelti dal database in
ordine di rilevanza full-text e filtrati per biblioteca dentro la stessa query:

| Passaggi | Ricerca (mediana) | Peggiore prima | Peggiore dopo |
|---|---|---|---|
| 10.000 | 1,9 ms | 261 ms | **58 ms** |
| 50.000 | 4,6 ms | 3.183 ms | **308 ms** |

Stessa macchina, stessa esecuzione di `archive_scale.py`, prima e dopo. La
qualita' non cambia: `scale_check.py --sizes 0,25,97` da' valori identici
con e senza il tetto, che sui corpus di valutazione (al massimo 404
passaggi) non viene mai raggiunto. Coperto da
`tests/test_keyword_candidate_cap.py`.

### Un difetto trovato facendo questa misura

A cinquantamila passaggi la ricerca non rallentava: **falliva**, con
`sqlite3.OperationalError: too many SQL variables`. La query costruiva
`WHERE chunk.id IN (?, ?, ...)` con un segnaposto per candidato, e SQLite ne
accetta 32.766. Su un archivio grande una parola comune supera quel numero e
la ricerca smette di funzionare del tutto.

Corretto suddividendo l'interrogazione in blocchi da 900 — sotto anche il
limite storico di 999 delle build piu' vecchie. Coperto da due test che
abbassano il limite invece di creare cinquantamila passaggi, cosi' la suite
resta veloce: uno verifica che la ricerca sopravviva, l'altro che suddividere
non cambi i risultati.

## Gate CI

`tests/test_library_evaluation.py` verifica `recall_at_3_direct >= 0.9` e `citation_coverage >= 0.9`, `recall_at_3_paraphrase >= 0.5` (il valore misurato della configurazione rilasciata: un reranker riattivato senza misura lo porterebbe a 0.375 e farebbe diventare rossa la CI) e `abstention_accuracy == 1.0`, perche' il README la dichiara a 1.000 e la valutazione e' deterministica: se scende, il numero pubblicato e' diventato falso. Il gate CI resta sulla modalita' keyword-only: la modalita' `--semantic` non e' ancora adatta a un default di prodotto (vedi sopra) e comunque richiederebbe Ollama in CI, non disponibile.

## Cosa NON misura ancora

- La qualita' di generazione LLM quando `assistant_mode` e' `local_ollama`/`approved_openrouter` — questa valutazione misura solo il retrieval, il requisito che viene prima.
- Il comportamento su versioni ripristinate o casi di accesso negato tra librerie.
- Una soglia di coseno-similarita' che non sacrifichi l'astensione per guadagnare sulle parafrasi — vedi l'implicazione pratica sopra.

Prima di una release pubblica, il golden set dovrebbe crescere ulteriormente con query derivate da documenti realistici, non solo dal corpus sintetico qui sopra. Un primo passo e' la suite PMI descritta in fondo a questo documento.

## Confronto fra modelli di embedding (16 ottobre 2026)

Stessi dati, stesso codice, cambia solo `ERMES_EMBED_MODEL_ID`. Comando: `python evaluation/scale_check.py --sizes 0,97 --semantic [--verify]`, con Ollama locale e, per la verifica, `ERMES_EVIDENCE_VERIFIER_MODEL=qwen3.5:4b`. Ogni cella è "corpus da 16 passaggi / con 388 passaggi di rumore".

**Solo ricerca semantica (ibrida)**

| Modello | Dirette | Parafrasi | Rifiuti corretti |
|---|---|---|---|
| embeddinggemma | 1.000 / 1.000 | 1.000 / 0.950 | 0.062 / 0.000 |
| bge-m3 | 1.000 / 1.000 | 1.000 / 0.700 | 0.000 / 0.000 |
| qwen3-embedding:0.6b | 1.000 / 1.000 | 0.900 / 0.700 | 0.312 / 0.062 |
| nomic-embed-text | 1.000 / 1.000 | 0.900 / 0.500 | 0.000 / 0.000 |

**Semantica + verifica dell'evidenza** (nessuna verifica saltata)

| Modello | Dirette | Parafrasi | Rifiuti corretti | recall@3 |
|---|---|---|---|---|
| embeddinggemma | 1.000 / 1.000 | 0.650 / 0.550 | 1.000 / 1.000 | 0.865 / 0.827 |
| bge-m3 | 1.000 / 1.000 | 0.650 / 0.400 | 1.000 / 1.000 | 0.865 / 0.769 |

Lettura onesta: nessun modello rifiuta da solo; la verifica porta i rifiuti a 16/16 a prescindere dal modello. EmbeddingGemma perde meno parafrasi quando l'archivio cresce. È una sola esecuzione su 52 domande scritte da noi, con un verificatore da 4 miliardi di parametri: la differenza con la verifica (0.55 contro 0.40) vale circa tre domande su venti. Un primo tentativo di questo confronto aveva dato numeri identici per i due modelli perché il verificatore era caduto senza che lo script lo dichiarasse; lo script ora lo segnala.

## Suite PMI: corpus realistico e domande avversarie (27 ottobre 2026)

Il gold set storico ha 52 domande scritte su 16 passaggi brevi, uno per sezione, inseriti a mano. La suite PMI misura lo stesso contratto su un materiale piu' vicino a quello di una piccola azienda:

- **Corpus** (`evaluation/pmi_corpus/`): dieci documenti di un'azienda manifatturiera fittizia (regolamento interno, welfare, note spese, ciclo passivo, condizioni di vendita, politica sconti, non conformita', sicurezza, strumenti informatici, privacy), in cinque biblioteche con due documenti ciascuna. Vengono caricati da `core/document_parser.py` come un upload reale: 72 passaggi, riferimenti `Sezione: ...` generati dal parser.
- **Domande** (`evaluation/pmi_gold_set.json`): 172, di cui 62 dirette, 65 parafrasi e 45 di astensione. Ogni sezione con contenuto e' bersaglio di almeno una domanda diretta e una parafrasi. Le etichette (`tags`) separano i casi difficili:
  - `trap`: l'argomento c'e', la risposta no ("Quanti giorni di ferie maturo ogni anno?" in un regolamento che parla di ferie);
  - `cross_library`: la risposta esiste, ma in un'altra biblioteca;
  - `out_of_domain`: argomento assente;
  - `colloquial`: linguaggio parlato ("mi sono scordato di passare il badge");
  - `multi_doc`: la biblioteca ha due documenti e bisogna scegliere quello giusto;
  - `numeric`: la risposta dipende da una soglia o da una durata.
- Due domande hanno davvero due sezioni che rispondono (`also_acceptable`): vale l'una o l'altra.

```powershell
python evaluation/run_library_eval.py --suite pmi
python evaluation/run_library_eval.py --suite pmi --semantic --verify
python evaluation/run_library_eval.py --suite pmi --compare
```

### Baseline keyword (configurazione di default, nessun modello)

| | valore |
|---|---|
| dirette | 0.952 (59/62) |
| parafrasi | 0.569 (37/65) |
| astensione | 0.178 (8/45) |
| citation coverage | 0.961 |

| etichetta | corrette |
|---|---|
| multi_doc | 43/52 |
| numeric | 8/10 |
| colloquial | 26/49 |
| out_of_domain | 4/15 |
| cross_library | 3/11 |
| trap | 2/20 |

Lettura: le domande dirette reggono anche con due documenti per biblioteca. L'astensione e' il punto debole e scende rispetto al gold set storico (0.375): con piu' testo per biblioteca una parola in comune si trova quasi sempre, e la corrispondenza per parole cita qualcosa. Le trappole sono il caso peggiore, 2 su 20, perche' l'argomento e' davvero presente. E' lo stesso limite gia' misurato sopra; il rimedio misurato sul gold set storico e' la verifica dell'evidenza.

Non ancora misurato: `--semantic` e `--verify` su questa suite richiedono un modello. La verifica puo' girare con Ollama locale oppure con un'API pubblica, come una biblioteca con politica cloud:

```powershell
# Ollama locale
python evaluation/run_library_eval.py --suite pmi --semantic --verify
# OpenRouter (consenso cloud e chiave come in produzione)
$env:ERMES_LIBRARY_CLOUD_CONSENT="1"; $env:ERMES_OPENROUTER_API_KEY="..."
python evaluation/run_library_eval.py --suite pmi --verify --verifier openrouter
```

Il report indica `verifier` e `evidence_verification_active`: se il modello non risponde, i numeri sono quelli senza verifica e lo script lo dichiara. Sono il prossimo numero da pubblicare, perche' dicono se la verifica regge su trappole scritte apposta e non solo sulle 16 astensioni storiche.

**Aggiornamento 28 ottobre 2026: le email.** La biblioteca Amministrazione contiene ora anche un'email salvata (`conferma-condizioni-acciaio.eml`) con un listino allegato, e la suite ha 6 domande in piu' (tag `email`), per un totale di 178. Prima della correzione sugli allegati le due domande sul listino fallivano: il testo dell'allegato non nominava il prodotto, che stava solo nel nome del file e nell'oggetto. Ora nome e oggetto precedono il testo dell'allegato. Numeri attuali in modalita' keyword: dirette 0.953, parafrasi 0.588, astensione 0.174.

| etichetta | corrette |
|---|---|
| colloquial | 26/49 |
| cross_library | 3/11 |
| email | 5/6 |
| multi_doc | 43/52 |
| numeric | 9/11 |
| out_of_domain | 4/15 |
| trap | 2/21 |

Gate CI (`tests/test_library_evaluation.py`): ogni riferimento atteso deve corrispondere a una sezione che il parser produce davvero, e le soglie keyword sono fissate al valore misurato (dirette >= 0.95, parafrasi >= 0.56, astensione >= 0.17).

### Esperimento: titolo e sezione davanti al passaggio (28 ottobre 2026)

Voce 2.5 del piano, versione senza modello: prima dell'indicizzazione si antepone a ogni passaggio "Titolo del documento — Sezione". Suite PMI, modalita' keyword:

| | dirette | parafrasi | astensione |
|---|---|---|---|
| senza contesto | 0.952 | 0.569 | 0.178 |
| + titolo | 0.952 | 0.569 | 0.178 |
| + titolo e sezione | 0.968 | 0.585 | 0.178 |

Due domande in piu' su 127, nessun effetto sull'astensione. Non applicato al prodotto: il guadagno non giustifica gli estratti mostrati all'utente con un prefisso in testa. Da rimisurare con la ricerca a vettori, dove il contesto entra nell'embedding e dovrebbe pesare di piu'.

### Il nome della sezione conta nel punteggio (4 dicembre 2026, voce C-03)

Riprende l'esperimento del 28 ottobre senza la sua obiezione. Il nome della sezione ("Sezione: Ferie e permessi") entra nel testo su cui si calcola il punteggio (`core/library_store/search.py`); l'estratto salvato e mostrato resta il testo vero.

Una prima prova rendeva cercabile la colonna della sezione nell'indice FTS5: nessun effetto, perche' l'indice serve solo a raccogliere i candidati e l'ordine lo decide il punteggio calcolato dopo. Quella modifica non e' stata tenuta.

Suite PMI, modalita' keyword (178 domande):

| | dirette | parafrasi | astensione | superate |
|---|---|---|---|---|
| prima | 0.953 | 0.588 | 0.174 | 109 |
| con la sezione | 0.969 | 0.603 | 0.174 | 111 |

Guadagnate: `pmi-amm-dir-quali-giustificativi-servono-per-la-nota-spese` (diretta) e `pmi-hr-par-posso-mettere-mia-moglie-sotto-la-copertura-sani` (parafrasi). Nessuna persa. Suite demo: 31/52 prima e dopo, nessuna differenza. Applicato: e' un miglioramento piccolo ma senza peggioramenti, e non cambia cio' che l'utente vede. Le soglie di `tests/test_library_evaluation.py` non sono state toccate. Non ancora misurato: con la ricerca a vettori, e il nome della sezione nel testo dell'embedding (seconda meta' di C-03).

### Domande vere degli utenti come casi di test

`GET /api/analytics/gold-set-candidates` (solo amministratori) restituisce le domande senza risposta o con giudizio negativo nel formato di `evaluation/pmi_gold_set.json`, con `type` e risposta attesa vuoti e in `origin` quante volte sono state fatte e le motivazioni del pollice giu'. Chi conosce i documenti decide se la risposta c'era (caso `direct`/`paraphrase` con sezione attesa: errore di recupero) o no (caso `abstention`: Ermes aveva ragione) e lo aggiunge al gold set. Non contiene testo dei documenti.

### Misura fase 0: vettori e verifica sulla suite PMI (29 novembre 2026)

Passo 0.2 del piano (`docs/FASI_DI_LAVORO.md`). Stesse 178 domande (64 dirette, 68 parafrasi, 46 di astensione), nessuna modifica a codice, prompt o soglie. Embedding `embeddinggemma:latest`, verificatore `qwen3.5:4b`, entrambi su Ollama locale.

```powershell
.\.venv-ermes\Scripts\python.exe evaluation/run_library_eval.py --suite pmi
$env:ERMES_EMBED_MODEL_ID="embeddinggemma:latest"; .\.venv-ermes\Scripts\python.exe evaluation/run_library_eval.py --suite pmi --semantic
$env:ERMES_EMBED_MODEL_ID="embeddinggemma:latest"; $env:ERMES_EVIDENCE_VERIFIER_MODEL="qwen3.5:4b"; .\.venv-ermes\Scripts\python.exe evaluation/run_library_eval.py --suite pmi --semantic --verify
```

| | Parole chiave (default) | Vettori | Vettori + verifica |
|---|---|---|---|
| dirette | 0.953 (61/64) | 1.000 (64/64) | 0.922 (59/64) |
| parafrasi | 0.588 (40/68) | 0.912 (62/68) | 0.294 (20/68) |
| astensione | 0.174 (8/46) | 0.043 (2/46) | 0.957 (44/46) |
| citation coverage | 0.962 | 1.000 | 0.614 |
| durata della corsa | 1 s | 7 min | 16 min |

| etichetta | Parole chiave | Vettori | Vettori + verifica |
|---|---|---|---|
| trap | 2/21 | 1/21 | 19/21 |
| out_of_domain | 4/15 | 1/15 | 15/15 |
| cross_library | 3/11 | 1/11 | 10/11 |
| colloquial | 26/49 | 43/49 | 14/49 |
| multi_doc | 43/52 | 49/52 | 33/52 |
| numeric | 9/11 | 10/11 | 2/11 |
| email | 5/6 | 5/6 | 5/6 |

Controlli: `semantic_search_active` e' `true` nelle due corse con vettori (178 domande su 178), `evidence_verification_active` e' `true` nell'ultima. Il log non contiene avvisi "Verifica dell'evidenza non eseguibile": nessuna verifica saltata, quindi nessun recall gonfiato dagli errori del modello. Il report non conta le singole chiamate fallite in altro modo.

Lettura:
- **I vettori da soli** risolvono il recupero (parafrasi da 0.59 a 0.91, colloquiali da 26 a 43 su 49) ma non si astengono quasi mai: trovano sempre qualcosa di simile da citare.
- **Il verificatore** porta l'astensione a 0.957 e prende 19 trappole su 21, ma scarta anche passaggi giusti: le parafrasi crollano a 0.294, le domande numeriche a 2 su 11, e le dirette scendono sotto la baseline. E' lo stesso comportamento gia' visto sull'archivio grande del gold set storico: con un modello da 4B, parte dell'astensione e' astenersi da tutto.

Regola di decisione (passo 0.3): astensione >= 0.9 **si'** (0.957), dirette non sotto 0.95 **no** (0.922). Quindi **il default non cambia**. Proposta: lavorare sul verificatore prima del resto della fase 4, misurandolo da solo con il set di coppie della voce C-01 (passo 0.4), e provare un modello piu' grande (`qwen3.5:9b` e' gia' installato) e il prompt, guardando in particolare le domande numeriche e colloquiali che oggi scarta.

### Il verificatore da solo: 229 coppie etichettate (29 novembre 2026)

Passo 0.4 del piano, voce C-01 del catalogo. La misura qui sopra non dice se le parafrasi si perdono nel recupero o nel verificatore. Qui il recupero non c'e': si da' al verificatore una domanda e un passaggio, e si confronta il suo si'/no con l'etichetta. Stessa funzione, stesso prompt e stesso filtro dei dati personali della produzione (`core/evidence_verifier.py`), temperatura 0.

Le coppie (`evaluation/verifier_cases.json`, generate da `evaluation/build_verifier_cases.py`) vengono dal gold set PMI:

| tipo | etichetta | coppie | da dove |
|---|---|---|---|
| `positive` | si' | 132 | domanda diretta o parafrasi + la sezione attesa |
| `wrong_section` | no | 50 | domanda diretta + la sezione piu' simile fra quelle che non rispondono (etichetta ricavata) |
| `trap` | no | 19 | trappola del gold set + il passaggio piu' simile della sua biblioteca |
| `cross_library` | no | 7 | risposta in un'altra biblioteca + il passaggio piu' simile |
| `out_of_domain` | no | 11 | argomento assente + il passaggio piu' simile |
| `states_missing` | no | 10 | scritti a mano: argomento giusto, ma il passaggio **dice** che l'informazione non c'e' |

```powershell
.\.venv-ermes\Scripts\python.exe evaluation/run_verifier_eval.py --model qwen3.5:4b
.\.venv-ermes\Scripts\python.exe evaluation/run_verifier_eval.py --model qwen3.5:9b
```

| | `qwen3.5:4b` (oggi) | `qwen3.5:9b` |
|---|---|---|
| richiamo (passaggi giusti tenuti) | **0.606** (80/132) | **0.879** (116/132) |
| precisione | 0.930 | 0.899 |
| specificita' (passaggi sbagliati bocciati) | 0.938 (91/97) | 0.866 (84/97) |
| errori del modello | 0 | 0 |
| durata, 229 coppie | 162 s | 236 s |

Passaggi giusti bocciati, per tipo di domanda:

| | 4b | 9b |
|---|---|---|
| dirette | 5/64 | 0/64 |
| parafrasi | 47/68 | 16/68 |
| colloquiali | 34/49 | 12/49 |
| numeriche | 9/11 | 3/11 |

Passaggi sbagliati promossi:

| | 4b | 9b |
|---|---|---|
| `trap` | 1/19 | 3/19 |
| `states_missing` | 0/10 | **3/10** |
| `wrong_section` | 4/50 | 6/50 |
| `cross_library` + `out_of_domain` | 1/18 | 1/18 |

Lettura:
- **Il crollo delle parafrasi nella fase 0 viene dal verificatore, non dal recupero.** Il 4B boccia 47 parafrasi su 68 anche quando il passaggio giusto gli viene dato in mano: se la domanda non usa le parole del documento, risponde NO. Le domande dirette le tiene quasi tutte.
- **Il 9B risolve quasi tutto il richiamo** (parafrasi bocciate da 47 a 16) ma sbaglia il controllo decisivo di C-01: promuove 3 passaggi su 10 che dicono esplicitamente che l'informazione manca. Guarda l'argomento, non sempre il contenuto.
- Nessuno dei due e' pronto per diventare default. Il 9B e' il candidato migliore, ma il prompt va rivisto per i passaggi che dichiarano l'assenza (per esempio chiedendo di citare la frase che risponde prima del SI/NO), e va rimisurato qui e poi sulla suite PMI completa.

Limiti: le 50 coppie `wrong_section` hanno l'etichetta ricavata dal gold set, non riletta a mano; i 10 `states_missing` sono pochi e scritti per questa misura. Un solo prompt, quello attuale.

### Quale reranker: bge-reranker-v2-m3 contro ms-marco-MiniLM (5 dicembre 2026, voce C-19)

Stessi dati e codice, modalita' keyword. Cambiano solo `ERMES_RERANKER_ENABLED` e `ERMES_RERANKER_MODEL`. Comando (PowerShell):

```
$env:ERMES_RERANKER_ENABLED="1"; $env:ERMES_RERANKER_MODEL="BAAI/bge-reranker-v2-m3"; .\.venv-ermes\Scripts\python.exe evaluation/run_library_eval.py --suite pmi
```

Suite PMI (178 domande):

| Configurazione | passate | dirette | parafrasi | astensione | durata suite |
|---|---|---|---|---|---|
| Reranker spento (default) | 111 | 0.969 | 0.603 | 0.174 | 2 s |
| Reranker + ms-marco-MiniLM-L-6-v2 | 100 | 0.922 | 0.485 | 0.174 | 12 s |
| Reranker + bge-reranker-v2-m3 | **117** | 0.969 | **0.691** | 0.174 | 74 s |

Suite demo (52 domande): 31 spento, 30 MiniLM, 31 bge, nessuna differenza fra spento e bge.

Con bge, rispetto al reranker spento: 6 domande guadagnate, tutte parafrasi (fra queste `pmi-it-par-mi-hanno-rubato-il-portatile-dalla-macchina-cosa` e `pmi-amm-par-il-vino-a-cena-con-il-cliente-in-trasferta-e-rim`), nessuna persa. L'astensione non cambia: il reranker riordina, non decide se rispondere.

Un errore trovato facendo questa misura: nel `.venv-ermes` mancava l'extra `[neural]` (`sentence-transformers` e `torch`). Senza, il reranker "neurale" ripiega in silenzio su quello lessicale, e la prima prova aveva dato a MiniLM e bge numeri identici (99 passate entrambi). I numeri qui sopra sono presi dopo aver installato l'extra, e il fatto che MiniLM e bge diano risultati diversi conferma che il modello ha girato. Le righe "reranker neurale" delle misure piu' vecchie in questo documento potrebbero essere state prese nello stesso modo: non e' verificabile a posteriori.

Costo: il modello pesa circa 2,3 GB, va scaricato una volta e tenuto in memoria; sulla CPU usata (24 thread) aggiunge circa 0,4 secondi a domanda. Richiede `pip install .[neural]`, che porta `torch`, non incluso nell'immagine Docker di base.

Applicato: `BAAI/bge-reranker-v2-m3` (licenza Apache 2.0, letta sulla scheda del modello) diventa il modello predefinito di `ERMES_RERANKER_MODEL`, perche' MiniLM era peggiore in tutto. **Il reranker resta spento di default**: accenderlo vuol dire installare `torch` e 2,3 GB di modello su ogni installazione, una scelta di deploy che va presa a parte. Non misurato: con la ricerca a vettori, e su CPU piu' piccole.

### Passaggi vicini al verificatore (5 dicembre 2026, voce C-05)

Il verificatore legge, oltre al passaggio trovato, il precedente e il successivo dello stesso documento (`ERMES_EVIDENCE_VERIFIER_NEIGHBORS=1`); la citazione resta sul passaggio trovato. Modalita' come nella misura di fase 0: `--semantic --verify`, `embeddinggemma:latest`, verificatore `qwen3.5:4b`, reranker spento.

| Suite PMI (178) | passate | dirette | parafrasi | astensione | durata |
|---|---|---|---|---|---|
| Solo il passaggio | **123** | **0.922** | **0.294** | **0.957** | 959 s |
| Con i passaggi vicini | 113 | 0.859 | 0.250 | 0.891 | 1001 s |

Suite demo (52): 40 contro 39.

Sulla suite PMI: 12 domande perse (4 dirette, 4 parafrasi, 4 trappole su cui Ermes prima si asteneva), 2 guadagnate. Il rischio scritto nel catalogo si e' avverato: piu' testo da' al modello piccolo piu' occasioni di trovare qualcosa di "vicino" e dire SI dove doveva dire NO; e le risposte giuste non migliorano, perche' il problema misurato del 4B non e' la risposta spezzata ma le parafrasi bocciate (vedi la misura del verificatore da solo).

Non applicato: l'interruttore resta spento di default. Il codice resta perche' e' piccolo e coperto da test, per rimisurarlo con un verificatore piu' forte (il 9B o un prompt nuovo). Non misurato: con il 9B, e passando i vicini al modello di risposta invece che al verificatore.

### Seconda meta' di C-03: contesto documento e sezione negli embedding (7 dicembre 2026)

Misura di `ERMES_CONTEXTUAL_EMBEDDINGS=1` (`format_chunk_for_embedding` in `core/library_embeddings.py`, che antepone `"Documento: <titolo> — <sezione>\n"` al solo testo passato all'embedding senza modificare l'estratto salvato). Suite PMI (178 domande), `embeddinggemma:latest` su Ollama locale:

```powershell
$env:ERMES_EMBED_MODEL_ID="embeddinggemma:latest"; $env:ERMES_CONTEXTUAL_EMBEDDINGS="1"; .\.venv-ermes\Scripts\python.exe evaluation/run_library_eval.py --suite pmi --semantic
```

| Suite PMI (178) | passate | dirette | parafrasi | astensione | colloquial | multi_doc | durata |
|---|---|---|---|---|---|---|---|
| Vettori senza contesto (29 nov) | **128** | 1.000 (64/64) | **0.912** (62/68) | 0.043 (2/46) | 43/49 | 49/52 | 7 min |
| Con `ERMES_CONTEXTUAL_EMBEDDINGS=1` | 126 | 1.000 (64/64) | 0.882 (60/68) | 0.043 (2/46) | 42/49 | 48/52 | 7 min |

Controlli: `semantic_search_active` e' `true` (178/178). Sui chunk brevi e gia' autocontenuti della suite PMI il prefisso diluisce leggermente il peso della frase centrale (-2 parafrasi). **Non applicato**: `ERMES_CONTEXTUAL_EMBEDDINGS` resta spento di default.

### Prompt v2 del verificatore sulle 229 coppie C-01 (7 dicembre 2026)

Variante `ERMES_EVIDENCE_VERIFIER_PROMPT=v2` (`core/evidence_verifier.py`): accetta esplicitamente sinonimi, parafrasi e regole generali applicabili al caso chiesto, e vieta esplicitamente i passaggi che dichiarano l'assenza del dato o rimandano ad altri documenti.

```powershell
.\.venv-ermes\Scripts\python.exe evaluation/run_verifier_eval.py --model qwen3.5:9b --prompt v2 --workers 1
.\.venv-ermes\Scripts\python.exe evaluation/run_verifier_eval.py --model qwen3.5:4b --prompt v2 --workers 1
```

| 229 coppie (`verifier_cases.json`) | richiamo | precisione | specificita' | `states_missing` bocciati | errori Ollama 500 | durata |
|---|---|---|---|---|---|---|
| `qwen3.5:9b` + `v1` (29 nov) | 0.879 (116/132) | 0.899 | 0.866 (84/97) | 7/10 | 0 | 236 s |
| **`qwen3.5:9b` + `v2`** | 0.877 (114/130) | **0.912** | **0.887** (86/97) | **9/10** | 2 | 117 s |
| `qwen3.5:4b` + `v1` (29 nov) | 0.606 (80/132) | 0.930 | 0.938 (91/97) | 10/10 | 0 | 162 s |
| `qwen3.5:4b` + `v2` | 0.632 (74/117) | 0.881 | 0.889 (80/90) | 10/10 | 22 | 220 s |

Nota sugli errori: durante la corsa del 7 dicembre il runner locale di Ollama ha restituito errori HTTP 500 intermittenti (2 su 229 con `9b`, 22 su 229 con `4b`); le chiamate fallite sono escluse dal denominatore come previsto da `run_verifier_eval.py`. Lettura: su `qwen3.5:9b`, `v2` migliora precisione (+1.3%), specificita' (+2.1%) e soprattutto il controllo decisivo `states_missing` (da 7/10 a **9/10**) senza perdere richiamo; su `qwen3.5:4b` il guadagno di richiamo resta modesto (limite di capacita' del 4B). Il default resta `v1` finche' Nicolò non decide se passare a `v2` dopo una prova end-to-end sulla suite PMI con `9b`.

### Vettori + verifica con `qwen3.5:9b` sulla suite PMI, prompt `v1` e `v2` (28 dicembre 2026)

La prova sulle risposte complete che mancava. Stesse 178 domande, `embeddinggemma:latest`, reranker spento, Ollama 0.40.25 su una Radeon RX 6700 XT.

```powershell
$env:ERMES_EMBED_MODEL_ID="embeddinggemma:latest"; $env:ERMES_EVIDENCE_VERIFIER_MODEL="qwen3.5:9b"; $env:ERMES_EVIDENCE_VERIFIER_PROMPT="v1"   # poi "v2"
.\.venv-ermes\Scripts\python.exe evaluation/run_library_eval.py --suite pmi --semantic --verify
```

| | Parole chiave (default) | Vettori | Vettori + 4B `v1` (29 nov) | **Vettori + 9B `v1`** | Vettori + 9B `v2` |
|---|---|---|---|---|---|
| passate | 109 | 128 | 123 | **152** | 148 |
| dirette | 0.953 (61/64) | 1.000 (64/64) | 0.922 (59/64) | **1.000** (64/64) | 1.000 (64/64) |
| parafrasi | 0.588 (40/68) | 0.912 (62/68) | 0.294 (20/68) | **0.691** (47/68) | 0.662 (45/68) |
| astensione | 0.174 (8/46) | 0.043 (2/46) | 0.957 (44/46) | **0.891** (41/46) | 0.848 (39/46) |
| citation coverage | 0.962 | 1.000 | 0.614 | 0.871 | 0.871 |
| durata della corsa | 1 s | 7 min | 16 min | 17 min | 18 min |

| etichetta | 9B `v1` | 9B `v2` |
|---|---|---|
| trap | 18/21 | 17/21 |
| out_of_domain | 14/15 | 13/15 |
| cross_library | 10/11 | 10/11 |
| colloquial | 32/49 | 29/49 |
| multi_doc | 44/52 | 44/52 |
| numeric | 7/11 | 8/11 |
| email | 5/6 | 5/6 |

Controlli: ricerca per vettori usata in 178 domande su 178 in entrambe le corse, nessuna verifica saltata. Un primo tentativo e' stato scartato: Ollama e' stato chiuso dopo circa 13 minuti da un altro lavoro in corso sullo stesso PC, che fermava tutti i processi `ollama`: non e' un difetto di Ollama ne' del modello. Le due corse valide hanno fatto 1026 chiamate di generazione senza errori. Gli errori 500 dell'11 settembre (`.env.example`) sono un episodio diverso e non sono stati riprodotti. Una corsa `v1` di fine novembre, non pubblicata perche' 8 domande erano ricadute sulle parole chiave, dava dirette 1.000, parafrasi 0.662, astensione 0.870: fra due corse ballano una o due domande.

Lettura:
- **Il modello conta piu' del prompt.** Passando da 4B a 9B le parafrasi salgono da 20 a 47 su 68 e nessuna domanda diretta si perde, con 3 astensioni corrette in meno.
- **`v2` non migliora le risposte complete**, anche se era leggermente migliore sulle singole coppie: 148 domande contro 152. La differenza e' vicina all'oscillazione fra due corse, quindi non dimostra che `v2` sia peggiore; non c'e' pero' motivo di adottarlo.
- **Che cosa resta sbagliato.** Con `v2` 23 parafrasi falliscono e in 17 non resta alcuna citazione: il verificatore scarta il passaggio giusto quando la domanda racconta un caso ("Ho perso lo scontrino del ristorante, me lo rimborsano lo stesso?") invece di chiedere la regola. Quattro astensioni sbagliano con entrambi i prompt.

Regola di decisione (passo 0.3), astensione >= 0.9 e dirette >= 0.95: dirette **si'**, astensione **no** per una domanda (41 su 46, ne servono 42). **Nessun default cambia.** E' comunque la combinazione migliore misurata su questa suite.

Senza scheda grafica (Ollama forzato sul processore, Ryzen 9 7900X a 12 core), il solo controllo di tre passaggi costa 4,2 s con il 9B e 3,3 s con il 4B (mediana di 4 domande). Un PC da ufficio sara' piu' lento, di quanto non e' misurato.

Dal 28 dicembre gli installatori offrono questa combinazione come scelta esplicita ("Qualita' migliore", `scripts/configure_ai.py --modo qualita`). Il default resta senza modelli.

Non misurato: `qwen3.5:9b` con il reranker `bge-reranker-v2-m3`, i documenti di un'azienda vera. Il corpus e le domande sono scritti da noi.

### Modelli recenti e modelli decisori come verificatori (29 dicembre 2026)

I modelli "decisori" non scrivono: danno in un solo passaggio la probabilita' di un si'. Ermes li riconosce dalle capacita' dichiarate da Ollama (0.35 o successivo) e usa `/v1/systemone`. La soglia, 0,5, e' stata fissata prima della misura. Ollama 0.40.25, Radeon RX 6700 XT, embeddinggemma, reranker spento, prompt `v1` per i modelli che scrivono.

Le 229 coppie di `verifier_cases.json`, una chiamata alla volta:

| Modello | accuratezza | richiamo | specificita' | states_missing | durata |
|---|---|---|---|---|---|
| **`nemotron-3.5-decision:8b`** | **0.952** | **0.985** | 0.907 | 6/10 | 381 s |
| `gemma4:12b` | 0.904 | 0.879 | 0.938 | 8/10 | 329 s |
| `qwen3.5:9b` | 0.882 | 0.886 | 0.876 | 8/10 | 165 s |
| `granite4.2:8b` | 0.795 | 0.659 | 0.979 | 10/10 | 129 s |
| `granite4:tiny-h` (MoE) | 0.690 | 0.674 | 0.711 | 4/10 | 298 s |

La riga di Nemotron viene da uno script di prova con la stessa richiesta poi entrata in `core/evidence_verifier.py`. `gpt-oss:20b` (MoE) non e' misurabile: ragiona anche con `think: false` e non risponde entro i token previsti. `pplx-decider-flash:4b` richiede MLX e non gira su Windows.

Le 178 domande della suite PMI, stesso giorno e stesso codice:

```powershell
$env:ERMES_EMBED_MODEL_ID="embeddinggemma:latest"; $env:ERMES_EVIDENCE_VERIFIER_MODEL="nemotron-3.5-decision:8b"   # poi "qwen3.5:9b"
.\.venv-ermes\Scripts\python.exe evaluation/run_library_eval.py --suite pmi --semantic --verify
```

| | Vettori + `qwen3.5:9b` | **Vettori + `nemotron-3.5-decision:8b`** |
|---|---|---|
| passate | 152 | **167** |
| dirette | 1.000 (64/64) | 1.000 (64/64) |
| parafrasi | 0.691 (47/68) | **0.882** (60/68) |
| astensione | 0.891 (41/46) | **0.935** (43/46) |
| citation coverage | 0.871 | 0.947 |
| colloquial | 32/49 | 41/49 |
| trap | 18/21 | 20/21 |
| cross_library | 10/11 | 9/11 |
| durata della corsa | 314 s | 693 s |

Controlli: vettori usati in 178 domande su 178, nessuna verifica saltata. Nemotron guadagna 17 domande e ne perde 2 che `qwen3.5:9b` passava ("Quanto vale il buono pasto?" e il file delle buste paga mandato per errore).

Regola di decisione (passo 0.3), astensione >= 0.9 e dirette >= 0.95: **rispettata, per la prima volta su questa suite**. Il default resta comunque senza modelli: accendere la verifica richiede un modello da scaricare, e questa scelta spetta a Nicolò.

Limiti: una sola corsa per modello; corpus e domande scritti da noi; circa il doppio del tempo e 8,9 GB da scaricare; tempi senza scheda grafica non misurati; peggiore quando il passaggio dichiara che l'informazione manca. Licenza del modello: OpenMDW 1.1.

### La risposta scritta, non solo la citazione (1 gennaio 2027)

Le misure sopra contano se il passaggio giusto viene trovato. Qui si legge la risposta che vede la persona, chiesta all'API con le impostazioni di "Qualita' migliore" (`qwen3.5:9b` scrive e verifica, `embeddinggemma`, Radeon RX 6700 XT da 12 GB).

**Difetto trovato.** Chi scriveva lasciava ragionare il modello: su 30 domande (una ogni sei), 17 risposte su 18 superavano i 60 secondi e la persona vedeva solo gli estratti. Ora il ragionamento e' spento, come gia' nel verificatore.

**Spegnerlo non bastava.** Il modello concludeva anche il contrario del passaggio citato ("Posso collegare una chiavetta USB?" -> "Si'"). Tre modi di scrivere, letti sugli stessi passaggi: quello di prima; regola e poi conclusione (la conclusione aggiungeva errori); solo la regola del documento. Adottato il terzo, solo per i modelli locali: i provider cloud non sono misurati.

Le 178 domande della suite PMI con il modo adottato, giudicate a mano:

| | giuste | sbagliate | "non trovo" |
|---|---|---|---|
| dirette (64) | 64 | 0 | 0 |
| parafrasi (68) | 42 | 4 | 22 |
| senza risposta (46) | 42 | 4 | - |

Tempo mediano delle risposte 2,5 s, massimo 5,2 s. Sulle 52 domande storiche, non usate per scegliere fra i tre modi, quello di prima sbagliava una risposta ("posso pubblicarla subito?" -> "Si'"), quello adottato nessuna; "Scrivi frasi complete" e' stato aggiunto dopo quella lettura.

Limiti: un solo lettore, non alla cieca; 8 richieste ripetute per connessioni locali cadute su questo PC; documenti e domande scritti da noi. Con `nemotron-3.5-decision:8b` come verificatore i due modelli non stanno insieme in 12 GB e si ricaricano a ogni domanda: circa 33 s, corsa interrotta dopo 56 domande, risposte non giudicate.

### Confronto con AnythingLLM (1 gennaio 2027)

Stessi documenti, stesse 178 domande, stesso modello che scrive (`qwen3.5:9b`), stessi vettori (`embeddinggemma`), stesso PC. AnythingLLM 1.21.0 in Docker, modalita' "query" e impostazioni predefinite. Ogni risposta letta a mano con una regola scritta prima di leggere le risposte complete di Ermes.

| | Ermes | AnythingLLM |
|---|---|---|
| dirette (64): giuste | 64 | 64 |
| parafrasi (68): giuste | 42 | **48** |
| parafrasi: regola giusta accanto a un'affermazione falsa | 0 | 12 |
| parafrasi: sbagliate | 4 | 8 |
| parafrasi: "non trovo" | 22 | 0 |
| senza risposta (46): lo dice | **42** | 3 |
| senza risposta: lo dice, ma poi suppone | 0 | 1 |
| senza risposta: risponde lo stesso | 4 | 41 |
| senza risposta: interrotta | 0 | 1 |

AnythingLLM risponde a piu' domande fatte a parole proprie. Ermes rinuncia di piu', ma quando la risposta non c'e' lo dice: l'altro, per esempio, ha risposto "10 tentativi" a una domanda sul blocco dell'account di cui i documenti non parlano.

**Perche' non va letto come una classifica generale:**

- Documenti e domande sono nostri, ed Ermes e' stato sviluppato e corretto su questa suite, anche lo stesso giorno: e' un vantaggio. Prima di quella correzione, con le stesse impostazioni, quasi tutte le risposte scritte di Ermes ricadevano sugli estratti.
- Un solo lettore, che sapeva quale programma aveva risposto.
- AnythingLLM e' stato provato come si installa; con un altro prompt, un altro modello o altre soglie puo' andare diversamente. Ermes e' con "Qualita' migliore", che va scelta: appena installato, senza modelli, rifiuta solo 8 domande su 46.
- 16 risposte di AnythingLLM si interrompevano per il limite di 8192 token messo da noi: rifatte con 16384, una si interrompe ancora.
- I tempi non sono confrontati: AnythingLLM lascia ragionare il modello, Ermes no.

### Quando Ermes rinuncia e la risposta c'era (1 gennaio 2027)

Delle 22 parafrasi "non trovo" della corsa finale, in 17 il verificatore (`qwen3.5:9b`) scarta tutti i passaggi; nelle altre 5 rinuncia chi scrive. Fra i passaggi scartati quello giusto c'era in 14 casi su 17 (2 su 2 sulle 52 domande storiche).

**Provato e non adottato:** prima di rinunciare, far riscrivere la domanda come regola generale e riverificare. Suite PMI: parafrasi da 47 a 51 su 68, domande senza risposta da 41 a 40 su 46, circa 2 secondi in piu' a ogni rinuncia. Sulle 52 storiche: parafrasi ferme a 18 su 20, rifiuti corretti da 16 a 15 su 16. Guadagno vicino all'oscillazione fra due corse, e una risposta sbagliata in piu' in entrambe le prove.

**Adottato:** la rinuncia resta una rinuncia, ma un avviso nomina le sezioni trovate. Le misure sopra non cambiano, perche' stato, risposta e citazioni sono gli stessi. Limite: l'avviso compare anche quando la risposta non c'e' davvero, e li' le sezioni nominate non servono; per questo dice "potrebbero parlarne".
