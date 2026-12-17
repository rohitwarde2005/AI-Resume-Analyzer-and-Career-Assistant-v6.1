from pymongo.errors import DuplicateKeyError, PyMongoError
"""Final-release endpoints. All access is scoped to the authenticated owner."""
import re
from fastapi import Depends, HTTPException
import pandas as pd
import db
from intelligence import chart, has

def job_metadata(d):
    values=[]
    for key,allowed in [('employment',('','full-time','part-time','contract','internship')),('mode',('','remote','hybrid','on-site')),('experience',('','entry','mid','senior'))]:
        v=str(d.get(key) or '')
        if v not in allowed: raise HTTPException(400,f'Invalid {key}.')
        values.append(v)
    for k in ('salary_min','salary_max'):
        raw=d.get(k)
        try: n=None if raw in ('',None) else int(raw)
        except (ValueError,TypeError): raise HTTPException(400,'Salary must be a whole INR annual amount.')
        if n is not None and not 0<=n<=100000000: raise HTTPException(400,'Salary outside allowed range.')
        values.append(n)
    if values[3] is not None and values[4] is not None and values[3]>values[4]: raise HTTPException(400,'Minimum salary exceeds maximum.')
    return values

def recruitment_charts(rows):
    if not rows:return {}
    df=pd.DataFrame(rows); counts=df.status.value_counts(); visible=df[df.status!='withdrawn']; scores=visible.ats.dropna(); months=pd.to_datetime(df.created_at,utc=True).dt.strftime('%Y-%m').value_counts().sort_index().tail(12)
    skills=pd.Series([s for row in visible.matched for s in row],dtype='object').value_counts().head(10)
    bands=pd.cut(scores,bins=[-1,39,59,79,100],labels=['0–39','40–59','60–79','80–100']).value_counts().sort_index()
    return {'Current statuses':chart(counts.index.tolist(),counts.tolist(),'Current application statuses','Applications'),'Monthly applications':chart(months.index.tolist(),months.tolist(),'Applications by month','Applications'),'Matched skills':chart(skills.index.tolist(),skills.tolist(),'Matched skills across applications','Applications',True),'ATS compatibility':chart(bands.index.tolist(),bands.tolist(),'ATS compatibility distribution','Applications') if len(scores) else None}

