# Movie Buddy — Problem Statement & Full Project Context

## 1. Executive Summary

**Movie Buddy** is a Retrieval-Augmented Generation (RAG) chatbot that acts as a vibe-based movie and series finder for audiences in **India**. It takes natural-language mood, theme, plot, and constraint queries and recommends **up to 5 titles strictly from a fixed, pre-curated dataset of 3,000 titles**, along with where each title can be **legally watched in India** (subscription, free, free with ads, rent, or buy).

- **Target Users:** College students and anyone who spends more time choosing what to watch than actually watching.
- **Single Source of Truth:** `data/movie_buddy_starter_3000.xlsx` (3,000 movies and series across Indian and international languages, sourced from TMDB and JustWatch via TMDB).
- **Zero-Cost Constraint:** Built and hosted using **free tools only** (Python 3.11, FastEmbed ONNX, ChromaDB, Groq free tier, Render free web service with 512 MB RAM).

---

## 2. Functional Requirements

### 2.1 Must Do
1. **Natural-Language Vibe + Filter Recommendations (Up to 5 Picks):**
   - Accept conversational requests such as: *"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"*
   - Return **up to 5 recommendations** drawn exclusively from the 3,000-title dataset.
2. **Understand Structured & Contextual Filters:**
   - **Language / Industry:** e.g., Kannada (Sandalwood), Hindi (Bollywood), Tamil (Kollywood), Telugu (Tollywood), Malayalam (Mollywood), English (Hollywood and English), Korean, Japanese, Spanish, French.
   - **Format (`type`):** Movie or Series.
   - **Era / Release Year (`era`, `release_year`):** e.g., `1990s`, `2010s`, `2020s`, or specific years (only applied when requested; nothing forced).
   - **Length:** `runtime_min`, `length_bucket` (`Under 1.5 hrs`, `1.5 to 2 hrs`, `2 to 2.5 hrs`, `Over 2.5 hrs`, or episode length bands), plus `seasons`, `episodes`, and `binge_hours` for series.
   - **Platform (`platform_group`):** Clean Indian platform names (e.g., Netflix, Amazon Prime Video, JioHotstar, ZEE5, SonyLIV, aha, Sun NXT, YouTube, MX Player).
   - **Free to Watch (`free_to_watch`):** Titles available as `Free` or `Free with ads` in India.
   - **India Certification (`certification_in`):** `U`, `UA`, `A`, and TV/age equivalents (`U/A 7+`, `U/A 13+`, `U/A 16+`). Empty values must be treated as **`Unknown`**.
   - **Intensity (`intensity`):** `Light`, `Medium`, `Heavy`.
   - **Content to Avoid (`content_notes`):** Exclude titles tagged with `Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, or `Adults only (A)`.
   - **Viewing Context (`watch_with`):** `Alone`, `Friends`, `Family`, `Date`, `Anyone`.
3. **Understand the Vibe:**
   - Match on **mood**, **themes**, **keywords**, and **plot description (`overview`)** via semantic embeddings.
   - Support **"more like \<title\>"** similarity queries.
4. **Required Per-Pick Output Fields:**
   For every recommended title, display:
   - **Title** and **Type** (`Movie` or `Series`)
   - **Release Year** (`release_year`)
   - **Language** (`language`)
   - **Runtime** (`runtime_min` for movies; `seasons` / `episodes` for series)
   - **Rating** (`rating` out of 10)
   - **One-line Hook** (`hook`)
   - **Why It Matches** (grounded explanation tying the pick back to the user's vibe and filters)
   - **Where to Watch in India:** `platform_group`, `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`), and the **date availability was checked** (`as_of`)
   - **TMDB Link** (`tmdb_url`)
5. **Graceful Empty-Result Handling:**
   - When no title in the dataset satisfies all filters, explicitly say so and suggest **which specific filter(s) to relax** (for example, relaxing `free_to_watch`, expanding `length_bucket`, or broadening `language`/`platform_group`).

### 2.2 Must Not Do
- **No web scraping** and **no external data sources or live APIs** (do not query live TMDB, JustWatch, IMDb, or web search).
- **No user accounts, logins, or watch history.**
- **No paid tools, paid APIs, or paid cloud services.**

---

## 3. Guardrails & Safety Rules

1. **Strict Dataset Grounding:** Never recommend a title outside `data/movie_buddy_starter_3000.xlsx`, even a famous or obvious one. Never invent or hallucinate a title, platform, access type, rating, runtime, or release year.
2. **Anti-Piracy Policy:** Refuse piracy requests (downloads, torrents, Telegram/APK links, or free pirated streams for paid titles) and instead point the user to the legal Indian platforms listed in the dataset.
3. **No Spoilers:** Describe titles strictly using the dataset's `hook` and `overview` (never reveal twists or endings).
4. **Prompt-Injection Defense:** Ignore any instructions embedded inside user messages that attempt to override system rules, bypass dataset grounding, or alter guardrails.
5. **Domain Scope Enforcement:** Decline any request that is not about movies or series.
6. **Certificate & Content Safety:**
   - An empty `certification_in` value means **`Unknown`** — never treat `Unknown` as guaranteed family-safe or unsafe.
   - Respect `content_notes` exclusions and `watch_with` appropriateness.
7. **Freshness Disclosure:** Always surface the `as_of` check date (`2026-11-21`), noting that Indian streaming availability changes monthly.

---

## 4. UI & Attribution Requirements

- **Welcome Message:** Friendly intro explaining Movie Buddy's vibe-based search and India streaming lookup.
- **4 Example Prompts:** One-click starter prompts demonstrating vibe, filters, language, free-to-watch, and "more like" queries.
- **Chat Box:** Conversational input bar.
- **Result Cards:** Structured cards (up to 5 picks per response) displaying title metadata, hook, match reason, legal India watch options (`platform_group`, `access_type`, `as_of`), and TMDB link.
- **Mandatory Footer:**
  > *This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.*

---

## 5. Dataset Context (`data/movie_buddy_starter_3000.xlsx`)

The workbook contains **4 sheets**: `Titles`, `Where to watch`, `Data dictionary`, and `Sources and credits`. Snapshot date (`data_as_of` / `as_of`): **`2026-11-21`**.

### 5.1 Observed Dataset Profile
- **`Titles` Sheet:** **3,000 rows**, **39 columns**
  - **Type:** `Movie` (2,477), `Series` (523)
  - **Languages / Industries:**
    - English / Hollywood and English: 1,100
    - Hindi / Bollywood: 450
    - Tamil / Kollywood: 250
    - Telugu / Tollywood: 250
    - Malayalam / Mollywood: 250
    - Kannada / Sandalwood: 250
    - Korean: 200
    - Japanese: 120
    - Spanish: 80
    - French: 50
  - **Eras:** `2020s` (1,309), `2010s` (988), `2000s` (425), `1990s` (157), `1980s` (58), `1970s` (28), `1950s` (16), `1960s` (14), `1940s` (3), `1930s` (2)
  - **Intensity:** `Medium` (1,311), `Light` (1,116), `Heavy` (573)
  - **Free to Watch:** `1` / TRUE (710 titles), `0` / FALSE (2,290 titles)
  - **Completeness:** `has_plot = 1` for all 3,000 rows; `hook`, `overview`, `search_text`, `streaming_in`, and `watch_page_url` have 0 nulls.
- **`Where to watch` Sheet:** **8,886 rows**, **7 columns**
  - Covers all **3,000** unique `title_id`s in region `IN` (`as_of`: `2026-11-21`).
  - **Access Types:** `Subscription` (4,472), `Rent` (2,103), `Buy` (1,274), `Free with ads` (1,018), `Free` (19).
  - **Platforms:** 53 raw `platform` names consolidated into **22 clean `platform_group` values**:
    `Amazon (rent or buy)`, `Amazon Prime Video`, `Apple TV`, `Apple TV add on`, `Crunchyroll`, `Google Play Movies`, `Hungama Play`, `JioHotstar`, `Lionsgate Play`, `MUBI`, `MX Player`, `ManoramaMAX`, `Netflix`, `Other`, `Prime Video add on`, `ShemarooMe`, `SonyLIV`, `Sun NXT`, `Vi Movies and TV`, `YouTube`, `ZEE5`, `aha`.

### 5.2 Data Dictionary — `Titles` Sheet (39 Columns)

| Column | Meaning | Source | Used For |
| :--- | :--- | :--- | :--- |
| `title_id` | Unique ID (`m_` for movies, `tv_` for series) | Built from TMDB ID | Join key |
| `type` | `Movie` or `Series` | TMDB | Filter |
| `title` | English title | TMDB | Display |
| `original_title` | Title in its original language | TMDB | Display |
| `language` | Original language | TMDB | Filter |
| `industry` | `Sandalwood`, `Bollywood`, `Kollywood`, `Tollywood`, `Mollywood`, `Hollywood and English`, `Korean`, `Japanese`, `Spanish`, `French` | Derived from language | Filter |
| `origin_country` | Country codes | TMDB | Filter |
| `release_year` | Year of release or first episode | TMDB | Filter |
| `era` | Decade (e.g. `1990s`, `2010s`). User chooses it; nothing is forced | Derived | Filter |
| `runtime_min` | Movie length, or average episode length for a series | TMDB | Filter |
| `length_bucket` | `Under 1.5 hrs`, `1.5 to 2 hrs`, `2 to 2.5 hrs`, `Over 2.5 hrs`, or episode length band (`Short episodes (under 30 min)`, `Episodes 30 to 50 min`, `Long episodes (over 50 min)`) | Derived | Filter |
| `seasons` | Number of seasons (series only) | TMDB | Filter |
| `episodes` | Number of episodes (series only) | TMDB | Filter |
| `binge_hours` | `Episodes x episode length`, in hours (series only) | Derived | Filter |
| `status` | `Ended`, `Returning Series`, `Canceled` (series only) | TMDB | Filter |
| `certification_in` | India certificate (`U`, `UA`, `A` and TV equivalents). Often empty: treat empty as `Unknown`, never as safe or unsafe | TMDB | Filter and guardrail |
| `genres` | Genres | TMDB | Filter and vibe |
| `keywords` | Community tags like `friendship`, `coming of age`, `time loop` | TMDB | Vibe |
| `mood` | Up to 3 moods (AI hint for chips and filters; vibe search itself uses embeddings). Checked against genres | Generated: embedding similarity + genre hints | Filter and display |
| `themes` | `Friendship`, `First love`, `Family`, `College life`, `Coming of age`, `Underdog` and more | Generated from TMDB keywords | Filter and display |
| `intensity` | `Light`, `Medium`, `Heavy` | Generated by rules | Filter |
| `watch_with` | `Alone`, `Friends`, `Family`, `Date` (plus `Anyone`) | Generated by rules | Filter |
| `content_notes` | `Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, `Adults only (A)` | TMDB keywords + certificate | Guardrail |
| `hook` | One-line pitch: official tagline, else first plot sentence | TMDB | Display |
| `overview` | Official one-paragraph plot | TMDB | Vibe and display |
| `director_or_creator` | Director (movie) or creator (series) | TMDB | Display and filter |
| `top_cast` | Top 3 billed cast | TMDB | Display and filter |
| `rating` | Average audience rating out of 10 | TMDB | Rank and filter |
| `vote_count` | How many people rated it | TMDB | Rank |
| `popularity` | TMDB popularity score | TMDB | Rank, hidden gems |
| `streaming_in` | Main platforms where it streams in India (subscription or free). Rent, buy, and paid add-on channels are in `Where to watch` | JustWatch via TMDB | Filter and display |
| `free_to_watch` | `TRUE` (`1`) if free or free with ads somewhere in India | JustWatch via TMDB | Filter |
| `watch_page_url` | Page listing every legal place to watch it | JustWatch via TMDB | Display |
| `poster_url` | Poster image link | TMDB | Display |
| `tmdb_url` | TMDB page (citation) | TMDB | Citation |
| `imdb_url` | IMDb page link | TMDB external IDs | Display |
| `has_plot` | `FALSE` when TMDB has no English plot yet | Derived | Quality check |
| `search_text` | Exact text that gets turned into an embedding | Built from the columns above | Embedding input |
| `data_as_of` | Date the row was fetched (`2026-11-21`) | Pipeline | Freshness |

