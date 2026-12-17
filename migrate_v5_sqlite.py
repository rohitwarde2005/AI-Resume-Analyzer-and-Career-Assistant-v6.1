"""Optional one-way migration from your own V5 SQLite database to an EMPTY MongoDB database.
Never run while either system is writing. No SQLite used by the application itself.
"""
import argparse, os, sqlite3, json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent/'.env')
import db
TABLES=['users','companies','analyses','resumes','feedback','tracker','jobs','applications','evidence','admin_logs','saved_jobs']
def migrate(source,target):
    source=Path(source).resolve()
    if not source.is_file(): raise SystemExit('SQLite backup file not found.')
    # Prepare all rows before writing; abort on invalid data.
    data={}
    with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        existing={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for t in TABLES:
            data[t]=[{**db.DEFAULTS.get(t,{}),**dict(r)} for r in c.execute('SELECT * FROM '+t)] if t in existing else []
    resumes={r['id']:r for r in data['resumes']}
    for t in TABLES:
        for i,r in enumerate(data[t],1):
            if 'id' not in r: r['id']=i
            if r.get('google_id') is None: r.pop('google_id',None)
            if t=='applications':
                old=resumes.get(r['resume_id'],{})
                r['resume_snapshot']=r.get('resume_snapshot') or old.get('data')
                if not r['resume_snapshot']: raise SystemExit('An application has no resume snapshot. Check your backup.')
                r['resume_label']=old.get('label') or old.get('name') or 'Submitted resume'
            for key in ('data','resume_snapshot'):
                if isinstance(r.get(key),str): r[key]=json.loads(r[key])
    target_db=db.init(name=target)
    if any(target_db[t].count_documents({}) for t in TABLES) or target_db.counters.count_documents({}):
        raise SystemExit('Destination contains records. Choose a new empty MONGODB_DB; never overwrite an existing database.')
    print('Migrating to', target)
    try:
        for t,rows in data.items():
            if rows:
                target_db[t].insert_many(rows,ordered=True)
                target_db.counters.update_one({'_id':t},{'$set':{'seq':max(r['id'] for r in rows)}},upsert=True)
            print(t,len(rows))
    except Exception:
        print('Migration stopped. Source is unchanged. Destination may contain partial data; do not use it until reviewed. Retry with a fresh database.')
        raise
    print('Migration finished. Set MONGODB_DB='+target+' in .env and restart.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',help='Path to stopped V5 SQLite database or backup')
    p.add_argument('--database',required=True,help='New empty MongoDB database name')
    args=p.parse_args()
    migrate(args.source,args.database)
