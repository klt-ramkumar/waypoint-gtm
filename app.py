"""Waypoint | France travel sales research."""
import streamlit as st
import streamlit.components.v1 as components
import importlib
import uuid
import backend
import limits

# Streamlit can rerun app.py with imports from the previous deployment.
# Refresh only stale modules, in dependency order, before binding Limit.
if not callable(getattr(backend, "website_match", None)):
    importlib.reload(backend)
if not callable(getattr(limits, "daily_limit", None)) or getattr(limits, "backend", None) is not backend:
    importlib.reload(limits)
Limit = limits.Limit

st.set_page_config(page_title="Waypoint · France",page_icon="🧭",layout="wide")
st.markdown('<style>.block-container{padding:3.8rem 2vw 0;max-width:1550px}iframe{border-radius:14px}</style>',unsafe_allow_html=True)
try:
    settings=st.secrets.to_dict()
except FileNotFoundError:
    settings={}
def database_url(value):
    # Accept a pasted Neon psql command as text only. Never run shell input.
    if not isinstance(value, str):
        raise Limit("DATABASE_URL must be a quoted connection string in Streamlit Secrets.")
    value=value.strip().removeprefix('psql ').strip().strip("'\"")
    if not value.startswith(('postgresql://','postgres://')) and not value.endswith('.db'):
        raise Limit('Check DATABASE_URL in Secrets. Copy the full postgresql:// connection string from Neon.')
    return value

def safe_failure(stage, exc):
    msg=str(exc).lower()
    if isinstance(exc,PermissionError):
        return ('Exa' if 'exa.ai' in msg else 'Gemini')+' refused access. Check the key and available credits.'
    if stage=='database':
        for keyword,hint in [
            ('password authentication','Check the Neon role and password.'),
            ('resolve','Check the Neon hostname.'),
            ('timeout','Connection timed out. Retry after Neon wakes up.'),
            ('permission denied','Check database role permissions.'),
            ('invalid connection','Check the Neon connection string.'),
            ('ssl','Check the SSL settings in the Neon connection string.'),
            ('authentication failed','Check the Neon connection string and password.'),
        ]:
            if keyword in msg:
                return 'Database connection failed. '+hint
    return f'Analysis stopped during {stage} ({type(exc).__name__}).'

enabled=all(settings.get(k) for k in ('EXA_API_KEY','GEMINI_API_KEY','DATABASE_URL'))
a,b=st.columns([3,2])
a.subheader("France  /  Travel research")
mode=b.segmented_control("Workspace",["Pilot","Company lookup","Full research"],default="Pilot",label_visibility="collapsed") or 'Pilot'
html=None
if mode=='Pilot':
    html=(backend.ROOT/'pilot.html').read_text(encoding='utf8')
else:
    full=mode=='Full research'
    if full and not enabled:
        st.info("Full research needs the Exa key, Gemini key and database URL. Try Company lookup for live French register data or Pilot for 80 sample records.")
    else:
        sectors={'All travel & tourism':'All',**{v:k for k,v in backend.SECTORS.items()}}
        st.caption(f"High-confidence website matches only · Up to 3 replacements per run · {limits.daily_limit(settings)} new checks per day across all visitors. Resets at 00:00 UTC." if full else "Live French register · no paid services · includes registration details only")
        st.caption('Only companies with an explicit false objection flag qualify. Blocked and unknown records are skipped automatically.')
        with st.form('selection'+mode):
            left,mid,right=st.columns([3,1,1],vertical_alignment="bottom")
            sector=left.selectbox('Industry',list(sectors))
            n=mid.number_input("Companies",1,5 if full else 80,1 if full else 4)
            go=right.form_submit_button("Run Analysis",type="primary",use_container_width=True)
        if go:
            st.session_state.pop(mode,None)
            info=st.empty()
            stage='French register lookup'
            def progress(message):
                global stage
                stage='company research'
                info.text(message)
            try:
                stats={}
                if full:
                    stage='database'
                    config=dict(settings,DATABASE_URL=database_url(settings['DATABASE_URL']))
                    stage='research setup'
                    if not callable(getattr(limits, 'full_research', None)) or not callable(getattr(backend, 'publisher_site', None)):
                        raise Limit('Research modules are out of date. Reboot the Streamlit app to load the latest version.')
                    rows=limits.full_research(n,sectors[sector],config,progress,stats)
                    summary=(f"{len(rows)} of {n} websites matched. "
                             f"Unconfirmed websites skipped: {stats['skipped']}. {stats['stop']} ")
                else:
                    rows=backend.companies(n,sectors[sector],info.text,stats=stats)
                    summary=f"{len(rows)} of {n} eligible records found. "
                summary+=f"Skipped {stats['blocked']} objections and {stats['unknown']} unknown flags."
                if stats['errors']:
                    summary+=' Some register requests failed.'
                if len(rows)<n and not stats.get('stop'):
                    summary+=' No more matches within the register search limit.'
                if not rows:
                    raise Limit(summary)
                stage='report generation'
                st.session_state[mode]=backend.render(rows,uuid.uuid4().hex[:12])
                (info.success if len(rows)==n else info.warning)(summary+' Review the evidence before outreach.')
            except Limit as e:
                info.warning(str(e))
            except Exception as exc:
                info.error(safe_failure(stage,exc))
        html=st.session_state.get(mode)
if not html:
    st.caption("Discover leads. Identify opportunities. Start conversations.")
if html:
    components.html(html,height=1020,scrolling=True)
    st.download_button("Download original report",html,"Waypoint.html","text/html")
    st.caption("Use Save a copy inside the dashboard to keep edited pitches and review decisions. No email is sent.")