def install(app,user,approved,admin,fail,resume_data,adminlog):
    @app.get('/api/resumes/{id}')
    def get_resume(id:int,u=Depends(user)):
        r=db.one('resumes',dict(zip(['id', 'user_id'],(id,u['id']))))
        if not r: fail('Resume not found.',404)
        return {'id':id,'label':r['label'] or r['name'],'data':db.load(r['data'])}
    @app.patch('/api/resumes/{id}')
    def edit_resume(id:int,d:dict,u=Depends(user)):
        r=db.one('resumes',dict(zip(['id', 'user_id'],(id,u['id']))))
        if not r: fail('Resume not found.',404)
        label=str(d.get('label',r['label'] or r['name'])).strip()[:120]; x=resume_data(d['data']) if 'data' in d else db.load(r['data'])
        if not label or not x.get('name'): fail('A saved resume requires a label and candidate name.')
        db.update('resumes',dict(zip(['id', 'user_id'],((label,x['name'],x['email'],x,id,u['id']))[4:])),dict(zip(['label', 'name', 'email', 'data'],((label,x['name'],x['email'],x,id,u['id']))[:4])));return {'ok':True}
    @app.delete('/api/resumes/{id}')
    def remove_resume(id:int,u=Depends(user)):
        if db.one('applications',{'resume_id':id,'student_id':u['id']}): fail('This resume is linked to an application; keep the record or edit its label.',409)
        n=db.delete('resumes',{'id':id,'user_id':u['id']})[1]
        if not n: fail('Resume not found.',404)
        return {'ok':True}
    @app.get('/api/me/feedback')
    def feedback_list(u=Depends(user)): return {'feedback':db.find('feedback',dict(zip(['user_id'],(u['id'],))),sort=-1,limit=0)}
    @app.patch('/api/admin/feedback/{id}')
    def reply(id:int,d:dict,a=Depends(admin)):
        text=str(d.get('response') or '').strip()[:4000]
        if not text: fail('Enter a response.')
        if not db.update('feedback',dict(zip(['id'],((text,db.now(),id))[2:])),dict(zip(['response', 'responded_at'],((text,db.now(),id))[:2])))[1]: fail('Feedback not found.',404)
        adminlog(a,f'feedback_response_{id}'); return {'ok':True}
    @app.get('/api/jobs/search')
    def search(q:str='',location:str='',employment:str='',mode:str='',experience:str='',skills:str='',salary:int=0,days:int=0,source:str='all',u=Depends(user)):
        from intelligence import external_jobs
        from datetime import datetime,timezone,timedelta
        import requests
        rows=db.open_jobs(limit=500) if source!='external' else []
        rows=[{**r,'source':'Platform','published':r['created_at']} for r in rows]; warning=''
        if source!='platform':
            try: rows += [{**r,'mode':'remote','employment':str(r.get('type','')).replace('_','-')} for r in external_jobs(q)]
            except requests.RequestException: warning='External feed unavailable; showing available platform jobs.'
        if source not in ('all','platform','external') or salary<0 or not 0<=days<=365: fail('Invalid search filters.')
        results=[]
        for r in rows:
            corpus=' '.join(str(r.get(k,'')) for k in ('title','description','skills','company'))
            if q and not all(t.casefold() in corpus.casefold() for t in q.split()): continue
            if location and location.casefold() not in str(r.get('location','')).casefold(): continue
            if any(v and r.get(k)!=v for k,v in [('employment',employment),('mode',mode),('experience',experience)]):continue
            if skills and not all(has(corpus,s.strip()) for s in skills.split(',') if s.strip()):continue
            if salary and (r.get('salary_min') is None or r['salary_min']<salary):continue
            if days:
                try: date=datetime.fromisoformat(r['published'].replace('Z','+00:00')); date=date.replace(tzinfo=timezone.utc) if date.tzinfo is None else date
                except (ValueError,KeyError,TypeError):continue
                if date<datetime.now(timezone.utc)-timedelta(days=days):continue
            results.append(r)
        return {'jobs':results[:100],'warning':warning,'scope':'Platform listings and a bounded remote-job feed. Unknown metadata is excluded by active filters.'}
    @app.get('/api/saved-jobs')
    def saved(u=Depends(user)):return {'jobs':db.saved_jobs(u['id'])}
    @app.post('/api/saved-jobs/{id}')
    def save(id:int,u=Depends(user)):
        if not db.open_jobs({'id':id},limit=1):fail('Job unavailable.',404)
        try: db.insert('saved_jobs',{'user_id':u['id'],'job_id':id})
        except DuplicateKeyError: pass
        return {'ok':True}
    @app.delete('/api/saved-jobs/{id}')
    def unsave(id:int,u=Depends(user)):db.delete('saved_jobs',dict(zip(['user_id', 'job_id'],(u['id'],id))));return {'ok':True}
    @app.post('/api/platform/batch-apply')
    def batch(d:dict,u=Depends(user)):
        # Exact job IDs and resume selected by student, no unattended external submission.
        ids=d.get('job_ids'); rid=d.get('resume_id')
        if type(rid) is not int: fail('Choose a valid saved resume.')
        if d.get('consent') is not True or not isinstance(ids,list) or not 1<=len(ids)<=20 or any(type(i)!=int for i in ids):fail('Select 1–20 jobs and explicitly approve sharing.')
        resume=db.one('resumes',{'id':rid,'user_id':u['id']})
        if not resume:fail('Choose your own saved resume.',404)
        out=[]
        for i in dict.fromkeys(ids):
            if not db.open_jobs({'id':i},limit=1):out.append({'id':i,'status':'unavailable'});continue
            try:
                db.insert('applications',{'job_id':i,'student_id':u['id'],'resume_id':rid,'created_at':db.now(),'updated_at':db.now(),'resume_snapshot':db.load(resume['data']),'resume_label':resume.get('label') or resume['name']})
                status='submitted'
            except DuplicateKeyError: status='already applied'
            out.append({'id':i,'status':status})
        return {'results':out}
    @app.get('/api/admin/charts')
    def admin_charts(a=Depends(admin)):
        rows=db.find('applications',{},sort=1,limit=0,fields=['created_at', 'status']); df=pd.DataFrame(rows)
        if df.empty:return {'charts':{}}
        counts=df.status.value_counts(); return {'charts':{'Applications by current status':chart(counts.index.tolist(),counts.tolist(),'Application status','Count')}}
