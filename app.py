"""Waypoint | France travel sales research."""
import streamlit as st
import streamlit.components.v1 as components
import backend, limits, uuid
from limits import research, Limit

st.set_page_config(page_title="Waypoint · France",page_icon="🧭",layout="wide")
st.markdown('<style>.block-container{padding:3.8rem 2vw 0;max-width:1550px}iframe{border-radius:14px}</style>',unsafe_allow_html=True)
try:
    settings=st.secrets.to_dict()
except FileNotFoundError:
    settings={}
def database_url(value):
    # Accept a pasted Neon psql command as text only. Never run shell input.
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
        st.caption("Find websites → Confirm a site → Research services and MCP" if full else "Live French register · no paid services · includes registration details only")
        st.caption('Only companies with an explicit false objection flag qualify. Blocked and unknown records are skipped automatically.')
        with st.form('selection'+mode):
            left,mid,right=st.columns([3,1,1],vertical_alignment="bottom")
            sector=left.selectbox('Industry',list(sectors))
            n=mid.number_input("Companies",1,5 if full else 80,1 if full else 4)
            go=right.form_submit_button("Run Analysis",type="primary",use_container_width=True)
        if go:
            st.session_state.pop(mode,None)
            if full:
                st.session_state.pop('review_rows',None)
                st.session_state.pop('review_done',None)
            info=st.empty()
            stage='French register lookup'
            def progress(message):
                global stage
                stage='company research'
                info.text(message)
            try:
                stats={}
                rows=backend.companies(n,sectors[sector],info.text,stats=stats)
                summary=(f"{len(rows)} of {n} eligible records found. Skipped {stats['blocked']} "
                         f"with objections and {stats['unknown']} with unknown status.")
                if len(rows)<n:
                    summary+=' Some groups could not be filled within the search limit.'
                if stats['errors']:
                    summary+=' Some register requests failed.'
                if not rows:
                    raise Limit(summary+' No research allowance used.')
                if full:
                    stage='database'
                    config=dict(settings,DATABASE_URL=database_url(settings['DATABASE_URL']))
                    rows=research(rows,config,progress)
                stage='report generation'
                stamp=uuid.uuid4().hex[:12]
                st.session_state[mode]=backend.render(rows,stamp)
                if full:
                    st.session_state.review_rows=rows
                    st.session_state.review_stamp=stamp
                (info.success if len(rows)==n else info.warning)(summary+' Review the evidence before outreach.')
            except Limit as e:
                info.warning(str(e))
            except Exception as exc:
                info.error(safe_failure(stage,exc))
        if full and st.session_state.get('review_rows'):
            rows=st.session_state.review_rows
            waiting=[r for r in rows if r.get('Candidates') and not r.get('Priority')]
            if waiting:
                st.subheader('Choose a website to continue')
                st.caption('Open the links and check the company name, address and SIREN in the legal notice. Skip directories and unrelated pages. Only confirm a site you trust.')
            for row in waiting:
                sid=row['SIREN']
                with st.container(border=True):
                    st.text(row['Company'])
                    st.caption(f"{row['HQ municipality']} · SIREN {sid}")
                    st.link_button('Compare government record',row['Government source'])
                    if row.get('Match status')=='Confirmed by reviewer':
                        st.warning(row['Review note'])
                    sites=row['Candidates']
                    labels=[]
                    for i,site in enumerate(sites,1):
                        label=f"{i}. {site['domain']}"
                        labels.append(label)
                        col,detail=st.columns([1,2])
                        col.link_button(label, site['url'], use_container_width=True)
                        detail.text(site.get('title') or site['domain'])
                        detail.caption(site['url'][:160])
                    batch=st.session_state.review_stamp
                    chosen=st.selectbox('Which website is official?', ['None confirmed · keep deferred']+labels, key=f'select-{batch}-{sid}')
                    st.caption('Opening a link does not start research. Select its number, then confirm. No email will be sent.')
                    if row.get('Retry exhausted'):
                        continue
                    if st.button('Retry research' if row.get('Match status')=='Confirmed by reviewer' else 'Confirm and continue',key=f'continue-{batch}-{sid}',disabled=chosen not in labels,type='primary'):
                        status=st.empty()
                        try:
                            config=dict(settings,DATABASE_URL=database_url(settings['DATABASE_URL']))
                            selected=sites[labels.index(chosen)]['url']
                            updated=limits.continue_review(rows,sid,selected,config,status.text)
                            st.session_state[mode]=backend.render(updated,batch)
                            st.session_state.review_rows=updated
                            st.session_state.review_done=sid
                            st.rerun()
                        except Limit as e:
                            status.warning(str(e))
                        except Exception as exc:
                            status.error(safe_failure('website follow-up',exc))
            if st.session_state.get('review_done'):
                item=next(r for r in rows if r['SIREN']==st.session_state.review_done)
                if item.get('Priority'): st.info(f"Reviewed site · {backend.host(item['Website'])} · {item.get('Priority','Incomplete')} · See the report below.")
        html=st.session_state.get(mode)
if html:
    components.html(html,height=1020,scrolling=True)
    st.download_button("Download original report",html,"Waypoint.html","text/html")
    st.caption("Use Save a copy inside the dashboard to keep edited pitches and review decisions. No email is sent.")
