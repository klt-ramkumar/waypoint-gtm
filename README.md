# Waypoint · French travel sales research

Run with Python 3.12 from the folder containing app.py.

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Pilot opens the 80-company snapshot. Company lookup fetches French public company records without keys. Full research uses Exa and Google Gemini and stays disabled until configured. Each completed run creates a dashboard. Use Save a copy inside the dashboard to keep reviewed pitches locally. No outreach is sent.

## Deploy

Put this folder's contents in a GitHub repository, including .streamlit/config.toml. In Streamlit Community Cloud select Create app, the repo and app.py. Use Python 3.12. Pilot and lookup can be published without secrets. For full research add these values privately in app settings under Secrets. Keep keys out of Git and browser code.

```toml
EXA_API_KEY = "replace privately"
GEMINI_API_KEY = "replace privately"
VISITOR_SALT = "replace with a long random secret"
DATABASE_URL = "postgresql://user:password@host/dbname?sslmode=require"
DAILY_COMPANIES = 10
```

Use a dedicated PostgreSQL database with permission to create tables. For local trials only, DATABASE_URL can be "waypoint.db" to use SQLite. Local files can disappear on cloud restarts. Generate a salt with python -c "import secrets; print(secrets.token_hex(32))". Test with one company before sharing. Paid research uses Gemini 3.1 Flash-Lite and sends company info and public page excerpts to API providers.

## Limits and interpretation

Full research accepts 1–5 companies. Valid requests count towards three runs per network address per UTC day (a shared bucket if no IP is available). Network addresses are hashed with the salt. Shared networks may share quotas. A change of network may bypass this per-network limit. The database reserves a global daily company allowance before paid requests, including failed attempts. Each uncached eligible company uses at most three Exa calls and three model calls. This bounds requests, not exact spend. Configure provider limits separately. Cached assessments are reused until UTC midnight. Old rows are removed on the next transaction. No personal notes enter the research cache.

Sampling rotates across four NAF codes and four size groups, so small batches cover a subset. MIC proxy means an SME with 1–9 employees. Company size never affects the score. Objections and unknown flags block paid enrichment. Identity requires a SIREN match and model assessment of the operator. Validate source excerpts manually. One registry keyword and limited web results cannot rule out private MCP use. A match, missing evidence or a shared website can block a draft. Scores describe a possible workflow, not buying intent. Some batches will contain zero pitches.

Run python -m unittest for offline tests. backend.py handles provider calls, score.py the rules, limits.py quota and cache transactions, app.py the UI. The web launcher uses only the HTML and Python files here.
