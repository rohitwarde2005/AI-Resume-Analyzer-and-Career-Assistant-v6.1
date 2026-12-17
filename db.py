"""MongoDB storage using PyMongo. No SQL or SQLite runtime."""
import os, json, threading
from datetime import datetime, timezone
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError

def now(): return datetime.now(timezone.utc).isoformat()
def dump(v): return json.dumps(v,ensure_ascii=False)
def load(v): return json.loads(v) if isinstance(v,str) else v
_client=None
_database=None
_lock=threading.RLock()
DEFAULTS={'users':{'password_hash':None,'avatar':''},'companies':{'status':'pending'},'resumes':{'label':''},'feedback':{'response':'','responded_at':None},'jobs':{'status':'open','employment':'','mode':'','experience':'','salary_min':None,'salary_max':None},'applications':{'status':'applied','interview_at':''}}
def init(client=None,name=None):
    global _client,_database
    with _lock:
        if client is not None: _client=client; _database=None
        if _database is not None: return _database
        if _client is None:
            _client=MongoClient(os.getenv('MONGODB_URI','mongodb://127.0.0.1:27017/'),serverSelectionTimeoutMS=4000)
        d=_client[name or os.getenv('MONGODB_DB','ai_resume_analyzer')]
        d.command('ping')
        for t in ('users','companies','analyses','resumes','feedback','tracker','jobs','applications','evidence','admin_logs','saved_jobs'):
            d[t].create_index('id',unique=True)
        d.users.create_index('email',unique=True)
        d.users.create_index('google_id',unique=True,sparse=True)
        d.companies.create_index('email',unique=True)
        d.applications.create_index([('job_id',1),('student_id',1)],unique=True)
        d.saved_jobs.create_index([('user_id',1),('job_id',1)],unique=True)
        for t,k in [('analyses','user_id'),('resumes','user_id'),('feedback','user_id'),('tracker','user_id'),('evidence','user_id'),('jobs','company_id'),('applications','student_id')]:
            d[t].create_index([(k,1),('id',-1)])
        _database=d
        return d
def collection(t): return init()[t]
def find(t,filters=None,sort=1,limit=0,fields=None):
    proj={'_id':0} if fields is None else {**dict.fromkeys(fields,1),'_id':0}
    cursor=collection(t).find(filters or {},proj).sort('id',sort)
    if limit: cursor=cursor.limit(limit)
    return list(cursor)
def one(t,filters,fields=None):
    return collection(t).find_one(filters,{'_id':0} if fields is None else {**dict.fromkeys(fields,1),'_id':0})
def insert(t,values):
    d=init()
    seq=d.counters.find_one_and_update({'_id':t},{'$inc':{'seq':1}},upsert=True,return_document=ReturnDocument.AFTER)['seq']
    doc={**DEFAULTS.get(t,{}),**values,'id':seq}
    d[t].insert_one(doc)
    return seq,1
def update(t,filters,values): return 0,collection(t).update_one(filters,{'$set':values}).matched_count
def delete(t,filters): return 0,collection(t).delete_one(filters).deleted_count
def count(t,filters=None): return collection(t).count_documents(filters or {})
def open_jobs(filters=None,limit=0):
    co={r['id']:r['name'] for r in find('companies',{'status':'approved'})}
    return [{**j,'company':co[j['company_id']]} for j in find('jobs',{**(filters or {}),'status':'open','company_id':{'$in':list(co)}},sort=-1,limit=limit)]
def saved_jobs(uid):
    ids=[r['job_id'] for r in find('saved_jobs',{'user_id':uid})]
    co={r['id']:r['name'] for r in find('companies',{'status':'approved'})}
    return [{**j,'company':co[j['company_id']]} for j in find('jobs',{'id':{'$in':ids},'company_id':{'$in':list(co)}},sort=-1)]
def company_applications(cid):
    jobs={j['id']:j for j in find('jobs',{'company_id':cid})}
    return [{**a,'title':jobs[a['job_id']]['title'],'skills':jobs[a['job_id']]['skills'],'description':jobs[a['job_id']]['description'],'data':a['resume_snapshot']} for a in find('applications',{'job_id':{'$in':list(jobs)}},sort=-1)]
def student_applications(uid):
    rows=[]
    for a in find('applications',{'student_id':uid},sort=-1):
        j=one('jobs',{'id':a['job_id']}) or {}
        c=one('companies',{'id':j.get('company_id')},['name']) or {}
        a.pop('resume_snapshot',None)
        rows.append({**a,'title':j.get('title','Job'), 'company':c.get('name','Company'),'location':j.get('location',''),'employment':j.get('employment',''),'mode':j.get('mode',''),'description':j.get('description',''),'skills':j.get('skills',''),'salary_min':j.get('salary_min'),'salary_max':j.get('salary_max')})
    return rows
