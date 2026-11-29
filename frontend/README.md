# Frontend — Crime Risk Analyzer

UI dell'analizzatore di rischio: mappa interattiva (Leaflet), schede di rischio con
livelli di _confidence_ e citazioni SPARQL. App **Angular 20** standalone con
_signals_, generata con Angular CLI 20.3.

## Requisiti

- Node.js 24.18.x (vedi `.nvmrc`)
- npm

```bash
npm install
```

## Sviluppo

```bash
npm start
```

Avvia il dev server su `http://localhost:4200/` con ricarica automatica. Lo script usa
`--proxy-config proxy.config.json` per inoltrare le chiamate API al backend FastAPI
durante lo sviluppo.

## Build

```bash
npm run build
```

Compila il progetto in `dist/` (build di produzione ottimizzata di default).

## Test

I test unitari girano con **Jest** (preset `jest-preset-angular`):

```bash
npm test
```

## Quality gate

```bash
npm run lint            # ESLint (ng lint)
npm run test:coverage   # test unitari (Jest) con coverage + soglia (coverageThreshold)
```

`npm test` (senza `--coverage`) resta utile per il loop di sviluppo rapido, ma non applica
la soglia di coverage: usa `npm run test:coverage` prima di aprire una PR, è lo stesso
comando che gira in CI.

## Vulnerabilità accettate (`npm audit`)

Stato al 2026-11-29: `npm audit --omit=dev` dà 0 vulnerabilità (nessuna nelle dipendenze di
produzione). `npm audit` sull'intero albero segnala 33 avvisi _moderate_, tutti transitivi
del tooling di sviluppo (Jest e Angular CLI), nessuno high/critical. Si risolvono con
`npm audit fix` (senza `--force`) solo le vulnerabilità che hanno una patch compatibile
con i pin; le restanti sono accettate.

Accettate, perché la correzione richiede un major incompatibile con i pin Dependabot
(cfr. `.github/dependabot.yml`, PR #178 e #179):

- `glob` 9–14.0.1 (GHSA-3g3m-2fjr-6pw4) e `minimatch` 7–11.0.0 (GHSA-g3hv-75wg-m249):
  trascinano ~31 pacchetti (`test-exclude`/`babel-plugin-istanbul` di Jest;
  `pacote`/`cacache`/`sigstore`/... di `@angular/cli`). Il fix passa da `@angular/cli` 22
  (Angular 20 è pinnato) o da major di glob/minimatch con API diverse, che i pacchetti a
  monte non supportano.
- Impatto: gli avvisi richiedono pattern glob o input controllati da un attaccante; qui girano
  solo in locale/CI su file del repo. Nulla viene servito né incluso nel bundle.

Da rivalutare con il prossimo upgrade di Angular (audit indica `@angular/cli` 22 come fix;
si tolgono allora gli `ignore` in `dependabot.yml`) o se esce un Jest che aggiorni
`test-exclude`.

## Struttura

```
frontend/src/app/
├── core/                 # layer applicativo puro e testabile
│   ├── models/           # contratto dati /analyze, tipi FSM, Action union
│   ├── state/            # macchina a stati pura (transition) + signal store
│   ├── api/              # ApiService (HttpClient) con fallback su cache demo
│   ├── confidence.ts     # livelli di confidence, colore pin, copertura
│   └── ui-helpers.ts     # funzioni pure di derivazione/validazione UI
└── ...                   # componenti e mappa Leaflet (in arrivo)
```

## Risorse

Documentazione Angular CLI: [angular.dev/tools/cli](https://angular.dev/tools/cli).
