---
name: align-to-template
description: Use when asked to align, update, or migrate an existing FastAPI + Jinja2/HTMX + redberry-webkit project to redberry-webapp-template — phrases like "allinea questo progetto al template", "porta X sul template", "aggiorna il progetto al template". Drives alignment via `copier update` (safe 3-way merge) plus a reviewed diff for drift the template never touched — never a blind file overwrite.
---

# Align to Template

Guida un allineamento completo di un progetto esistente a `redberry-webapp-template`
(FastAPI + Jinja2/HTMX, chrome/auth/config/metriche da `redberry-webkit`).

**Perché questa skill esiste, e perché questa versione**: la v1 usava
`scripts/align_to_template.py` per generare una skeleton fresca e poi **sostituiva
integralmente** i file "owned dal template" (main.py, Dockerfile, docker-compose*,
login.html, script). Testata su un progetto reale (`news_scraper`), quella
sostituzione ha cancellato 316 righe di route applicative da `app/main.py` e
personalizzazioni Docker legittime e necessarie (`shm_size` per Playwright, volume
`./debug`) — nessuno di questi file è mai puro boilerplate in un progetto maturo.
"Sostituzione integrale" è l'errore opposto a quello che la skill doveva risolvere:
non lascia più pezzi vecchi indietro, ma distrugge lavoro legittimo. **Non farlo mai più.**

## Prima di tutto: webkit < 0.22.0

Un progetto sul pin webkit < 0.22.0 (app su `create_app(AppSpec(...))`, `app/core.py`, `app/ui/`, `scripts/set_password.*`)
non si allinea con `copier update`: passare al framework dichiarato (`WebkitApp`, `app/main.py`) è una riscrittura,
e la decide il proprietario. Segui "Upgrading to 0.22.0" nel CHANGELOG di redberry-webkit.

Finché il proprietario non decide, il progetto resta sul suo template vecchio:

```
copier update --trust --defaults --vcs-ref v0.3.19
```

Mai l'ultimo tag: cancellerebbe `app/core.py`, `app/ui/` e gli script delle password.

## I due meccanismi, in ordine — non intercambiabili

1. **`copier update`** — merge a 3 vie basato su `.copier-answers.yml`: confronta
   template-alla-generazione vs template-attuale vs stato-attuale-del-progetto.
   Applica solo ciò che il template ha davvero cambiato; lascia intatto tutto il
   resto, comprese le personalizzazioni dentro file "owned dal template". Dove non
   riesce a mergiare automaticamente, lascia conflict marker (`<<<<<<<`) — mai
   silenzio. **Questo è il meccanismo primario, sempre da provare per primo.**
2. **`scripts/align_to_template.py`** — genera una skeleton fresca con le risposte
   del progetto e confronta. Serve solo per **visibilità**: trova drift che il
   template non ha mai toccato (il progetto si è allontanato dalle convenzioni per
   conto suo) o file completamente mancanti/aggiuntivi. **Non scrive mai nulla da
   solo.** Ogni riga del suo report è materia di revisione manuale, mai di
   sostituzione automatica.

## Input

`args`: `<path-progetto>`

Le risposte Copier (`app_name`, `app_slug`, `has_api`, `default_port`, `github_owner`)
si leggono da `.copier-answers.yml` del progetto — non inventarle. Se il file manca,
vedi passo 5.

## Passi

### 0. Sicurezza — sempre prima di toccare qualunque file

`git status` sul progetto target. Se ci sono modifiche non committate, `git stash
push -u` prima di procedere (recuperabile, mai perso). Non chiedere conferma per lo
stash stesso — è reversibile — ma se lo stash contiene lavoro sostanziale, segnalalo
esplicitamente all'utente prima di continuare.

### 1. `copier update` — passo primario

Verifica che il progetto abbia `.copier-answers.yml` (se manca, vedi passo 5 prima
di procedere). Poi, dalla root del progetto target (copier è nel venv del template:
`C:/redberry/src/redberry-webapp-template/venv/Scripts/copier.exe`):

```
copier update --trust --defaults
```