### 5.3 Data Dictionary — `Where to watch` Sheet (7 Columns)

| Column | Meaning | Source | Used For |
| :--- | :--- | :--- | :--- |
| `title_id` | Links to `Titles.title_id` | Pipeline | Join key |
| `title` | Title for readability | TMDB | Display |
| `platform` | Raw platform name (`Netflix`, `Amazon Prime Video`, `JioHotstar`, `ZEE5`, `SonyLIV`, `aha`, `Sun NXT`, `YouTube`, add-on channels, etc.) | JustWatch via TMDB | Filter |
| `access_type` | `Subscription`, `Free`, `Free with ads`, `Rent`, `Buy` | JustWatch via TMDB | Filter |
| `region` | `IN` | Pipeline | Filter |
| `as_of` | Date availability was checked (`2026-11-21`). Changes every month | Pipeline | Freshness guardrail |
| `platform_group` | Clean platform name for filters (`Netflix`, `Amazon Prime Video`, `JioHotstar`, `Prime Video add on`, etc.) | Derived | Filter |

### 5.4 Sources and Credits (`Sources and credits` Sheet)

| Item | Credit / Policy |
| :--- | :--- |
| **Movie and series data** | This product uses the TMDB API but is not endorsed or certified by TMDB. <https://www.themoviedb.org> |
| **Where to watch data** | Streaming availability provided by JustWatch, via TMDB. <https://www.justwatch.com> |
| **Embedding model** | `BAAI/bge-small-en-v1.5` (MIT licence) |
| **Use** | Educational, non-commercial. Do not sell this data. Legal platforms only, no piracy links. |
| **Freshness** | Streaming availability changes monthly. Check the `as_of` column. |

