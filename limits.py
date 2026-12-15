"""Transactional daily quotas. Use a persistent Postgres database in production."""
from contextlib import contextmanager
import datetime, hashlib, json, sqlite3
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

def research(rows,visitor,settings,log):
    if not 1<=len(rows)<=5:
        raise Limit('Select between one and five companies.')
    db=settings['DATABASE_URL']
    tag='user-'+hashlib.sha256((settings['VISITOR_SALT']+visitor).encode()).hexdigest()
    def cachekey(r):
        return 'company-'+r['SIREN']+'-'+r['Commercial dissemination objection']
    with transaction(db) as (get,put):
        count=get(tag) or 0
        if count>=3:
            raise Limit('Three runs used for this network today. Try the pilot or return after midnight UTC.')
        cached=[get(cachekey(r)) for r in rows]
        todo=[r for r,c in zip(rows,cached) if not c]
        charge=sum(r['Commercial dissemination objection']=='False' for r in todo)
        used=get('companies') or 0
        if charge and used+charge>int(settings.get('DAILY_COMPANIES',10)):
            raise Limit('Daily research allowance reached. Try a smaller selection or the pilot.')
        put('companies',used+charge)
        put(tag,count+1)
    result=[r for r in cached if r]
    log(f'{len(result)} cached · {len(todo)} new')
    if todo:
        fresh=backend.run(todo,settings['EXA_API_KEY'],settings['GEMINI_API_KEY'],log)
        with transaction(db) as (_,put):
            for r in fresh:
                if r.get('Priority'):
                    put(cachekey(r),r)
        result+=fresh
    # A cached company may now share a site with another company in this batch.
    sites=[backend.host(r['Website']) for r in result if r.get('Website')]
    for r in result:
        if r.get('Draft_pitch') and sites.count(backend.host(r['Website']))>1:
            r.update(Priority='Verify',Draft_pitch='',Next='Check shared website ownership.')
    return result
