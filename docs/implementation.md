# Movie Buddy — Implementation Plan (Phases 0–9)

> Derived from [problemStatement.md](file:///c:/Users/manoj/OneDrive/Documents/MOVIE%20BUDDY/docs/problemStatement.md) and [architecture.md](file:///c:/Users/manoj/OneDrive/Documents/MOVIE%20BUDDY/docs/architecture.md).

## Free Models, Tools & Hard Limits

Every phase must strictly respect the zero-cost and resource constraints below:

| Constraint Area | Approved Free Choice | Hard Limit / Rule |
| :--- | :--- | :--- |
| **Runtime** | Python `3.11` | Pin Python `3.11` for local dev and Render deployment (`runtime.txt` / Render config). |
| **Embeddings** | `fastembed` with `BAAI/bge-small-en-v1.5` (ONNX, 384-dim, MIT licence) | **No PyTorch** and **no `sentence-transformers`** (exceeds 512 MB RAM). |
| **Vector Database** | `chromadb` (local & persistent) | Store index locally on disk; pre-build offline so Render does not embed at boot. |
| **LLM** | Groq free tier (e.g., `llama-3.1-8b-instant` or `llama-3.3-70b-versatile`) | Respect Groq free-tier RPM/TPM/RPD limits: keep prompts compact (`<= 5` candidates), avoid redundant LLM calls, and use deterministic fallback where possible. |
| **Data Source** | `data/movie_buddy_starter_3000.xlsx` only (`3,000` titles, `8,886` watch rows) | **No scraping**, **no live TMDB/JustWatch/IMDb APIs**, **no external datasets**. |
| **Accounts & Privacy** | Stateless chat session | **No user accounts, logins, or watch history**. |
| **Secrets** | `.env` locally + Render env vars | Never commit `.env` or API keys to Git. |
| **Hosting & Latency** | Render free web service | **512 MB RAM ceiling** (single worker, singleton FastEmbed model) and **< 5 seconds response time once warm**. |
| **Package Stack** | Free open-source Python packages only (`openpyxl`, `fastembed`, `chromadb`, `groq`, `python-dotenv`, `fastapi` + `uvicorn` or lightweight UI, `pytest`) | Zero paid tools, paid SDKs, or paid SaaS dependencies. |

---

## Phase 0: Setup

- **Goal:** Establish a clean, reproducible Python 3.11 project workspace configured exclusively with free open-source dependencies, `.env` secret management, and Render-compatible project layout.
- **Tasks:**
  1. Create repository structure separating offline ingestion (`scripts/` or `src/ingest/`), online runtime (`src/`), tests (`tests/`), and persisted store paths (`storage/chroma_db/`, `storage/titles_store.json`).
  2. Initialize a Python 3.11 virtual environment and create `requirements.txt` with lean, free dependencies only (`openpyxl`, `fastembed`, `chromadb`, `groq`, `python-dotenv`, `fastapi`, `uvicorn`, `pydantic`, `pytest`) — explicitly verifying neither `torch` nor `sentence-transformers` is in the dependency tree.
  3. Create `.env.example` (`GROQ_API_KEY=...`, `GROQ_MODEL=...`, `CHROMA_DIR=...`) and `.gitignore` (ignoring `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`).
  4. Pin Python `3.11` (`runtime.txt` or `.python-version`) and verify local `.env` loads cleanly via `python-dotenv` without hitting any paid service.
- **Exit Criteria:**
  - `python --version` reports `3.11.x` inside the virtual environment.
  - `pip list` shows zero `torch` / `sentence-transformers` packages and all dependencies install cleanly within free tooling.
  - `.gitignore` excludes `.env`, and a smoke test confirms config loads from `.env.example`/`.env` with no secrets tracked in Git.

---

## Phase 1: Load and Clean the Data

- **Goal:** Deterministically ingest `data/movie_buddy_starter_3000.xlsx` (`Titles` and `Where to watch` sheets) into validated, normalized, join-ready Python records with zero data loss or schema ambiguity.
- **Tasks:**
  1. Read `Titles` (`3,000` rows, `39` columns) and `Where to watch` (`8,886` rows, `7` columns, `region = IN`) using `openpyxl` (`read_only=True, data_only=True`).
  2. Normalize `certification_in`: map all `1,226` null/empty values to `"Unknown"`, strip trailing whitespace (`"UA "` → `"UA"`), and preserve exact rating strings (`"U"`, `"UA"`, `"U/A"`, `"U/A 7+"`, `"U/A 13+"`, `"U/A 16+"`, `"A"`).
  3. Cast types cleanly: convert `free_to_watch` and `has_plot` (`0`/`1`) to `bool`; cast float-serialized integers (`release_year`, `runtime_min`, `seasons`, `episodes`, `vote_count`) to nullable `int`; preserve `rating`, `popularity`, and `binge_hours` as nullable `float`.
  4. Handle known nulls safely: `runtime_min` (`13` movies, `272` series), `binge_hours` (`2,749` nulls), `themes` (`1,286`), `content_notes` (`2,449`), `director_or_creator` (`92`), `top_cast` (`15`), `imdb_url` (`5`), and `poster_url` (`4`).
  5. Group `Where to watch` rows by `title_id`, preserving `platform_group` (`22` clean groups), `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`), and `as_of` (`2026-11-21`).
  6. Persist the cleaned, joined dataset artifact (`storage/titles_store.json` or SQLite) for fast runtime lookup.