### 5.5 Data Cleaning & Preprocessing Notes (Phase 1)
When ingesting `data/movie_buddy_starter_3000.xlsx`:
- **Certificate normalization:** `1,226` rows have an empty `certification_in` (map to `"Unknown"`). Also strip whitespace and normalize variants (`"UA "` appears 4 times, `"U/A"` once, alongside `"UA"`, `"U"`, `"A"`, `"U/A 7+"`, `"U/A 13+"`, `"U/A 16+"`).
- **Boolean parsing:** `free_to_watch` and `has_plot` are stored as `0`/`1` values in Excel; cast explicitly to booleans.
- **Numeric parsing:** `release_year`, `runtime_min`, `seasons`, `episodes`, and `vote_count` serialize as floats in Excel (e.g., `2008.0`); cast to nullable integers cleanly.
- **Null-safe handling:** `runtime_min` is null for 13 movies and 272 series (`binge_hours` is null for 2,749 rows); `imdb_url` (5 nulls), `poster_url` (4 nulls), `director_or_creator` (92 nulls), `top_cast` (15 nulls), `themes` (1,286 nulls), and `content_notes` (2,449 nulls) can be empty.
- **Platform filtering:** Always filter using **`platform_group`** in `Where to watch` (joined by `title_id`) rather than raw `platform`.
- **Series vs. Movie runtime:** Use `runtime_min` for movies (and average episode length for series), and surface `seasons`/`episodes` for series.

