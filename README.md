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
DATABASE_URL = "postgresql://user:password@host/dbname?sslmode=require"
DAILY_COMPANIES = 10
```

Use a dedicated PostgreSQL database with permission to create tables. For local trials only, DATABASE_URL can be "waypoint.db" to use SQLite. Local files can disappear on cloud restarts. Test with one company before sharing. Paid research uses Gemini 3.1 Flash-Lite and sends company info and public page excerpts to API providers.

## Limits and interpretation

Full research accepts 1–5 companies. All visitors share the daily limit. The database reserves a global daily company allowance before paid requests, including failed attempts. Each uncached eligible company uses up to four Exa searches and two model calls normally, plus up to two searches and two model calls for a failed follow-up retry. This bounds requests, not exact spend. Configure provider limits separately. Cached assessments are reused until UTC midnight. Old rows are removed on the next transaction. No personal notes enter the research cache.

Sampling rotates across four NAF codes and four size groups, so small batches cover a subset. MIC proxy means an SME with 1–9 employees. Company size never affects the score. Both live modes skip objections and missing or ambiguous flags before counting companies. Only a Boolean false qualifies. The search continues within the same industry and size group through up to five pages, reporting any shortfall before research. The offline pilot remains unchanged. Reviewers check the SIREN and choose the website before new service research. Validate source excerpts manually. One registry keyword and limited web results cannot rule out private MCP use. A match, missing evidence or a shared website can block a draft. Scores describe a possible workflow, not buying intent. Some batches will contain zero pitches.

Run python -m unittest for offline tests. backend.py handles provider calls, score.py the rules, limits.py quota and cache transactions, app.py the UI. The web launcher uses only the HTML and Python files here.

## Website review

Full research keeps unverified HTTPS candidates and searches for the brand before asking for confirmation. Check the legal entity against the linked government record. Select a matching page and click Confirm and continue above the dashboard. Leaving the default selection makes no further calls. Confirmation is a reviewer decision, never automatic SIREN proof. The app searches within the selected domain and retains existing evidence, MCP and outreach checks. One follow-up per company is shared across the UTC day with one same-link retry for incomplete analysis. Reconfirming the same URL can reuse its successful result. Save a copy to retain the reviewed report. Downloaded reports show candidate links, while continuation requires the live app.