Se il template locale (questo repo) non è ancora taggato/pushato con le modifiche
che vuoi propagare, punta temporaneamente `_src_path` in `.copier-answers.yml` del
progetto target al path locale del template (path Windows con `/`, es.
`C:/redberry/src/redberry-webapp-template` — **non** notazione mingw
`/c/...`, **non** `file://`: entrambe falliscono con `ValueError: Local template
must be a directory` su questo setup) e usa `--vcs-ref=<tag locale>` (o `HEAD`) per
non confrontare contro l'ultimo tag remoto. Copier rifiuta un working tree sporco
("Destination repository is dirty"): committa il cambio di `_src_path` in un commit
temporaneo, esegui l'update, poi `git add` dei file in conflitto risolti, ripristina
`_src_path` al valore originale (remote GitHub) e `git reset --soft HEAD~1` per
fondere il commit temporaneo nel commit finale — mai lasciarlo puntato al path locale.

Risolvi eventuali conflict marker leggendo entrambi i lati — mai accettare un lato
alla cieca. Tipico: lo scope del banner/`api_tokens_field` (`"/api/v1/*"` nel
template) va tenuto quello reale del progetto.

I test che `copier update` aggiunge a `tests/test_main.py` possono duplicare test
già scritti a mano dal progetto: cerca il duplicato e tieni il più completo (di
solito quello del template), mai due test per la stessa cosa.

### 2. `align_to_template.py` — visibilità sul resto

Dal template (legge le risposte da `.copier-answers.yml` del progetto):

```
venv/Scripts/python.exe scripts/align_to_template.py <path-progetto> --report <scratchpad>/align_report.md
```

Il report ha 4 sezioni (owned-divergenti, comuni-divergenti-attesi, solo-nel-target,
solo-nello-skeleton). **Nessuna sezione autorizza una scrittura automatica.** Per
ogni file segnalato, diff riga per riga contro la skeleton:

- Sezione "owned divergente" dopo `copier update`: la divergenza residua è quasi
  certamente personalizzazione legittima (route applicative in `app/main.py`,
  config Docker specifiche) — verificalo leggendo il diff, non assumerlo.
- Se il diff mostra un pattern del template rimasto vecchio o riscritto a mano,
  quella è materia di porting mirato: modifica solo l'hunk, mai il file intero.
  Esempi: valore di riserva diverso da quello del template
  (`get_int("REFRESH_INTERVAL", 30)` vs `5`), commenti di `.env.example`/README
  superati dal codice, righe di `static/app.css` che il template ha già.
- **Divergenza presente in più progetti** (stessa riga riscritta a mano in N
  progetti) → la correzione va alla radice, nel template (o in `redberry-webkit`
  se è codice condiviso), poi si porta nei progetti. Mai solo nel progetto corrente.
- File "solo nel target" → business logic reale (porta se serve) vs file di
  lavoro/meta del progetto (lascia stare, verifica solo che non duplichi qualcosa
  che il template o il webkit offrono già).
- File "solo nello skeleton" → valuta se il progetto ne ha bisogno
  (`app/libs/example.py` e il suo test sono placeholder: assenti = ok).