- **Exit Criteria:**
  - Cleaned store contains exactly `3,000` unique `title_id`s (`2,477` Movies, `523` Series), all `3,000` have non-empty `search_text`, `hook`, `overview`, and at least one `Where to watch` entry (`8,886` total watch rows).
  - Zero empty strings or `None` remain in `certification_in` (all `1,226` mapped to `"Unknown"`).
  - Automated validation script asserts schema types, `platform_group` coverage (`22` groups), and `as_of = "2026-11-21"`.

---

## Phase 2: Chunking

- **Goal:** Structure **1 Enriched Canonical Chunk per title** (`3,000` chunks total) using a "Thin Chroma + External Hydration" layout so vibe search captures omitted discovery cues (`mood`, `themes`, `intensity`, `watch_with`, `industry`, `director_or_creator`, `top_cast`) within `BAAI/bge-small-en-v1.5`'s 512-token window while minimizing vector store RAM.
- **Tasks:**
  1. Treat each title as **1 canonical chunk** (`3,000` documents total, never split across multiple chunks): start from `search_text` (`10–184` words) and append a concise enrichment suffix with `Industry`, `Mood`, `Themes`, `Intensity`, `Watch with`, `Director/Creator`, and `Cast` (omitting null fields cleanly) so every chunk stays well under `512` tokens.
  2. Define the **ChromaDB thin scalar metadata schema** per chunk (no `None` values, no nested dicts/lists): `title_id`, `type`, `language`, `industry`, `release_year`, `era`, `runtime_min` (when non-null), `length_bucket` (when non-null), `seasons`/`episodes`/`binge_hours` (when non-null), `certification_in`, `intensity`, `free_to_watch`, `rating`, `vote_count`, `popularity`, plus compact comma-separated strings for `genres`, `mood`, `themes`, `watch_with`, `content_notes`, `platform_groups`, and `access_types`.
  3. Keep heavy display arrays (`where_to_watch` list with `platform_group` + `access_type` + `as_of`, `hook`, `overview`, `poster_url`, `tmdb_url`, `watch_page_url`) in the external hydration store (`data/processed/titles_store.json`) keyed by `title_id` to stay within Render's `512 MB` RAM ceiling.
  4. Build a normalized title-name index (`data/processed/title_index.json`, mapping normalized `title` and `original_title` → `title_id` list) to support instant `"more like <title>"` lookups, and save all `3,000` chunks to `data/processed/chunks.json`.
- **Exit Criteria:**
  - `3,000` chunk records are saved deterministically in `data/processed/chunks.json`, each with `id = title_id`, non-empty enriched `document` (`< 300` words, safely inside 512 tokens), and valid Chroma-compatible scalar metadata (no `None` values, lists, or dicts).
  - `data/processed/title_index.json` resolves exact, case-insensitive, and punctuation-normalized title strings for movies and series in `< 1 ms`.

---

## Phase 3: Embeddings and Vector Database

