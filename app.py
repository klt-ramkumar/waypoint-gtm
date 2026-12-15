"""Waypoint | France travel sales research."""
import streamlit as st
import streamlit.components.v1 as components
import backend
from limits import research, Limit

st.set_page_config(page_title="Waypoint · France",page_icon="🧭",layout="wide")
st.markdown('<style>.block-container{padding:3.8rem 2vw 0;max-width:1550px}iframe{border-radius:14px}</style>',unsafe_allow_html=True)
try:
    settings=st.secrets.to_dict()
except FileNotFoundError:
    settings={}
enabled=all(settings.get(k) for k in ('EXA_API_KEY','GEMINI_API_KEY','DATABASE_URL','VISITOR_SALT'))
a,b=st.columns([3,2])
a.subheader("France  /  Travel research")
mode=b.segmented_control("Workspace",["Pilot","Company lookup","Full research"],default="Pilot",label_visibility="collapsed") or 'Pilot'
html=None
if mode=='Pilot':
    html=(backend.ROOT/'pilot.html').read_text(encoding='utf8')
else:
    full=mode=='Full research'
    if full and not enabled:
        st.info("Full research needs Exa, Gemini and database settings from the app owner. Try Company lookup for live French register data or Pilot for 80 sample records.")
    else:
        sectors={'All travel & tourism':'All',**{v:k for k,v in backend.SECTORS.items()}}
        st.caption("Up to 5 companies per run · 3 runs per network daily · public evidence only" if full else "Live French register · no paid services · includes registration details only")
        with st.form('selection'+mode):
            left,mid,right=st.columns([3,1,1],vertical_alignment="bottom")
            sector=left.selectbox('Industry',list(sectors))
            n=mid.number_input("Companies",1,5 if full else 80,4)
            go=right.form_submit_button("Run Analysis",type="primary",use_container_width=True)
        if go:
            st.session_state.pop(mode,None)
            info=st.empty()
            try:
                rows=backend.companies(n,sectors[sector],info.text)
                if full:
                    rows=research(rows,st.context.ip_address or 'shared',settings,info.text)
                st.session_state[mode]=backend.render(rows)
                info.success(f'{len(rows)} of {n} requested records returned. Review the evidence before outreach.')
            except Limit as e:
                info.warning(str(e))
            except Exception:
                info.error("Analysis stopped. Check server configuration, provider availability and credits. The pilot remains available.")
        html=st.session_state.get(mode)
if html:
    components.html(html,height=1020,scrolling=True)
    st.download_button("Download original report",html,"Waypoint.html","text/html")
    st.caption("Use Save a copy inside the dashboard to keep edited pitches and review decisions. No email is sent.")