- `AGENTS.md`/`README.md`: rileggi le parti specifiche del progetto contro il
  codice attuale — frasi superate (comportamento cambiato, script mancanti
  nell'elenco) vanno corrette.

Se un file non è chiaramente classificabile, chiedi all'utente — non indovinare.

### 3. Checklist finale — meccanica, non a memoria

Questo passo non è opzionale e non si spunta "a occhio": ruff/mypy/pytest
verificano che il codice giri, non che sia coerente con template e webkit.

**3a. Grep meccanico (esegui sempre, riporta ogni hit prima di ignorarlo).** Tre gruppi: (1) per ogni progetto;
(2) modello vecchio, solo per i progetti su webkit < 0.22.0 (sparisce con la riscrittura nel framework); (3) framework,
solo per i progetti già su `WebkitApp`.

**(1) Ogni progetto:**

```bash
# colori: niente hex nel codice UI né in static/app.css (usa i token var(--...) del
# webkit); eccezioni legittime: rendering grafici (matplotlib), template PDF
grep -rnE "#[0-9A-Fa-f]{3,6}" app/ static/app.css --include=*.py --include=*.html --include=*.css

# NiceGUI è legacy: nessun import/dipendenza nei progetti dal template
grep -rni "nicegui" app/ requirements.txt

# chrome del webkit mai ridefinito in static/app.css (solo regole di progetto)
grep -nE "^\.(wk-|topbar|sidebar|nav)" static/app.css

# docker.md — env_file: è vietato (bind-mount + ENV_FILE)
grep -n "env_file:" docker-compose*.yml

# docker.md — named volumes invece di bind mount (nome senza ./ o /)
grep -nE "^\s+- [a-zA-Z_-]+:/[a-z]" docker-compose*.yml

# docker.md §7 — TZ deve essere in environment: su entrambi i compose
grep -L "TZ=" docker-compose.yml docker-compose-dev.yml

# uvicorn.md §2 — workers mai passato esplicitamente
grep -rn "workers=" app/ Dockerfile docker-compose*.yml

# /docs, /redoc, openapi li gestisce il webkit (gated su DEV): il progetto non li tocca
grep -rn "docs_url\|redoc_url\|openapi_url" app/

# python.md — niente print() fuori da script CLI (scripts/)
grep -rn "print(" app/ --include=*.py

# python.md — timezone: niente datetime.now()/fromtimestamp() bare (senza tz=)
grep -rnE "datetime\.now\(\)|fromtimestamp\([^,)]*\)" app/ --include=*.py

# pin webkit identico a quello del template
grep -h "redberry-webkit" requirements.txt C:/redberry/src/redberry-webapp-template/requirements.txt

# script .sh eseguibili (core.fileMode=false: copier non porta il mode)
git ls-files -s scripts/*.sh   # atteso 100755

# _src_path tornato al remote GitHub
grep -n "_src_path" .copier-answers.yml

# webkit >= 0.20.0: HTMX ed ECharts li serve webkit (/ui/_assets), mai copie in static/ né tag di HTMX
ls static/htmx.min.js static/echarts.min.js 2>/dev/null
grep -rn "_static/htmx\|_static/echarts" app/ tests/

# webkit >= 0.20.0: i test che fanno POST a /ui o /auth/ mandano Sec-Fetch-Site: same-origin
grep -rn "TestClient(" tests/ | grep -v "headers="

# webkit >= 0.20.0: API chiuse senza token, nessun testo che le dica aperte
grep -rniE "API aperte|unauthenticated|empty = open" app/ README.md AGENTS.md .env.example

# webkit >= 0.21.0: body oltre 4 MiB = 413; chi riceve di più imposta max_body_bytes in AppSpec
grep -rnE "MAX_[A-Z_]*(BYTES|MB|SIZE)|UploadFile|max_body_bytes" app/ --include=*.py

# CI presente
ls .github/workflows/ci.yml
```

**(2) Modello vecchio (webkit < 0.22.0, `app = web.app`, `core.py`, `web.*`):** ogni hit va segnalato come
"da riscrivere nel framework", non come divergenza da correggere in place.

```bash
# auth/gate/chrome stanno nel webkit: il progetto non aggiunge middleware, login o AuthManager propri
grep -rn "add_middleware\|middleware(\"http\")\|AuthManager(\|login.html" app/
grep -n "^app = web.app" app/main.py
# token API: solo Depends(web.verify_api_token), mai controlli Authorization a mano
grep -rn "Authorization\|API_TOKENS" app/ --include=*.py | grep -v "api_tokens_field\|open_api_banner"
# pezzi condivisi del webkit, mai riscritti a mano: banner, campi config, errore body JSON
grep -rnE 'class=\\?"(banner|pf-banner|rb-banner)' app/ static/
grep -rn "\"METRICS_RETENTION_DAYS\"\|\"API_TOKENS\"" app/ui/layout.py
grep -rn "invalid request body\|invalid JSON body" app/ --include=*.py
grep -rnE "verify_api_token|api_tokens_field|metrics_retention_field|open_api_banner|AppSpec|create_app" app/ tests/
```

**(3) Framework (webkit >= 0.22.0, `WebkitApp` in `app/main.py`):** ogni hit è una violazione, salvo dove indicato.

```bash
# solo redberry_webkit.framework importato in app/ (nessun hit atteso)
grep -rn "redberry_webkit" app/ tests/ --include=*.py | grep -v "redberry_webkit.framework"
# chiavi framework o di boot non dichiarate dal progetto (nessun hit atteso in app/)
grep -rnE "\"(LOG_LEVEL|UI_RATE_LIMIT|METRICS_RETENTION_DAYS|API_TOKENS|RATE_LIMIT|MCP_[A-Z_]+|NOTIFY_[A-Z_]+|DATA_DIR|HOST|PORT|DEV|TZ)\"" app/
# static/app.css: solo variabili --* dentro :root e :root[data-theme="dark"] (ogni selettore diverso da questi è un hit)
grep -nE "\{" static/app.css
# script delle password: sostituiti da `python -m app set-password` (nessun file atteso)
ls scripts/set_password.* 2>/dev/null
# test: la verifica delle pagine passa da ui_violations (atteso almeno un hit)
grep -rn "ui_violations" tests/
# componenti custom: solo con un "sì" del proprietario e un reason scritto (ogni hit va chiesto)
grep -rnE "CustomComponent|custom\(" app/
# webkit >= 0.26.0: la firma di is_secure_context è cambiata ed è interna al framework (nessun hit atteso)
grep -rn "is_secure_context" app/ tests/
# webkit >= 0.27.0: classi uscite dal catalogo, ui_violations risponde "unknown class" (nessun hit atteso)
grep -rnE "class=[^>]*\b(primary|wk-show)\b" app/ --include=*.py --include=*.html
```

Prima di portare un progetto a webkit 0.20.0 leggere "Upgrading to 0.20.0" nel CHANGELOG di redberry-webkit: senza API_TOKENS le API rispondono 503.

Prima di portare un progetto a webkit 0.21.0 leggere "Upgrading to 0.21.0" nello stesso CHANGELOG: chi riceve upload o allegati oltre 4 MiB deve impostare max_body_bytes, altrimenti risponde 413.

Prima di portare un progetto a webkit 0.26.0 leggere "v0.26.0" nello stesso CHANGELOG: dietro un proxy che non è in TRUSTED_PROXIES il cookie di sessione non è più Secure, una chiave vuota in .env vale il default e un PORT non valido ferma l'avvio.

Prima di portare un progetto a webkit 0.27.0 leggere "v0.27.0" nello stesso CHANGELOG: un `.env` non valido ferma l'avvio, un errore in una pagina risponde con la pagina 500 senza dettagli (sono nel log), un valore con `${...}` non si può salvare da `/ui/config`. Non aprire il `.env` del progetto: lo controlla il proprietario.

Ogni hit va giudicato, non scartato automaticamente: es. hex in un file di
plotting sono legittimi, hex in `pages.py`/`app.css` no. Segnala esplicitamente
cosa hai trovato e perché lo consideri conforme o no — non saltare la riga di output.

**Drift nominale (nomi/struttura diversi ma stesso comportamento) NON è
un'eccezione accettabile.** Lo scopo del template è uniformare tutte le app
che ne ereditano — una funzione propria che fa la stessa cosa di un pezzo del
webkit (`require_api_token` al posto di `web.verify_api_token`, una classe
`.banner` al posto di `wk-banner`, un campo config scritto a mano al posto di
`metrics_retention_field()`) è materia di fix, non di nota a margine. Non
liquidarlo con "funzionalmente equivalente, non lo tocco" — allinealo nello
stesso passo in cui lo trovi.

**3b. Lettura esplicita (contro il codice reale del progetto target, non a memoria):**
- `web-auth.md` → "API routes outside `/ui`", "Trusted proxy / IP resolution"
- `uvicorn.md` §1/§2/§7/§8 → env resolver, entrypoint singolo, shape degli errori,
  metriche per richiesta
- `docker.md` §2/§5/§6/§7 → bind mount, due compose file, TZ, indirizzo bind

Ogni voce va verificata leggendo il file corrispondente.

### 4. Verifica

- ruff check, ruff format --check, mypy app, pytest (venv del progetto, env da
  `C:\redberry\bin\set_env.bat`) — **una sola volta, alla fine**
- Avvio reale e smoke test in browser della golden path (fatto dall'utente)

### 5. Adozione Copier (se `.copier-answers.yml` manca)

Genera una skeleton temporanea con `copier copy` usando le risposte del progetto
(`align_to_template.py --app-name ...`), poi copia `.copier-answers.yml` dalla
skeleton nel progetto target. Da quel momento `copier update` è disponibile per i
prossimi allineamenti.

## Cosa NON fare

- **Non sostituire mai un file per intero** solo perché è nella lista "owned dal
  template" del report — quella lista è solo classificazione per il diff, non
  un'autorizzazione a sovrascrivere.
- Non saltare `copier update` per andare dritti al confronto skeleton-fresca — è il
  meccanismo più sicuro, va sempre provato per primo.
- Non spuntare la checklist del passo 3 senza aver letto il file corrispondente.
- Non inventare le risposte Copier: si leggono da `.copier-answers.yml`.
- Non lasciare `_src_path` puntato al template locale dopo un test/allineamento.
- Non correggere solo nel progetto una divergenza che compare in più progetti.
