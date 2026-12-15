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

def daily_limit(settings):
    # The hosted prototype previously used DAILY_COMPANIES=10.
    # Migrate that preset while keeping custom limits and an explicit override.
    legacy = int(settings.get("DAILY_COMPANIES", 30))
    return max(0, int(settings.get("DAILY_RESEARCH_LIMIT", 30 if legacy == 10 else legacy)))


def research(rows,settings,log):
    if not 1<=len(rows)<=5:
        raise Limit('Select between one and five companies.')
    db=settings['DATABASE_URL']
    def cachekey(r):
        return 'publisher-v2-'+r['SIREN']+'-'+r['Commercial dissemination objection']
    with transaction(db) as (get,put):
        cached=[get(cachekey(r)) for r in rows]
        todo=[r for r,c in zip(rows,cached) if not c]
        charge=sum(r['Commercial dissemination objection']=='False' for r in todo)
        used=get('companies') or 0
        if charge and used+charge>daily_limit(settings):
            raise Limit('Daily research allowance reached. Resets at 00:00 UTC. The saved pilot is still available.')
        put('companies',used+charge)
    result=[r for r in cached if r]
    log(f'{len(result)} cached · {len(todo)} new')
    if todo:
        fresh=backend.run(todo,settings['EXA_API_KEY'],settings['GEMINI_API_KEY'],log)
        with transaction(db) as (_,put):
            for r in fresh:
                if r.get('Priority') or r.get('Match status') == 'Unconfirmed':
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



def full_research(n, sector, settings, log, stats):
    if not 1 <= n <= 5:
        raise Limit("Select between one and five companies.")
    stats.update(skipped=0, stop="", attempted=0)
    def assess(row):
        if stats["attempted"] >= n + 3:
            stats["stop"] = "Replacement limit reached."
            return None
        stats["attempted"] += 1
        log("Checking publisher · " + row["Company"])
        try:
            result = research([row], settings, log)[0]
        except Limit as e:
            stats["stop"] = str(e)
            return None
        except (RuntimeError, ValueError, KeyError, PermissionError, TimeoutError) as e:
            stats["stop"] = ("Provider access denied. Check keys and credits." if isinstance(e,PermissionError)
                             else "Research provider error. Retry later.")
            return None
        if result.get("Match status") == "Unconfirmed":
            stats["skipped"] += 1
            log("No clear publisher match. Trying the next company.")
            if stats["attempted"] == n + 3:
                stats["stop"] = "Replacement limit reached."
            return None
        return result
    rows = backend.companies(n, sector, log, stats=stats, assess=assess)
    return check_shared(rows)
