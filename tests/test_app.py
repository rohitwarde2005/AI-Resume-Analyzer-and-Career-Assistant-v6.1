"""Isolated integration tests. External services are mocked; no paid calls."""
import os, tempfile, unittest, io, base64
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pypdf import PdfReader
import mongomock
import app, db
from intelligence import github_evidence, market

class SystemTest(unittest.TestCase):
    def setUp(self):
        db.init(mongomock.MongoClient(),'test_db'); app.limits.clear()
        self.s=TestClient(app.app); self.c=TestClient(app.app); self.a=TestClient(app.app); self.other=TestClient(app.app)
        self.assertEqual(self.s.post('/api/auth/signup',json={'name':'Test Student','email':'student@example.test','password':'long-password'}).status_code,200)
    def tearDown(self):
        db._database=None; db._client=None
    def test_analysis_private_pdf_and_history(self):
        self.assertEqual(self.other.get('/api/analytics').status_code,401)
        x=self.s.post('/api/analyze',files={'resume':('test.txt',b'Alex\nSkills: Python SQL Git\nEducation\nProjects\nDeveloped a web service.','text/plain')},data={'role':'Backend Developer'}); self.assertEqual(x.status_code,200,x.text); self.assertIn('Python',x.json()['found'])
        d=self.s.get('/api/analytics').json(); self.assertEqual(d['total'],1); self.assertTrue(d['charts']['ATS score'].startswith('data:image/png'))
        self.other.post('/api/auth/signup',json={'name':'Another','email':'other@example.test','password':'long-password'})
        self.assertEqual(self.other.get('/api/analytics').json()['total'],0)
        resume={'name':'Alex Morgan','email':'alex@example.test','template':'Executive','skills':'Python, SQL','experience':[{'role':'Software intern','company':'Example Ltd','dates':'Jun 2025 – Present','details':'Built REST APIs.\n'+('Implemented robust validation, tested data pipelines and documented API endpoints.\n'*42)} for _ in range(3)],'education':[{'degree':'MCA','college':'Institute','year':'2026','score':'8.5 CGPA'}]}
        pdf=self.s.post('/api/resume/pdf',json={'data':resume}); self.assertEqual(pdf.status_code,200,pdf.text[:200] if pdf.status_code!=200 else '')
        reader=PdfReader(io.BytesIO(pdf.content)); self.assertGreater(len(reader.pages),1); self.assertTrue(all(abs(float(p.mediabox.width)-595.28)<1 and abs(float(p.mediabox.height)-841.89)<1 for p in reader.pages)); text=' '.join(p.extract_text() for p in reader.pages); self.assertIn('Jun 2025',text); self.assertIn('2026',text); self.assertIn('8.5 CGPA',text)
        pr=self.s.post('/api/resume/preview',json={'data':resume}).json(); self.assertEqual(pr['pageCount'],len(reader.pages)); self.assertEqual(len(pr['pages']),len(reader.pages)); self.assertEqual(self.s.post('/api/resume',json={'data':resume}).status_code,200); self.assertEqual(len(self.s.get('/api/me/history').json()['resumes']),1)
        self.assertEqual(self.s.post('/api/feedback',json={'rating':5,'feature':'Test'}).status_code,200)
    def test_company_workflow_and_isolation(self):
        reg={'name':'Example Company','contact':'HR Person','email':'hr@example.test','website':'https://example.com','password':'company-password'}
        self.assertEqual(self.c.post('/api/company/register',json=reg).status_code,200)
        self.assertEqual(self.c.post('/api/company/jobs',json={}).status_code,403)
        self.assertEqual(self.s.get('/api/company/me').status_code,401)
        cid=self.c.get('/api/company/me').json()['id']
        with patch.dict(os.environ,{'ADMIN_ID':'admin@example.test','ADMIN_PASSWORD':'admin-test-password'}): self.assertEqual(self.a.post('/api/admin/login',json={'id':'admin@example.test','password':'admin-test-password'}).status_code,200)
        self.assertEqual(self.a.patch(f'/api/admin/companies/{cid}',json={'status':'approved'}).status_code,200)
        j=self.c.post('/api/company/jobs',json={'title':'Python Developer','location':'Nashik','description':'Build backend services using Python and SQL.','skills':'Python, SQL, Docker'}); self.assertEqual(j.status_code,200,j.text); jid=j.json()['id']
        self.assertEqual(len(self.s.get('/api/platform/jobs').json()['jobs']),1)
        rid=self.s.post('/api/resume',json={'data':{'name':'Test Student','skills':'Python, SQL'}}).json()['id']
        self.assertEqual(self.s.post(f'/api/platform/jobs/{jid}/apply',json={'resume_id':rid,'consent':False}).status_code,400)
        a=self.s.post(f'/api/platform/jobs/{jid}/apply',json={'resume_id':rid,'consent':True}); self.assertEqual(a.status_code,200,a.text); aid=a.json()['id']
        self.assertEqual(self.s.post(f'/api/platform/jobs/{jid}/apply',json={'resume_id':rid,'consent':True}).status_code,409)
        rows=self.c.get('/api/company/applications').json()['applications']; self.assertEqual(rows[0]['matched'],['Python','SQL']); self.assertEqual(rows[0]['missing'],['Docker'])
        self.assertEqual(self.c.get(f'/api/company/applications/{aid}/resume').status_code,200)
        self.other.post('/api/company/register',json={**reg,'email':'otherhr@example.test'}); oid=self.other.get('/api/company/me').json()['id']; self.a.patch(f'/api/admin/companies/{oid}',json={'status':'approved'})
        self.assertEqual(self.other.get(f'/api/company/applications/{aid}/resume').status_code,404)
        self.assertEqual(self.other.patch(f'/api/company/applications/{aid}',json={'status':'offer'}).status_code,404)
        self.assertEqual(self.c.patch(f'/api/company/applications/{aid}',json={'status':'shortlisted'}).status_code,200); self.assertEqual(self.s.get('/api/platform/applications').json()['applications'][0]['status'],'shortlisted')
        with patch('app.external_jobs',return_value=[]):
            m=self.s.post('/api/market',json={'role':'Python Developer','skills':'Python'}).json(); self.assertEqual(m['sample'],1); self.assertIn('Docker',m['missing']); self.assertTrue(m['chart'])
        self.assertEqual(self.s.patch(f'/api/platform/applications/{aid}',json={}).status_code,200); self.assertEqual(self.c.get(f'/api/company/applications/{aid}/resume').status_code,404)
    def test_tracker_and_external_boundary(self):
        t=self.s.post('/api/applications',json={'company':'Example','role':'Intern','status':'saved'}); self.assertEqual(t.status_code,200); i=t.json()['id']; self.assertEqual(self.s.patch(f'/api/applications/{i}',json={'status':'applied'}).status_code,200); self.assertEqual(self.s.get('/api/applications').json()['applications'][0]['status'],'applied'); self.assertEqual(self.s.delete(f'/api/applications/{i}').status_code,200)
        self.assertEqual(self.s.post('/api/evidence',json={'url':'https://evil.example/a/b'}).status_code,400)
        with patch('app.gemini',return_value='Example guidance'):
            self.assertEqual(self.s.post('/api/ai/career-assistant',json={'goal':'Developer'}).json()['reply'],'Example guidance')
        with patch('app.github_evidence',return_value={'url':'https://github.com/example/repo','name':'example/repo','scanned':['app.py'],'skills':[{'skill':'Python','files':['app.py']}],'markers':{},'limitations':'Static evidence'}):
            self.assertEqual(self.s.post('/api/evidence',json={'url':'https://github.com/example/repo'}).status_code,200); self.assertEqual(len(self.s.get('/api/evidence').json()['reports']),1)
    def test_github_scanner_and_market(self):
        class Resp:
            def __init__(self,d): self.d=d
            def raise_for_status(self): pass
            def json(self): return self.d
        with patch('intelligence.requests.get',side_effect=[Resp({'full_name':'example/repo','default_branch':'main'}),Resp({'tree':[{'type':'blob','path':'app.py','size':20,'sha':'x'},{'type':'blob','path':'README.md','size':20,'sha':'y'}]}),Resp({'content':base64.b64encode(b'import flask\n# Python and SQL').decode()}),Resp({'content':base64.b64encode(b'Python project').decode()})]):
            r=github_evidence('https://github.com/example/repo'); self.assertTrue(r['markers']['Documentation']); self.assertIn('Python',[x['skill'] for x in r['skills']]); self.assertEqual(len(r['scanned']),2)
        self.assertEqual(market([], 'Python')['sample'],0)
if __name__=='__main__': unittest.main()
