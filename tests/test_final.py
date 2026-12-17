import os,tempfile,unittest,io
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pypdf import PdfReader
import mongomock
import app,db
from intelligence import analyze
from resume_pdf import make_pdf, THEMES

class FinalReleaseTest(unittest.TestCase):
    def setUp(self):
        db.init(mongomock.MongoClient(),'test_db');app.limits.clear()
        self.s,self.c,self.a,self.other=[TestClient(app.app) for _ in range(4)]
        for client,e in [(self.s,'one'),(self.other,'two')]:
            assert client.post('/api/auth/signup',json={'name':'Student '+e,'email':e+'@example.test','password':'password123'}).is_success
        self.c.post('/api/company/register',json={'name':'Test Co','email':'hr@example.test','contact':'HR Test','website':'https://example.test','password':'password123'})
        cid=self.c.get('/api/company/me').json()['id']
        with patch.dict(os.environ,{'ADMIN_ID':'admin@example.test','ADMIN_PASSWORD':'test-password'}):
            assert self.a.post('/api/admin/login',json={'id':'admin@example.test','password':'test-password'}).is_success
        self.a.patch(f'/api/admin/companies/{cid}',json={'status':'approved'})
    def tearDown(self):
        for client in (self.s,self.c,self.a,self.other):client.close()
        db._database=None; db._client=None
    def job(self,title='Python Developer'):
        r=self.c.post('/api/company/jobs',json={'title':title,'location':'Nashik','description':'Develop Python and SQL applications for internal teams.','skills':'Python, SQL','mode':'hybrid','experience':'entry','employment':'full-time','salary_min':300000,'salary_max':500000});self.assertTrue(r.is_success,r.text);return r.json()['id']
    def resume(self):
        return self.s.post('/api/resume',json={'data':{'name':'Alex Test','email':'alex@example.test','skills':'Python, SQL','summary':'Developed Python applications with SQL databases.'}}).json()['id']
    def test_rubric_reproducibility(self):
        text='Alex Test\nalex@example.test\nSkills: Python\nEducation: MCA\nProjects\nDeveloped a useful data processing application for a student management team.'
        x=analyze(text,'Backend Developer','Python and SQL');self.assertEqual(x['found'],['Python']);self.assertEqual(x['missing'],['SQL']);self.assertEqual(x['keyword'],50);self.assertEqual(x['raw_points'],sum(b['earned'] for b in x['breakdown']));self.assertEqual(x['max_points'],sum(b['possible'] for b in x['breakdown']));self.assertEqual(analyze(text+'\n'+' Python '*100,'Backend Developer','Python and SQL')['ats'],x['ats']);self.assertEqual(analyze(text,'Backend Developer','Python and SQL'),x)
    def test_resume_labels_and_application_snapshot(self):
        rid=self.resume();j=self.job();self.assertEqual(self.other.get(f'/api/resumes/{rid}').status_code,404);self.assertEqual(self.other.patch(f'/api/resumes/{rid}',json={'label':'stolen'}).status_code,404)
        self.assertTrue(self.s.patch(f'/api/resumes/{rid}',json={'label':'Backend CV'}).is_success);self.assertEqual(self.s.get('/api/me/history').json()['resumes'][0]['label'],'Backend CV')
        aid=self.s.post(f'/api/platform/jobs/{j}/apply',json={'resume_id':rid,'consent':True}).json()['id']; self.s.patch(f'/api/resumes/{rid}',json={'data':{'name':'Edited Name','skills':'Java'}})
        rows=self.c.get('/api/company/applications').json();self.assertEqual(rows['applications'][0]['candidate'],'Alex Test');self.assertEqual(rows['applications'][0]['match'],100);self.assertIn('ATS compatibility',rows['charts']);self.assertNotIn('resume_snapshot',rows['applications'][0]);self.assertEqual(self.s.delete(f'/api/resumes/{rid}').status_code,409)
        self.assertTrue(self.c.patch(f'/api/company/applications/{aid}',json={'status':'interview','interview_at':'2027-01-10T11:30'}).is_success);self.assertEqual(self.s.get('/api/platform/applications').json()['applications'][0]['interview_at'],'2027-01-10T11:30')
    def test_filters_saved_jobs_and_approved_batch(self):
        a,b=self.job(),self.job('SQL Developer');rid=self.resume()
        x=self.s.get('/api/jobs/search',params={'source':'platform','q':'Python','mode':'hybrid','experience':'entry','skills':'SQL','salary':300000,'days':7}).json()['jobs'];self.assertEqual(len(x),2)
        self.assertEqual(self.s.get('/api/jobs/search',params={'source':'platform','mode':'remote'}).json()['jobs'],[])
        self.assertTrue(self.s.post(f'/api/saved-jobs/{a}').is_success);self.assertEqual(len(self.s.get('/api/saved-jobs').json()['jobs']),1);self.assertEqual(self.other.get('/api/saved-jobs').json()['jobs'],[]);self.assertTrue(self.s.delete(f'/api/saved-jobs/{a}').is_success)
        d={'job_ids':[a,b],'resume_id':rid,'consent':False};self.assertEqual(self.s.post('/api/platform/batch-apply',json=d).status_code,400);d['consent']=True;self.assertEqual(self.other.post('/api/platform/batch-apply',json=d).status_code,404)
        self.assertEqual([r['status'] for r in self.s.post('/api/platform/batch-apply',json=d).json()['results']],['submitted','submitted']);self.assertEqual([r['status'] for r in self.s.post('/api/platform/batch-apply',json=d).json()['results']],['already applied','already applied'])
    def test_feedback_and_security(self):
        fid=self.s.post('/api/feedback',json={'rating':4,'improve':'Improve charts'}).json()['id'];self.assertEqual(self.s.patch(f'/api/admin/feedback/{fid}',json={'response':'Thanks'}).status_code,401);self.assertTrue(self.a.patch(f'/api/admin/feedback/{fid}',json={'response':'Thanks'}).is_success);self.assertEqual(self.s.get('/api/me/feedback').json()['feedback'][0]['response'],'Thanks');self.assertEqual(self.other.get('/api/me/feedback').json()['feedback'],[]);self.assertEqual(self.a.get('/api/admin/stats').json()['students'],2)
        self.assertEqual(self.s.post('/api/feedback',json={'rating':3},headers={'Origin':'https://evil.example'}).status_code,403);self.assertEqual(self.s.post('/api/ai/mock-interview/start',json={}).status_code,404)
    def test_google_auth_mocked(self):
        client=TestClient(app.app)
        claims={'sub':'google-user-123','email':'google@example.test','email_verified':True,'name':'Google Student'}
        import sys,types
        from unittest.mock import Mock
        verifier=Mock(return_value=claims)
        modules={'google.oauth2':types.SimpleNamespace(id_token=types.SimpleNamespace(verify_oauth2_token=verifier)), 'google.auth.transport.requests':types.SimpleNamespace(Request=lambda:None)}
        with patch.dict(os.environ,{'GOOGLE_CLIENT_ID':'mock-client'}),patch.dict(sys.modules,modules):
            r=client.post('/api/auth/google',json={'credential':'mock'});self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['user']['provider'],'google');self.assertEqual(client.get('/api/auth/me').json()['user']['email'],'google@example.test')
            verifier.return_value={**claims,'email_verified':False}
            self.assertEqual(client.post('/api/auth/google',json={'credential':'mock'}).status_code,401)
        client.close()
    def test_all_templates_a4(self):
        for t in THEMES:
            raw=make_pdf({'name':'Test Student','template':t,'experience':[{'role':'Developer','company':'Test Co','dates':'Jan 2025 – Dec 2026','details':'Implemented a robust application.\n'*180}]});pages=PdfReader(io.BytesIO(raw)).pages;self.assertGreater(len(pages),1);self.assertTrue(all(abs(float(p.mediabox.width)-595.28)<1 and abs(float(p.mediabox.height)-841.89)<1 for p in pages));self.assertIn('Jan 2025',' '.join(p.extract_text() for p in pages))
if __name__=='__main__':unittest.main()
