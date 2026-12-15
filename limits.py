"""Transactional daily quotas. Use a persistent Postgres database in production."""
from contextlib import contextmanager
import datetime, json, sqlite3
import backend

class Limit(Exception):
    pass

@contextmanager
def transaction(db):
    pg=db.startswith(('postgresql://','postgres://'))
    if pg:
        import psycopg
        conn=psycopg.connect(db,connect_timeout=8)
    else:
        conn=sqlite3.connect(db,timeout=12)
        conn.execute('BEGIN IMMEDIATE')
    try:
        def sql(query,args=()):
            return conn.execute(query.replace('?','%s') if pg else query,args)
        if pg:
            sql('SELECT pg_advisory_xact_lock(74037012)')
        sql('CREATE TABLE IF NOT EXISTS waypoint_daily (day TEXT, k TEXT, value TEXT, PRIMARY KEY(day,k))')
        day=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        sql('DELETE FROM waypoint_daily WHERE day < ?', (day,))
        def get(k):
            row=sql('SELECT value FROM waypoint_daily WHERE day=? AND k=?',(day,k)).fetchone()
            return json.loads(row[0]) if row else None
        def put(k,v):
            sql('INSERT INTO waypoint_daily(day,k,value) VALUES(?,?,?) ON CONFLICT(day,k) DO UPDATE SET value=excluded.value',(day,k,json.dumps(v)))
        yield get,put
        conn.commit()
    finally:
        conn.close()

def research(rows,settings,log):
    if not 1<=len(rows)<=5:
        raise Limit('Select between one and five companies.')
    db=settings['DATABASE_URL']
    def cachekey(r):
        return 'company-'+r['SIREN']+'-'+r['Commercial dissemination objection']
    with transaction(db) as (get,put):
        cached=[get(cachekey(r)) for r in rows]
        todo=[r for r,c in zip(rows,cached) if not c]
        charge=sum(r['Commercial dissemination objection']=='False' for r in todo)
        used=get('companies') or 0
        if charge and used+charge>int(settings.get('DAILY_COMPANIES',10)):
            raise Limit('Daily research allowance reached. Try a smaller selection or the pilot.')
        put('companies',used+charge)
    result=[r for r in cached if r]
    log(f'{len(result)} cached · {len(todo)} new')
    if todo:
        fresh=backend.run(todo,settings['EXA_API_KEY'],settings['GEMINI_API_KEY'],log)
        with transaction(db) as (_,put):
            for r in fresh:
                if r.get('Priority') or r.get('Candidates'):
                    put(cachekey(r),r)
        result+=fresh
    return check_shared(result)

def check_shared(result):
    # A cached company may now share a site with another company in this batch.
    sites=[backend.host(r['Website']) for r in result if r.get('Website')]
    for r in result:
        if r.get('Draft_pitch') and sites.count(backend.host(r['Website']))>1:
            r.update(Priority='Verify',Draft_pitch='',Next='Check shared website ownership.')
    return result


def continue_review(rows, siren, url, settings, log):
    # Only a stored, eligible candidate may trigger the remaining provider calls.
    row = next((r for r in rows if r['SIREN']==siren), None)
    if not row or row.get('Priority') or row.get('Commercial dissemination objection')!='False':
        raise Limit('Select an eligible company awaiting review.')
    db=settings['DATABASE_URL']
    with transaction(db) as (get,put):
        cached=get('company-'+siren+'-False')
        if not cached or cached.get('Commercial dissemination objection')!='False':
            raise Limit('This result expired. Run the search again.')
        if url not in [x['url'] for x in backend.candidate_sites(cached.get('Candidates',[]))]:
            raise Limit('Select a website from this company’s current search results.')
        # One follow-up per company per UTC day. Do not publish a visitor’s
        # website choice to other sessions as an official identity match.
        key='followup-'+siren
        previous=get(key)
        if isinstance(previous,dict) and previous.get('Evidence link')==url:
            return check_shared([previous if x['SIREN']==siren else dict(x) for x in rows])
        retry = isinstance(previous,dict) and previous.get("retry_url")==url
        if previous and not retry:
            raise Limit('Follow-up unavailable. Reuse the same selected link or try after midnight UTC.')
        put(key,1)
    item=backend.run([cached],settings['EXA_API_KEY'],settings['GEMINI_API_KEY'],log,selected=url)[0]
    with transaction(db) as (get,put):
        if get(key)==1:
            if item.get("Priority"):
                put(key,item)
            elif not retry:
                put(key,{"retry_url":url})
            else:
                item["Review note"]="Follow-up failed twice. Try again after midnight UTC."
                item["Retry exhausted"]=True
    return check_shared([item if x['SIREN']==siren else dict(x) for x in rows])