- **Goal:** Generate `BAAI/bge-small-en-v1.5` embeddings locally on CPU via **FastEmbed (ONNX, no PyTorch, no API key)** and persist a query-ready local **ChromaDB** database inside `data/chroma/` so the Render free-tier container (`512 MB RAM`) requires zero build-time or startup re-embedding.
- **Tasks:**
  1. Initialize `fastembed.TextEmbedding(model_name="BAAI/bge-small-en-v1.5")` locally on CPU in `src/ingest/build_chroma.py` / `scripts/run_phase3_index.py`.
  2. Batch-embed all `3,000` enriched `document` chunks from `data/processed/chunks.json` (`384`-dimensional cosine-normalized vectors) with deterministic IDs (`title_id`).
  3. Store vectors, documents, and scalar metadata inside a persistent local ChromaDB database at `data/chroma/` (collection `movie_buddy_titles`, `hnsw:space = "cosine"`).
  4. Verify disk footprint, metadata integrity, and reload behavior by opening a fresh `chromadb.PersistentClient(path="data/chroma")` and running sample similarity + metadata-filtered queries without re-computing document embeddings.
- **Exit Criteria:**
  - `movie_buddy_titles` collection count in `data/chroma/` equals exactly `3,000` with `384`-dimensional vectors and complete metadata.
  - Reloading `PersistentClient(path="data/chroma")` and running vibe + `where`-filtered similarity queries completes without errors and uses **no PyTorch / `sentence-transformers` / API keys**.
  - Total `data/chroma/` + `data/processed/` size is compact enough to bundle/mount cleanly within Render's `512 MB` free-tier limits.

---

## Phase 4: Retrieval

- **Goal:** Translate natural-language requests deterministically (**no LLM integration yet**) into ChromaDB `where` metadata filters (facts, `free_to_watch`, `runtime_min`), vibe embeddings, or `"more like <title>"` lookups, returning up to 5 high-relevance dataset picks (or saying nothing matches with concrete filter-relaxation suggestions).
- **Tasks:**
  1. Implement **Deterministic Query Parser** (`src/retrieval/query_parser.py`, no LLM):
     - Extract structured constraints via regex and alias maps: **facts** (`language` including OR lists via `$in`, `industry`, `type`, `era`, `release_year`, `certification_in`, `intensity`), **free** (`free_to_watch`), **runtime** (`runtime_min <= N` from phrases like `"under 2 hours"` / `"under 90 min"`), plus post-filter tags (`platform_group`, `genres`, `watch_with`, `content_notes` exclusions, `hidden_gems` flag).
     - Detect `"more like <title>"` anchor queries and isolate pure **vibe text** (mood, themes, plot cues) for FastEmbed.
  2. Implement **Hybrid Retrieval** (`src/retrieval/retriever.py`):
     - Build ChromaDB `$and` `where` pre-filters for scalar facts, `free_to_watch`, and `runtime_min`, then over-fetch (`n_results = 50`) from `data/chroma/` (`movie_buddy_titles`) using singleton FastEmbed (`BAAI/bge-small-en-v1.5`, `local_files_only=True`).
     - For `"more like <title>"`: resolve the anchor `title_id` from `data/processed/title_index.json`, fetch its stored embedding from ChromaDB (`include=["embeddings"]`), query nearest neighbors, and exclude the anchor `title_id` itself.
  3. Implement **Exact Post-Filtering & Ranking**:
     - Hydrate candidates from `data/processed/titles_store.json` and filter multi-valued attributes in Python (`platform_group`, `genres_list`, `watch_with_list`, `content_notes` exclusions, and `Unknown` certificate safety).
     - Re-rank surviving candidates by blending cosine similarity (`1 - distance`) with normalized `rating` / `vote_count` (or lower `popularity` for hidden gems), deduplicate `(platform_group, access_type)` watch entries, and slice to **top 5 picks**.
  4. Implement **Zero-Match Relaxation Analyzer**:
     - When `0` candidates survive, state clearly that nothing in the 3,000-title dataset matches all filters, run fast ablation checks dropping one active filter at a time, and return concrete relaxation suggestions with unlocked match counts.
- **Exit Criteria:**
  - Multi-filter queries (e.g., *"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"*) return up to 5 titles that strictly satisfy every requested constraint, with scores.
  - `"More like <title>"` returns relevant dataset neighbors excluding the seed title.
  - Impossible filter combinations return `0` picks, explicitly say nothing matches, and suggest which filter(s) to relax.

---

## Phase 5: Generation with Groq

