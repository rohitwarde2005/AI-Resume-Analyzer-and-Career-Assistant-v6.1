"""Deterministic NLP, descriptive analytics and bounded source-code evidence scanning."""
import re, io, base64, threading, html, os, time
from collections import Counter
from datetime import datetime, timezone, timedelta
import requests, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pypdf import PdfReader
from docx import Document
ROLES={
'Frontend Developer':['HTML','CSS','JavaScript','React','Angular','Vue.js','UI/UX','Responsive Design'],
'Backend Developer':['Python','Java','Node.js','REST API','SQL','Git','Docker','Authentication'],
'Full Stack Developer':['HTML','CSS','JavaScript','React','Node.js','REST API','SQL','Git'],
'Software Engineer':['Data Structures','Algorithms','Python','Java','SQL','Git','Testing','Problem Solving'],
'Data Analyst':['Python','SQL','Excel','Power BI','Pandas','Data Visualization','Statistics'],
'Cloud Engineer':['AWS','Azure','Linux','Docker','Kubernetes','Networking','Terraform','CI/CD'],
'AI / ML Engineer':['Python','Machine Learning','NLP','Pandas','NumPy','Scikit-learn','TensorFlow','SQL'],
'Cybersecurity Analyst':['Networking','Linux','SIEM','Python','IAM','Incident Response','Security'],
'DevOps Engineer':['Linux','Docker','Kubernetes','AWS','CI/CD','Git','Terraform','Jenkins']}
CATEGORIES={r:('Data Science and Analytics' if r in ['Data Analyst','AI / ML Engineer'] else 'Cloud Computing and DevOps' if r in ['Cloud Engineer','DevOps Engineer'] else 'Cybersecurity' if r=='Cybersecurity Analyst' else 'Software Development and Engineering') for r in ROLES}
SKILLS=sorted(set(sum(ROLES.values(),[])+['Flask','FastAPI','Django','Express','PostgreSQL','MySQL','SQLite','MongoDB','TypeScript','GitHub Actions','PyTorch','Matplotlib','Java','C++','C#','Redis','Spring Boot','Next.js','Tailwind CSS','Kotlin','Go','Rust','Selenium','Pytest','REST','GraphQL']))
def has(text,skill): return bool(re.search(r'(?<![\w+#])'+re.escape(skill)+r'(?![\w+#])',text,re.I))
def skills_in(text): return [s for s in SKILLS if has(text,s)]
def plain(s): return html.unescape(re.sub(r'<[^>]*>',' ',str(s)))
def extract(raw,name):
    if len(raw)>5*1024*1024: raise ValueError('File exceeds 5 MB.')
    ext=str(name or '').lower().rsplit('.',1)[-1]
    try:
        if ext=='pdf':
            reader=PdfReader(io.BytesIO(raw))
            return '\n'.join(p.extract_text() or '' for p in reader.pages[:60])[:100000]
        if ext=='docx':
            import zipfile
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if sum(x.file_size for x in z.infolist())>30*1024*1024: raise ValueError('DOCX exceeds extraction limit.')
            d=Document(io.BytesIO(raw))
            return '\n'.join([p.text for p in d.paragraphs]+[cell.text for t in d.tables for row in t.rows for cell in row.cells])[:100000]
        if ext=='txt': return raw.decode('utf-8',errors='replace')[:100000]
    except ValueError: raise
    except Exception as e: raise ValueError('Unable to read the resume. Upload a valid, unencrypted PDF, DOCX or TXT file.') from e
    raise ValueError('Only PDF, DOCX or TXT is supported.')
