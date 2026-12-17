import unittest, os
from unittest.mock import patch
import mongomock
from fastapi.testclient import TestClient
import app, db
from intelligence import analyze

class V6Test(unittest.TestCase):
    def setUp(self):
        db.init(mongomock.MongoClient(),'v6_test')
        app.limits.clear()
        self.s,self.c,self.a,self.other=[TestClient(app.app) for _ in range(4)]
        self.s.post('/api/auth/signup',json={'name':'MCA Student','email':'student@test.example','password':'password123'})
        for client,email in [(self.c,'company@test.example'),(self.other,'other@test.example')]:
            client.post('/api/company/register',json={'name':'Example Employer','email':email,'password':'password123','contact':'HR Contact','website':'https://example.com'})
        with patch.dict(os.environ,{'ADMIN_ID':'test-admin','ADMIN_PASSWORD':'test-password'}):
            self.a.post('/api/admin/login',json={'id':'test-admin','password':'test-password'})
        for client in (self.c,self.other):
            self.a.patch('/api/admin/companies/'+str(client.get('/api/company/me').json()['id']),json={'status':'approved'})
    def tearDown(self):
        for c in [self.s,self.c,self.a,self.other]: c.close()
        db._client=db._database=None
    def test_company_analytics_and_unified_application_sync(self):
        self.s.post('/api/analyze',json={'text':'Education\nSkills\nPython SQL\nDeveloped a project for college students.','role':'Data Analyst'})
        self.assertEqual(self.c.get('/api/company/analytics').json()['total'],0)
        j=self.c.post('/api/company/jobs',json={'title':'Python Developer','description':'Develop reliable applications with Python and SQL for customers.','location':'Mumbai','skills':'Python, SQL','mode':'hybrid'}).json()['id']
        rid=self.s.post('/api/resume',json={'data':{'name':'Student','skills':'Python SQL'}}).json()['id']
        self.s.patch(f'/api/resumes/{rid}',json={'label':'Data CV'})
        self.s.post(f'/api/saved-jobs/{j}')
        a=self.s.post('/api/platform/batch-apply',json={'job_ids':[j],'resume_id':rid,'consent':True})
        self.assertTrue(a.is_success,a.text)
        self.assertEqual(a.json()['results'][0]['status'],'submitted')
        d=self.s.get('/api/me/application-overview').json()
        self.assertEqual(d['applications'][0]['resume_label'],'Data CV')
        self.assertEqual(d['applications'][0]['location'],'Mumbai')
        self.assertNotIn('resume_snapshot',d['applications'][0])
        self.assertEqual(len(d['saved']),1)
        aid=d['applications'][0]['id']
        self.assertEqual(self.c.get('/api/company/analytics').json()['total'],1)
        self.assertEqual(self.other.get('/api/company/analytics').json()['total'],0)
        self.assertEqual(self.s.get('/api/company/analytics').status_code,401)
        self.c.patch(f'/api/company/applications/{aid}',json={'status':'interview','interview_at':'2027-01-15T10:00'})
        d=self.s.get('/api/me/application-overview').json()['applications'][0]
        self.assertEqual(d['status'],'interview')
        self.assertEqual(d['interview_at'],'2027-01-15T10:00')
        self.s.patch(f'/api/platform/applications/{aid}',json={})
        self.assertEqual(self.c.get('/api/company/analytics').json()['total'],0)
    def test_resume_career_consent_and_grounded_prompt(self):
        raw=b'Candidate\nEmail: student@test.example\nSkills: Python and SQL\nProjects: developed a simple website.'
        files={'resume':('resume.txt',raw,'text/plain')}
        form={'role':'Data Analyst','tool':'interview-preparation','goal':'Internship','skills':'Excel'}
        with patch('app.gemini',return_value='Practice SQL joins.') as model:
            self.assertEqual(self.s.post('/api/ai/career-agent',files=files,data=form).status_code,400)
            d=self.s.post('/api/ai/career-agent',files=files,data={**form,'consent':'on'})
            self.assertTrue(d.is_success,d.text)
            prompt=model.call_args.args[0]
            self.assertIn('Python and SQL',prompt)
            self.assertIn('Data Analyst',prompt)
            self.assertNotIn('student@test.example',prompt)
            self.assertEqual(d.json()['reply'],'Practice SQL joins.')
    def test_specific_suggestions_and_auth_ui(self):
        a=analyze('Skills\nPython\nEducation\nMCA student in university, seeking an opportunity.','Data Analyst')
        b=analyze('Skills\nJava\nEducation\nMCA student in university, seeking an opportunity.','Backend Developer')
        self.assertNotEqual(a['suggestions'],b['suggestions'])
        self.assertIn('SQL',' '.join(a['suggestions']))
        self.assertIn('email',' '.join(a['suggestions']))
        html=self.s.get('/').text
        self.assertIn('data-role="student"',html);self.assertIn('data-role="company"',html);self.assertIn('data-role="admin"',html)
        self.assertNotIn('System ready',html);self.assertNotIn('data-view="dashboard"',html)
        self.assertNotIn('How this score was calculated',self.s.get('/final.js').text)
        self.assertEqual(self.c.post('/api/auth/google',json={'credential':'x'}).status_code,403)
if __name__=='__main__': unittest.main()