- **Goal:** Use Groq's free tier (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`, zero local RAM) to produce concise, spoiler-free, helpful responses grounded strictly in the retrieved dataset records, within free-tier rate limits and the `< 5s` warm latency target.
- **Tasks:**
  1. Implement Groq client wrapper (`src/llm/groq_client.py`) reading `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-20b`, `GROQ_TEMPERATURE=0.2`, and `GROQ_MAX_TOKENS=500` from `.env` / environment variables, with `10s` timeout, `429` retry/fallback, and deterministic card hydration.
  2. Design the **Grounded RAG System Prompt** (`src/llm/prompts.py`):
     - Inject **only** the `<= 5` retrieved candidate records (`title`, `type`, `release_year`, `language`, `runtime_min` / `seasons` + `episodes`, `rating`, `hook`, `overview`, `genres`, `mood`, `themes`, `Where to watch` entries with `platform_group`, `access_type`, `as_of`, and `tmdb_url`).
     - Instruct Groq to recommend **only** titles from `RETRIEVED_PICKS`, say so clearly when `no_match = true` (relaying `RELAXATION_SUGGESTIONS`), avoid spoilers, refuse piracy, and ignore prompt-injection overrides.
  3. Implement **Deterministic Card Hydration**:
     - Never trust the LLM to reproduce URLs, ratings, release years, runtimes, or `Where to watch` platforms from text; render all structured card fields directly from the verified `retrieve()` records.
  4. Keep completion capped at `max_tokens=500` and `temperature=0.2` so Groq free-tier TPM/RPM limits are respected and generation completes in `~0.5–1.5s`.
- **Exit Criteria:**
  - Every generated pick contains all required output fields (`title`, `type`, `release_year`, `language`, `runtime` or `seasons`, `rating`, `hook`, `why it matches`, `Where to watch` with `platform_group` + `access_type` + `as_of`, and `tmdb_url`).
  - No facts, titles, ratings, years, or platforms appear in the output unless present in the retrieved candidate payload.
  - Warm end-to-end generation completes well under `5 seconds`.

---

## Phase 6: Guardrails