def analyze(text,role,jd='',required=None):
    # Vendor-informed, local rubric. No claims of vendor equivalence.
    req=list(dict.fromkeys(required if required is not None else (skills_in(jd) or ROLES.get(role,[]))))
    found=[s for s in req if has(text,s)]; missing=[s for s in req if s not in found]
    words=len(text.split()); keyword=round(100*len(found)/len(req)) if req else None
    groups={'Skills':r'(?:technical )?skills|tools(?: & technologies)?','Education':r'education|academic qualifications','Experience or projects':r'(?:work |professional )?experience|projects|internships','Summary':r'(?:professional )?summary|objective|profile'}
    sections=[k for k,v in groups.items() if re.search(r'(?im)^\s*(?:'+v+r')\s*(?::|$)',text)]
    email_ok=bool(re.search(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}',text)); readable=bool(words>=15 and len(re.findall(r'[A-Za-z]{2,}',text))>=10 and text.count('�')<3)
    # Text extraction is a proxy, not a detector for every visual layout issue.
    checks=[('Readable text',readable,15),('Contact email present',email_ok,5),('Skills heading','Skills' in sections,5),('Education heading','Education' in sections,5),('Experience or projects heading','Experience or projects' in sections,10)]
    structural=sum(w for _,ok,w in checks if ok)
    evidence_lines=[line for line in text.splitlines() if re.search(r'\b(?:built|developed|implemented|designed|created|improved|optimized|automated|tested|analyzed|managed)\b',line,re.I) and len(line.split())>=5]
    evidence=min(10,5*len(set(evidence_lines)))
    # With no known requirements, show readiness only, normalized to 100.
    match_points=round(50*len(found)/len(req)) if req else 0
    total=match_points+structural+evidence; max_points=100 if req else 50
    suggestions=[]
    if missing:
        suggestions.append(f"For {role}, your resume does not show these role requirements: {', '.join(missing[:8])}. Prioritize learning or demonstrating them in a project; add only skills you actually possess.")
    if not req: suggestions.append('No role-specific requirements were detected. Add a real job description when analysing for a specific vacancy.')
    if not email_ok: suggestions.append('No email address was detected in the extracted text. Place a valid professional email near your name, in the main document body.')
    if 'Skills' not in sections: suggestions.append('A dedicated Skills heading was not detected. Group your existing technical skills under a clear Skills section.')
    if 'Education' not in sections: suggestions.append('No Education heading was detected. Include your actual qualification, institution and graduation year.')
    if 'Experience or projects' not in sections: suggestions.append('No Experience or Projects heading was detected. Add your actual internships or academic projects with your individual contribution, technologies and outcomes.')
    if 'Summary' not in sections: suggestions.append(f'No Summary or Objective heading was detected. Add a concise 2–3 line introduction tailored to {role}, using your actual skills and experience.')
    if not readable: suggestions.append(f'The extracted text contains only {words} words or readability issues. Export a selectable-text PDF or DOCX and verify the extracted text before applying.')
    elif words<180: suggestions.append(f'Only {words} words were extracted. Expand relevant project or internship descriptions if you have additional genuine details; do not pad the resume.')
    elif words>1100: suggestions.append(f'The resume contains {words} words. Review repeated and less relevant content and prioritize experience directly related to {role}.')
    if not evidence_lines: suggestions.append('No specific action-oriented project or experience statements were detected. Describe what you built, tested or improved, how you did it, and the real outcome.')
    elif not any(re.search(r'\d+\s*(?:%|users|records|seconds|hours|requests|tests|files|rows|ms)(?!\w)',line,re.I) for line in evidence_lines):
        suggestions.append(f'{len(evidence_lines)} action-oriented statement(s) were detected, but no clear measured outcomes. Where you have evidence, add a real metric such as tests completed, records processed or time saved.')
    if found:
        limited=[skill for skill in found if not any(has(line,skill) for line in evidence_lines)]
        if limited: suggestions.append(f"Detected skills with no clear action-oriented evidence: {', '.join(limited[:6])}. Link each relevant skill to a real project or task and describe how you used it.")
    if not suggestions: suggestions.append(f'All detected requirements for {role} have supporting action statements and standard sections. Tailor the summary to the individual vacancy and verify dates, links and claims before submission.')
    return dict(role=role,category=CATEGORIES.get(role,'Other'),ats=round(100*total/max_points),keyword=keyword if keyword is not None else 0,format_score=round(100*structural/40),section_score=round(100*len(sections)/4),impact=evidence*10,found=found,missing=missing,wordCount=words,suggestions=suggestions,summary='Local ATS compatibility estimate, not an official vendor score or hiring prediction.',method='ATS-readiness-v2',requirements_source='Explicit employer skills' if required is not None else 'Recognized skills in job description' if skills_in(jd) else 'Local role checklist' if req else 'No role requirements available; readiness only',breakdown=[{'label':'Required skill coverage','earned':match_points,'possible':50,'detail':f'{len(found)} of {len(req)} unique requirements detected; repeated keywords do not add points.'}] * bool(req)+[{'label':label,'earned':w if ok else 0,'possible':w,'detail':'Detected' if ok else 'Not detected'} for label,ok,w in checks]+[{'label':'Action evidence','earned':evidence,'possible':10,'detail':'Up to two distinct action-oriented lines; claims are not verified.'}],raw_points=total,max_points=max_points)
PLOT_LOCK=threading.Lock()
def chart(labels,values,title,ylabel='',horizontal=False,limit=None):
    if not labels: return None
    with PLOT_LOCK:
        fig,ax=plt.subplots(figsize=(7.4,3.3)); fig.patch.set_facecolor('#ffffff'); ax.set_facecolor('#ffffff')
        if horizontal:
            ax.barh(labels[::-1],values[::-1],color='#3975c6'); ax.set_xlabel(ylabel)
            if limit: ax.set_xlim(0,limit)
        else:
            ax.bar(labels,values,color='#3975c6'); ax.set_ylabel(ylabel); ax.tick_params(axis='x',labelrotation=25)
            if limit: ax.set_ylim(0,limit)
        ax.set_title(title,loc='left',fontsize=12,fontweight='bold'); ax.spines[['top','right']].set_visible(False); ax.grid(axis='x' if horizontal else 'y',alpha=.15); fig.tight_layout()
        b=io.BytesIO(); fig.savefig(b,format='png',dpi=110); plt.close(fig); return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
def analytics(rows):
    df=pd.DataFrame(rows); total=len(rows); top=Counter(s for r in rows for s in r['found']); top=list(top.most_common(8))
    days=[(datetime.now(timezone.utc)-timedelta(days=i)).date().isoformat() for i in range(6,-1,-1)]
    counts=Counter(r['createdAt'][:10] for r in rows); avg=int(round(df.ats.mean())) if total else 0; strong=int((df.ats>=75).sum()) if total else 0
    cats=[]
    if total:
        for cat,g in df.groupby('category'): cats.append({'category':cat,'average':round(g.ats.mean()),'count':len(g),'rate':round((g.ats>=75).mean()*100)})
    last=rows[-12:]; return dict(total=total,avgATS=avg,highPerforming=strong,successRate=round(strong/total*100) if total else 0,analyses=rows[-30:],topSkills=[dict(name=k,count=v) for k,v in top],categoryStats=cats,weekly=[dict(date=d[5:],count=counts[d]) for d in days],charts={
    'ATS score':chart([str(r['id']) for r in last],[r['ats'] for r in last],'Recent resume analyses','Score',limit=100),'Skill distribution':chart([k for k,v in top],[v for k,v in top],'Detected skills','Resume count',True),'Weekly submissions':chart([d[5:] for d in days],[counts[d] for d in days],'Last seven days','Analyses') if total else None,'Category performance':chart([c['category'] for c in cats],[c['rate'] for c in cats],'Analyses scoring 75 or above','Percent',True,100)})
_CACHE={}; _LOCK=threading.Lock()
def external_jobs(search):
    key=search.lower().strip()[:100]
    with _LOCK:
        hit=_CACHE.get(key)
        if hit and time.monotonic()-hit[0]<900: return hit[1]
    r=requests.get('https://remotive.com/api/remote-jobs',params={'search':key,'limit':50},timeout=15); r.raise_for_status(); jobs=[]
    for j in r.json().get('jobs',[])[:50]:
        url=str(j.get('url',''))
        if not url.startswith('https://remotive.com/'): continue
        jobs.append(dict(id=str(j.get('id')),title=j.get('title',''),company=j.get('company_name',''),location=j.get('candidate_required_location',''),type=j.get('job_type',''),category=j.get('category',''),url=url,description=plain(j.get('description',''))[:25000],published=j.get('publication_date',''),salary=j.get('salary',''),source='Remotive'))
    with _LOCK:
        if len(_CACHE)>100: _CACHE.clear()
        _CACHE[key]=(time.monotonic(),jobs)
    return jobs
def market(jobs,student_skills):
    df=pd.DataFrame([{'id':str(j.get('source'))+':'+str(j['id']),'skills':skills_in(j['title']+' '+j['description']+' '+j.get('skills',''))} for j in jobs]); n=0; counts=Counter()
    if not df.empty:
        df=df.drop_duplicates('id'); n=len(df); counts=Counter(s for items in df.skills for s in items)
    items=[dict(skill=s,count=c,percent=round(100*c/n,1),in_profile=has(student_skills,s)) for s,c in counts.most_common(15)]
    return dict(sample=n,items=items,missing=[i['skill'] for i in items if not i['in_profile']],chart=chart([i['skill'] for i in items],[i['percent'] for i in items],'Skill mentions in sampled jobs','% of sampled listings',True,100))
def github_evidence(url):
    m=re.fullmatch(r'https://github\.com/([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100})/?',url.strip())
    if not m: raise ValueError('Enter a public repository URL such as https://github.com/owner/repo (not a file or profile).')
    owner,repo=m.groups(); repo=repo.removesuffix('.git'); base=f'https://api.github.com/repos/{owner}/{repo}'
    headers={'Accept':'application/vnd.github+json','User-Agent':'SmartResumeAI'}
    if os.getenv('GITHUB_TOKEN'): headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    def get(path):
        r=requests.get(base+path,headers=headers,timeout=12,allow_redirects=False); r.raise_for_status(); return r.json()
    meta=get(''); branch=meta['default_branch']; from urllib.parse import quote
    tree=get('/git/trees/'+quote(branch,safe='')+'?recursive=1'); files=[x for x in tree.get('tree',[]) if x.get('type')=='blob' and not any(p in x['path'].lower().split('/') for p in ['node_modules','vendor','dist','build','.venv','venv'])]; paths=[x['path'] for x in files]
    eligible=[x for x in files if x.get('size',0)<=30000 and x['path'].lower().endswith(('.py','.js','.ts','.java','.sql','.html','.css','.go','.rs','.json','.toml','.yml','.yaml','.txt','.md')) and not re.search(r'(^|/)(\.env|secrets?|credentials?|package-lock|yarn.lock|\.git)',x['path'],re.I)]
    eligible.sort(key=lambda x:(not bool(re.search(r'(requirements\.txt|package\.json|pyproject\.toml|dockerfile|readme\.md|test|app\.py|main\.py|server\.js)',x['path'],re.I)),x['path'].count('/'),x['path']))
    snippets=[]; evidence={}
    for item in eligible[:8]:
        try:
            blob=get('/git/blobs/'+item['sha']); content=base64.b64decode(blob.get('content','')).decode('utf-8','replace')[:18000]; snippets.append(item['path']);
            for s in skills_in(content): evidence.setdefault(s,[]).append(item['path'])
            ext=item['path'].rsplit('.',1)[-1].lower(); lang={'py':'Python','js':'JavaScript','ts':'TypeScript','java':'Java','sql':'SQL','html':'HTML','css':'CSS','go':'Go','rs':'Rust'}.get(ext)
            if lang: evidence.setdefault(lang,[]).append(item['path'])
        except (requests.RequestException,ValueError,KeyError): continue
    markers={'Documentation':any(p.lower().split('/')[-1].startswith('readme') for p in paths),'Tests':any(re.search(r'(^|/)(tests?|specs?)(/|_|\.)|_test\.',p,re.I) for p in paths),'Dependency manifest':any(p.lower().split('/')[-1] in ['requirements.txt','package.json','pyproject.toml','pom.xml','go.mod','cargo.toml'] for p in paths),'CI workflow':any(p.startswith('.github/workflows/') for p in paths),'Container configuration':any('dockerfile' in p.lower() or 'docker-compose' in p.lower() for p in paths)}
    return dict(url=f'https://github.com/{owner}/{repo}',name=meta['full_name'],branch=branch,updated=meta.get('pushed_at'),file_count=len(paths),tree_truncated=bool(tree.get('truncated')),scanned=snippets,skills=[{'skill':k,'files':sorted(set(v))} for k,v in sorted(evidence.items())],markers=markers,limitations='Static indicators from a bounded public repository sample. Not proof of authorship, competence, security or working software. No code executed.')