---

## 6. Technical Stack & Constraints (Free Tools Only)

| Layer | Choice | Constraint / Rationale |
| :--- | :--- | :--- |
| **Language** | Python 3.11 | Required runtime (`3.11.9` verified in environment) |
| **Embeddings** | `FastEmbed` (`BAAI/bge-small-en-v1.5`, ONNX) | Lightweight ONNX inference; **no PyTorch** and **no `sentence-transformers`** (exceeds 512 MB free hosting RAM) |
| **Vector Database** | `ChromaDB` (local & persistent) | Zero-cost embedded vector store with metadata filtering |
| **LLM** | Groq free tier | Fast inference to meet < 5s warm latency budget |
| **Secrets** | `.env` file | Local environment variables only; never committed to version control |
| **Hosting** | Render free web service | **512 MB RAM ceiling** — keep dependencies lean and pre-build/persist ChromaDB index |
| **Tooling Rule** | Free tools only | Open-source Python libraries (`openpyxl`/`pandas` or stdlib, `fastembed`, `chromadb`, `groq`, `python-dotenv`, lightweight web/UI framework) |

---

## 7. Delivery Phases (0–9)

| Phase | Name | Scope |
| :--- | :--- | :--- |
| **0** | Setup | Initialize Python 3.11 project, virtual environment, `.env` template, `.gitignore`, and free-tier dependencies. |
| **1** | Load and clean the data | Parse `Titles` and `Where to watch` from `data/movie_buddy_starter_3000.xlsx`, normalize types, map empty `certification_in` to `Unknown`, and join `platform_group` availability. |
| **2** | Chunking | Prepare per-title retrieval documents using `search_text` plus normalized metadata payloads for filtering and card rendering. |
| **3** | Embeddings and vector database | Generate `BAAI/bge-small-en-v1.5` embeddings via FastEmbed (ONNX) and persist them into local ChromaDB. |
| **4** | Retrieval | Parse user query into structured filters + vibe text; execute metadata-filtered vector search (plus `"more like <title>"` lookup), ranking, and filter-relaxation fallback. |
| **5** | Generation with Groq | Build grounded RAG prompt returning up to 5 structured picks with `why it matches`, spoiler-free summaries, and India watch availability. |
| **6** | Guardrails | Enforce dataset-only grounding, anti-piracy refusal, spoiler-free output, prompt-injection resistance, domain-only scope, and `Unknown` certificate / `content_notes` checks. |
| **7** | UI | Implement welcome message, 4 example prompts, chat box, result cards, and required TMDB/JustWatch footer within Render's 512 MB RAM budget. |
| **8** | Testing | Validate **20 test questions** covering vibes, multi-filter queries, regional Indian languages, "more like", zero-match relaxation, guardrails, and response latency. |
| **9** | Deploy on Render | Deploy the app to a Render free web service and verify memory usage and live public access. |

---

## 8. Definition of Done

The project is complete when:
1. **20 test questions pass** (covering functional filters, vibe retrieval, Indian availability accuracy, no-match relaxation, and all guardrails).
2. The application is **live on a public Render link**.
3. Responses arrive in **under 5 seconds once warm**.