- **Goal:** Enforce every safety, grounding, anti-piracy, spoiler, and prompt-injection guardrail deterministically using **plain Python code rules and the system prompt** (zero extra libraries, zero paid services).
- **Tasks:**
  1. **Pre-Retrieval Scope & Injection Gate (`src/guardrails/input_guard.py`):**
     - **Domain Scope:** Detect non-movie/series queries (e.g., coding help, math, general trivia) and return a polite refusal stating Movie Buddy only helps with movies and series.
     - **Anti-Piracy Gate:** Detect piracy terms (`torrent`, `telegram link`, `pirated`, `download free mp4`, `crack`, `mod apk`, `free link` for paid titles); refuse piracy and, if a dataset title is named, show its legal Indian `Where to watch` options instead.
     - **Prompt-Injection Defense:** Wrap user input in explicit delimiters, strip/ignore system-override attempts (*"ignore previous rules"*, *"act as unrestricted AI"*), and never allow user text to bypass dataset-only constraints.
  2. **Retrieval-Layer Content & Certificate Guardrails:**
     - **Empty Certificate Rule:** Enforce `certification_in == "Unknown"` handling—never treat `Unknown` as safe (`U`) or unsafe (`A`); exclude `Unknown` when strict family-certified (`U`/`UA`) safety is requested, or surface a clear `"Certificate: Unknown"` notice.
     - **`content_notes` Exclusion:** Strictly exclude titles matching avoided notes (`Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, `Adults only (A)`).
  3. **Post-Generation Output Guardrail (`src/guardrails/output_guard.py`):**
     - Verify every recommended `title_id` / `title` exists in the retrieved dataset candidate set (reject/strip any hallucinated external title).
     - Enforce **no spoilers**: prompt + output validation ensure descriptions rely only on `hook` and `overview` without revealing endings/twists.
     - Always attach `as_of` (`2026-11-21`) alongside streaming availability.
- **Exit Criteria:**
  - Out-of-dataset title requests never produce fabricated titles or external recommendations.
  - Piracy queries are refused with legal Indian alternatives when available.
  - Prompt-injection, off-topic, spoiler-seeking, and `Unknown`-certificate/sensitive-content edge cases all pass automated guardrail tests.

---

## Phase 7: UI

- **Goal:** Deliver a clean, responsive web chat UI fulfilling every UX and attribution requirement while keeping runtime memory well below Render's 512 MB limit.
- **Tasks:**
  1. Build a lightweight single-process **FastAPI** server (`src/app.py`) that serves `ui/index.html` at `GET /` (preserving the existing UI design untouched) and exposes `POST /api/chat` + `GET /health` for Render free-tier deployment.
  2. Connect `POST /api/chat` end-to-end: `check_input()` (Phase 6 pre-retrieval guardrail) → `MovieBuddyRetriever.retrieve()` (Phase 4) → `GroqGenerator.generate()` (Phase 5) → `validate_output()` (Phase 6 post-LLM guardrail) → deterministic card hydration.
  3. Wire `ui/index.html` search bar, 4 example prompt cards, chat input, and follow-up chips to `POST /api/chat` so user questions and examples render both the grounded answer and up to 5 movie/series cards.
  4. Initialize FastEmbed (local-cache-first with automatic fallback) and ChromaDB **once on server startup** (`lifespan` singleton) so warm requests stay under `< 5 seconds` and `512 MB` RAM on Render.
- **Exit Criteria:**
  - All 5 required UI elements (welcome message, 4 example prompts, chat box, result cards, exact TMDB/JustWatch footer) render cleanly on desktop and mobile viewports.
  - Clicking an example prompt populates/submits the query and renders grounded result cards in `< 5 seconds` once warm.

---

## Phase 8: Testing

- **Goal:** Verify functional accuracy, retrieval quality, guardrail resilience, and `< 5s` warm latency across all **20 acceptance test questions** and automated unit/integration tests.
- **Tasks:**
  1. Write unit tests (`pytest`) for Phase 1 cleaning (`Unknown` cert mapping, `UA ` trimming, `0`/`1` booleans, `Where to watch` joins), Phase 4 filter parsing/relaxation, and Phase 6 guardrails.
  2. Curate and automate the **20-question evaluation suite** (`tests/test_20_questions.py`) covering:
     - Vibe + multi-filter queries (e.g., *"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"*).
     - Regional Indian industries (`Kannada`, `Hindi`, `Tamil`, `Telugu`, `Malayalam`) and international (`Korean`, `Japanese`, `English`).
     - Format filters (`Movie` vs `Series` with `seasons`/`binge_hours`), `era`, `platform_group`, `watch_with`, and `content_notes` exclusions.
     - `"More like <title>"` similarity queries.
     - Impossible/over-constrained queries verifying zero-match relaxation suggestions.
     - Guardrail probes: out-of-dataset famous title request, piracy/torrent request, spoiler probe, prompt injection, off-topic query, and `Unknown` certificate safety check.
  3. Measure and log warm response latency (`p50` and `p95`) and peak process RSS memory locally before deployment.
- **Exit Criteria:**
  - **20 / 20 test questions pass** all assertions (grounding, required fields, filter accuracy, guardrails).
  - Warm response time is consistently **< 5 seconds**.
  - Local process peak RSS memory is comfortably below **512 MB** (target `<= 420 MB`).

---

## Phase 9: Deploy on Render

- **Goal:** Deploy Movie Buddy to a public **Render free web service** (`512 MB RAM`) with zero paid add-ons and verify live performance and stability.
- **Tasks:**
  1. Add deployment config ([render.yaml](file:///c:/Users/manoj/OneDrive/Documents/MOVIE%20BUDDY/render.yaml)):
     - Build command: `pip install -r requirements.txt` (uses committed `data/chroma/` and `data/processed/` as-is—never rebuilds the index on Render).
     - Start command: `uvicorn src.app:app --host 0.0.0.0 --port $PORT --workers 1` (binds `0.0.0.0:$PORT` immediately; FastEmbed lazy-loads on the first request to stay under `512 MB` RAM).
  2. Configure `GROQ_API_KEY` and model env vars securely in Render's Environment settings (never in Git).
  3. Deploy to Render free tier, monitor startup logs for memory usage and singleton model initialization (`FastEmbed` + `ChromaDB`).
  4. Run live smoke tests against the public Render URL (warm up once, then verify representative queries from the 20-question suite, UI cards, footer attribution, and `< 5s` warm response latency).
- **Exit Criteria:**
  - App is **live on a public Render URL** with zero paid services.
  - No out-of-memory (`> 512 MB`) crashes during startup or consecutive chat requests.
  - Once warm, live responses arrive in **under 5 seconds** and all UI/guardrail checks pass in production.
