# Waypoint · MCP opportunity research for French travel companies

**Which travel companies could let an AI assistant help customers check availability or compare prices?** Waypoint helps sales teams find a customer task, inspect the source and decide whether to start a conversation about the Model Context Protocol (MCP).

[Open the live demo](https://waypoint-gtm.streamlit.app/) · **80** companies in the pilot · **51** assessed · **31** outreach drafts · **0** messages sent by Waypoint

![Waypoint workflow. Find eligible companies, match the publisher, check evidence and score the task. Unconfirmed companies are skipped and unresolved flags require review. Only cleared drafts reach sales review.](docs/waypoint-workflow.svg)

## Architecture

```mermaid
flowchart LR
    UI["Streamlit dashboard"] <-->|"Review"| API["Python research backend"]
    API <-->|"Company records"| FR["French government API"]
    API <-->|"Websites and excerpts"| EX["Exa Search"]
    API <-->|"Analysis and drafts"| AI["Google Gemini"]
    API <-->|"Public server names"| MCP["Official MCP Registry"]
    API <-->|"Daily quota and cache"| DB["Neon PostgreSQL"]
    API --> RULES["Python scoring rules"]
    RULES --> REPORT["HTML report for sales review"]

```

**Gemini interprets the pages. Python checks the evidence and calculates priority. Python matches the legal publisher to the register. A person decides whether to use the draft.** Waypoint never sends outreach.

## Example · From a booking page to a sales question

Imagine a hotel website lets travellers enter dates and see available rooms.

| Stage | What a reviewer sees |
| --- | --- |
| Observed service | A self-service availability search, with a link and a supporting excerpt |
| Proposed MCP use | Let an AI assistant check room availability for requested dates, with read-only access |
| Workflow score | **10/10** — 5 points for self-service and 3 for a specific detail such as dates, scaled from 8 to 10 |
| Question for the hotel | Which reservation system supplies those results, and could it support authorised read-only queries? |

This illustrative score measures how clearly the workflow is described. **Buying intent, API access and private MCP use remain unknown.** Even a high-scoring workflow can be held for review.

## Try it in under a minute

| Mode | What to expect |
| --- | --- |
| **Pilot** | Explore the saved 80-company dashboard immediately. No API keys needed. Of the 51 assessed companies, 31 have drafts and 20 are held for review. The other 29 await website verification. |
| **Company lookup** | Fetch 1–80 eligible French company records without paid research or API keys. |
| **Full research** | Request 1–5 companies, automatically match publishers and investigate matched domains. Requires configured provider keys and storage. |

For a first live run, choose **Full research → Travel agencies → 1 → Run Analysis**. Waypoint skips uncertain matches and tries the next eligible record. The summary shows how many companies matched and how many were skipped. Expand **Registration & website match** to inspect the source.

Use **Save a copy** to keep your reviewed report locally. Downloaded reports retain links. Continue research in the live app.

## How the research works

- **Company selection.** The [French company search API](https://recherche-entreprises.api.gouv.fr/) supplies registration details. Both live modes require the commercial objection flag to be explicitly false. Missing, ambiguous and positive flags are skipped. The search checks up to five pages per industry and size group to fill the batch.
- **Website evidence.** Exa searches for legal notices. Python checks the legal name and registration number (SIREN or the first nine digits of a SIRET) alongside publisher wording, the domain or headquarters city. Where registration details are absent, it requires the publisher name, matching domain and registered city together. It filters common directories and skips conflicting matches. High confidence is a rule-based judgment, not a probability. Exa then searches the matched domain. This heuristic can miss genuine sites or accept misleading evidence. Gemini classifies the customer task. Python checks that the quoted passage appears in the retrieved text. Reviewers should still inspect the source and confirm that the service belongs to the legal entity.
- **MCP checks.** Waypoint searches the [official registry](https://registry.modelcontextprotocol.io/) by keyword and checks public web results. A match needs publisher verification. An empty search cannot rule out an existing integration.
- **Scoring.** Self-service earns 5 points, enquiry 3 and catalogue 2. A specific detail such as dates, price or availability adds 3 points, otherwise a general action adds 1. Multiply the total by 10/8. Missing required evidence or an unclassified service leaves the score blank. Company size never affects the score.
- **Draft review.** Shared domains, uncertain regional scope, possible MCP matches or incomplete evidence can hold a draft. A run can legitimately produce zero pitches.

## Prototype scope and next steps

The pilot covers travel agencies, tour operators, passenger air transport and hotels in France. Sampling rotates across four industry codes (NAF) and four size groups. The microbusiness proxy uses SMEs with 1–9 employees.

**Why does one company keep coming back?** Each new search starts from the same register results. A one-company request can repeatedly return the first eligible record with a matching website. The daily cache saves repeat research costs, but it does not advance through the list.

Next steps are to remember the last result for each filter, skip previously reviewed SIRENs across runs and support larger batches with progress tracking.

## Run locally

Run with Python 3.12 from the folder containing app.py.

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Deploy

Put this folder's contents in a GitHub repository, including .streamlit/config.toml. In Streamlit Community Cloud select Create app, the repo and app.py. Use Python 3.12. Pilot and lookup can be published without secrets. For full research add these values privately in app settings under Secrets. Keep keys out of Git and browser code.

```toml
EXA_API_KEY = "replace privately"
GEMINI_API_KEY = "replace privately"
DATABASE_URL = "postgresql://user:password@host/dbname?sslmode=require"
DAILY_RESEARCH_LIMIT = 30
```

Use a dedicated PostgreSQL database with permission to create tables. For local trials only, DATABASE_URL can be "waypoint.db" to use SQLite. Local files can disappear on cloud restarts. Test with one company before sharing. Live research uses Gemini 3.1 Flash-Lite and sends company info and public page excerpts to API providers.

## Usage limits and storage

Full research accepts 1–5 companies. All visitors share 30 new checks per UTC day by default. The former DAILY_COMPANIES preset of 10 migrates to 30. Set DAILY_RESEARCH_LIMIT explicitly to override it. Usage already recorded today still counts. The database reserves a global daily company allowance before paid requests, including failed attempts. Each run considers up to three additional eligible records beyond the requested count. Each uncached check consumes one daily slot even if no site matches. Unconfirmed records use up to two Exa searches and no Gemini calls. A matched company uses up to four Exa searches and two Gemini calls in total. Configure provider limits separately. Cached assessments are reused until UTC midnight. Old rows are removed on the next transaction. No personal notes enter the research cache.

The daily cache includes unconfirmed matches. A batch may return fewer companies than requested when the register, replacement allowance or daily quota runs out. Provider errors stop the run and preserve completed rows.

## Code and tests

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Streamlit controls, automatic research and report display |
| [backend.py](backend.py) | Company lookup, Exa and Gemini requests, MCP checks and report generation |
| [score.py](score.py) | Evidence checks, scoring and review queues |
| [limits.py](limits.py) | Daily reservations, cached results and retry limits |
| [view.html](view.html) | Interactive sales review dashboard |
| [pilot.html](pilot.html) | Saved pilot snapshot |

Run `python -m unittest` for offline tests.
