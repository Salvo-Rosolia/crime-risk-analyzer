# Backend — Crime Risk Analyzer

API e logica di dominio del sistema: query geospaziali, ragionamento ontologico
(SPARQL) e pipeline RAG con ragionamento LLM. L'app FastAPI carica l'ontologia RDF
in memoria all'avvio ed espone gli endpoint `GET /health`, `GET /cities`,
`GET /poi-types`, `GET /geocode`, `POST /analyze`, `POST /analyze/narrative`,
`POST /analyze/baseline` e `POST /analyze/poi`. L'area da analizzare arriva in
una di due modalità, mai entrambe (422 altrimenti): un cerchio disegnato sulla
mappa (centro `{lat, lon}` + `radius_m`), che `resolve_circle` traduce in un
bounding box circoscritto, oppure i due campi `city` + `zone`, che
`resolve_zone` geocodifica con Nominatim (zona non trovata → 422). Col cerchio
l'etichetta città/zona viene dal reverse geocode del centro (solo per
display/narrativa — un fallimento non blocca mai l'analisi); con città + zona
l'etichetta è il testo digitato. L'analisi di zona è divisa in due fasi:
`POST /analyze` esegue la pipeline dei dati sull'area (bbox → POI OSM via Overpass →
mapping OSM→TERMINUS → query SPARQL dei rischi → grounding → filtro per raggio,
solo col cerchio) e
risponde subito con `narrative: null`, mentre `POST /analyze/narrative` genera il
testo con l'LLM sullo stesso contesto — così mappa e lista non aspettano la
latenza del provider. `POST /analyze/poi` fa lo stesso per il singolo punto
selezionato; `POST /analyze/baseline` è la variante senza LLM usata per l'ablation
(accetta `poi_type` ma non `question`, mentre `POST /analyze/narrative` accetta
`question` ma non `poi_type`: asimmetria fra i due bracci del confronto accettata
e documentata, #263). `poi_type` è testo libero: si accettano il nome della classe
TERMINUS o la sua etichetta italiana, senza distinzione di maiuscole e con spazi,
underscore e apostrofi tipografici equivalenti (`bank`, `Banca`,
`railway_station`), e il filtro riceve sempre la classe canonica; vuoto = nessun
filtro, un tipo non riconosciuto dà 422
(`{"error_code": "poi_type_unrecognized", "message": ...}`) invece di una lista
vuota. `GET /poi-types` restituisce l'elenco dei tipi accettati
(`[{"ontology_class": "Bank", "label_it": "Banca"}, ...]`): le classi che il
mapping OSM→TERMINUS può produrre, ordinate per etichetta italiana. È l'elenco del
set attivo della sessione (`X-Session-Id`), lo stesso su cui è validato `poi_type`;
con header assente o malformato, sessione senza set o scaduta ripiega sul set di
default. Mai 410 `expired_sources` né 422, e non rinnova il TTL della sessione
(#463). I body delle richieste di `/analyze*` sono rigidi: un campo sconosciuto o col vecchio nome (es. `tipo_poi`) dà 422 `{"error_code": "unknown_field", "message": ...}` con il campo nominato (#572). `GET /geocode`
è un forward-geocode indipendente dal contratto di ricerca: serve solo la casella
"vai a un luogo" del frontend (ricentra la mappa, non seleziona un'area da
analizzare). I moduli di supporto —
geocoding, client Overpass, mapping OSM→ontologia, executor SPARQL, client LLM
provider-agnostico e pipeline RAG — sono cablati dall'orchestratore.

## Requisiti

- Python 3.11+ (la macchina di sviluppo usa 3.12, fissato in `.python-version`)
- [`uv`](https://docs.astral.sh/uv/) per ambiente, dipendenze e lockfile

## Setup

```bash
# dalla cartella backend/
uv sync
```

`uv sync` crea il virtualenv `.venv`, installa runtime + dev dependencies dal
`uv.lock` e installa il package `crime_risk_analyzer` in editable mode.

## Avvio

```bash
uv run uvicorn crime_risk_analyzer.main:app --reload
```

L'app espone, tra gli altri, `GET /health` → `{"status": "ok", "ontology_triples": <n>}`,
`GET /cities` (città suggerite per l'autocomplete del campo città, non un vincolo)
e `GET /geocode?query=...` → `{"lat": <float>, "lon": <float>}` (forward-geocode di un
luogo libero, per la casella "vai a un luogo" del frontend — 404 se non trovato,
422 se la query è vuota o di soli spazi).

## Resilienza di Overpass

Overpass è un servizio pubblico gratuito e risponde spesso 502/504 sotto carico.
`POST /analyze` prova fino a 4 volte, con un tetto complessivo di 90 s (il caso
peggiore dichiarato). Ogni ritentativo passa a un endpoint non ancora provato in
quella richiesta: prima `overpass-api.de`, poi i mirror di `OVERPASS_FALLBACK_URLS`
(lista JSON di URL https; default due istanze pubbliche; `[]` disabilita il
failover e i tentativi ripetono l'endpoint principale). Un tentativo viene ripetuto
su timeout, 429/5xx, errore di connessione o risposta 200 interrotta, con pause
brevi e un piccolo jitter casuale. Una risposta interrotta (query troppo pesante)
ha un solo ritentativo: girare sui mirror non la risolverebbe.

Se tutti i tentativi falliscono la risposta è `503` con
`error_code: overpass_unavailable`. Il messaggio invita a riprovare tra poco solo
se il guasto è transitorio (carico, timeout, rete); per errori come 400/403/404 il
messaggio non lo fa. Il motivo tecnico e l'host dell'ultimo endpoint provato
restano nel log.

Riproducibilità: i dati di un mirror possono differire leggermente da quelli del
principale (stato OSM diverso). Quando risponde un mirror il backend lo scrive nel
log come warning. Per la valutazione e per gli snapshot vale `OFFLINE_RETRY`, che
non usa mai i mirror e registra in `OsmCut` l'endpoint che ha risposto; anche
`capture_city` non li usa, per non alterare la metrica `switch_ms`.

## Fonti dell'utente (`/sources`)

L'utente può sostituire le fonti di default (ontologia, tabella OSM, dati statistici,
tabella hazard, confini) con un proprio set, valido per la sessione. La sessione è
quella dell'header `X-Session-Id` (token scelto dal client, 32-128 caratteri
`A-Za-z0-9_-`, con almeno 10 caratteri distinti; formato errato = 422).

Anche la cache del contesto di zona (riusata dalla seconda fase di `/analyze/narrative`
e da `/analyze/poi`) è per sessione. Senza `X-Session-Id` non viene usata: ogni richiesta
ricostruisce il contesto da Overpass, così due client anonimi non si sovrascrivono a
vicenda (409 spurio). Il frontend invia sempre l'header.

| Rotta | Scopo | Header | Esiti |
|---|---|---|---|
| `POST /sources` | Carica i file (multipart: `ontology`, `osm_table`, `data`, `hazard_table`, facoltativo `boundaries`; campi `namespace`, `hazard`, `critical_event`, `performer`, `vulnerability`), li controlla e, se validi, attiva il set. Sostituisce il precedente | `X-Session-Id` obbligatorio | 200 stato; 422 `invalid_sources` (rapporto completo dei problemi, il set attivo resta); 413 `request_too_large` (`Content-Length` oltre il tetto); 503 `upload_busy` (troppi caricamenti in corso, `Retry-After: 5`); 400 o 422 se il multipart non è conforme (file obbligatori assenti, troppi file o campi) |
| `POST /sources/example` | Attiva il set di esempio, senza caricare file. Sostituisce il precedente | `X-Session-Id` obbligatorio | 200 stato |
| `GET /sources` | Stato: `default`, `active` (con riepilogo e secondi alla scadenza) o `expired`. Non rinnova la scadenza | `X-Session-Id` facoltativo | 200 stato |
| `DELETE /sources` | Torna alle fonti di default (idempotente) | `X-Session-Id` obbligatorio | 200 stato |
| `GET /sources/templates/{name}` | Scarica un modello da compilare (intestazione e poche righe di esempio; CSV con `;` e UTF-8 con BOM, oppure Turtle per l'ontologia); `name` è `osm_table`, `data`, `hazard_table` o `ontology` | nessuno | 200 `text/csv` (`modello_<name>.csv`) o `text/turtle` (`modello_ontology.ttl`); 422 se `name` è sconosciuto |

Il set scade dopo `SOURCES_SESSION_TTL_SECONDS` dall'ultimo uso. Le rotte di analisi
(`POST /analyze`, `/analyze/narrative`, `/analyze/baseline`, `/analyze/poi`) lavorano
sul set della sessione; se è scaduto rispondono 410
`{"error_code": "expired_sources", "message": ...}` invece di analizzare sul default.
Con header assente o malformato, o senza un set, analizzano sul default.

## Formati su disco (chiavi in inglese, #569)

I record di run, gli snapshot POI, le config degli esperimenti, i file ISTAT
(`offences.json`, `places.json`) e le tabelle delle fonti usano chiavi e valori
in inglese; il codice legge solo quelli. I file scritti col vecchio formato
italiano si convertono una volta con lo script di migrazione (idempotente, riconosce
i file dal contenuto e non tocca i report derivati, da rigenerare):

```
uv run python -m scripts.migrate_disk_formats --input DIR --output DIR_NUOVA
uv run python -m scripts.migrate_disk_formats --input DIR --in-place [--dry-run]
```

Con `--output` l'input non viene mai modificato: per un archivio di run, migra una copia.

## Variabili d'ambiente rinominate (#574)

`ISTAT_SCELTA_MODELLO` si chiama ora `ISTAT_MODEL_SELECTION` (campo `istat_model_selection`
in `Settings`). Nessun alias: il vecchio nome viene ignorato in silenzio, quindi chi
lo aveva impostato (in `.env` o nell'ambiente di deploy) deve rinominarlo.

## Test

```bash
uv run pytest
```

## Quality gate

```bash
uv run ruff format .          # formattazione
uv run ruff check --fix .     # lint
uv run pyright                # type check (strict)
uv run pytest                 # test
```

## Struttura

```
backend/
├── pyproject.toml        # progetto + dipendenze (uv) + config ruff/pyright/pytest
├── .python-version       # interprete pinnato (3.12)
├── src/
│   └── crime_risk_analyzer/        # package applicativo (src-layout)
│       ├── __init__.py             # __version__
│       ├── main.py                 # create_app() + app + endpoint (/health, /cities, /geocode, POST /analyze, POST /analyze/narrative, POST /analyze/baseline, POST /analyze/poi) + CORS + lifespan
│       ├── analyze_narrative.py    # le due fasi dell'analisi di zona: dati subito (run_analysis_fast) + narrativa a parte (run_zone_narrative)
│       ├── poi_narrative.py        # narrativa del singolo POI selezionato (run_poi_narrative)
│       ├── area_search.py          # risolve l'area (cerchio centro+raggio oppure città+zona) in un GeoSource + l'etichetta città/zona (reverse geocode nel cerchio, testo digitato in modalità zona)
│       ├── config.py               # Settings (env, pydantic-settings)
│       ├── context_fingerprint.py  # impronta della lista POI di un contesto di zona (identità, non misura)
│       ├── errors.py               # errori di dominio + mappatura errore → HTTP
│       ├── ontology.py             # caricamento ontologia RDF in memoria (rdflib)
│       ├── ontology_materialize.py # materializzazione offline OWL → Turtle (tool one-shot)
│       ├── ontology_namespaces.py  # IRI/namespace TERMINUS (single source of truth)
│       ├── geocoding.py            # geocoding forward/reverse (Nominatim) + bbox della zona
│       ├── overpass_client.py      # client Overpass per POI OSM
│       ├── orchestrator.py         # cabla la pipeline: layer RAG + contratto della response (/analyze/baseline via run_baseline; run_analysis = percorso sincrono completo, ormai solo per la valutazione) + il braccio di ablazione con prompt senza ontologia (run_no_ontology_prompt, solo valutazione)
│       ├── sparql_module/          # mapping OSM → TERMINUS + executor SPARQL (rischi via OWL restriction)
│       ├── llm/                    # client LLM provider-agnostico (Claude/Groq)
│       ├── rag/                    # pipeline RAG: retrieval, grounding, generation
│       ├── i18n/                   # vocabolario controllato EN → IT dell'ontologia TERMINUS
│       ├── eval/                   # harness di valutazione, metriche e CLI (python -m crime_risk_analyzer.eval)
│       └── models/                 # modelli dati condivisi (geo, risk, vocab)
├── ontology/             # ontologia RDF, query SPARQL, mapping OSM — file NON versionati (zona ghost)
├── data/                 # dataset e modelli pesanti — NON versionati (zona ghost)
└── tests/                # test automatici (pytest)
```
