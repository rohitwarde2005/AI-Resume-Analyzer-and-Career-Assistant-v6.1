# AI Resume Analyzer and Career Assistant — Version 6.0

MCA academic project · MET Institute of Management, Nashik.
This release modifies the existing Version 5 Python project. HTML, CSS and JavaScript remain the frontend, FastAPI/Python the backend, and MongoDB (PyMongo) replaces SQLite for live application data.

## 1. Windows setup (local MongoDB Compass)

1. Install Python **3.11 or 3.12** and MongoDB Community Server. MongoDB Compass is the graphical database client, not the actual database service.
2. In Windows Services, start the **MongoDB Server** service. Open MongoDB Compass and connect to `mongodb://localhost:27017/`.
3. Extract this ZIP into a new folder. In VS Code, open the folder containing `app.py`, not just the HTML file. Stop the V5 Python server if it was running.
4. Run `start-windows.bat`, or use the following commands in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe app.py
```

Only copy .env.example on the first setup; do not overwrite existing keys. If Python 3.11 is installed, change `-3.12` to `-3.11`.

Default local connection in .env:

```env
MONGODB_URI=mongodb://127.0.0.1:27017/
MONGODB_DB=ai_resume_analyzer
HOST=127.0.0.1
PORT=3000
```

The database and indexes are created automatically on startup. Refresh Compass to see the collections. You do not need to manually create the database. Open **http://localhost:3000/** in Chrome or Edge. Do not open index.html directly or use VS Code Live Server. Health check: http://localhost:3000/api/health.

The login page has Student, Company and Admin tabs. Register a student and company; approve the company using Admin before it can publish jobs or access applicants.

Local example admin credentials (from .env.example):
- ID: `admin@example.com`
- Password: `ChangeThisLocalPassword123`

Change this password in .env before using the app outside your local development machine. Production mode refuses this example password.

## 2. Google and Gemini setup

Both services use your own credentials, never a bundled API key.

- **Student Google Login:** Create a Google OAuth Web Application client and add the authorized JavaScript origin `http://localhost:3000` (also add `http://127.0.0.1:3000` if using that URL). Set `GOOGLE_CLIENT_ID` in .env and restart.
- **Career Assistant:** Set `GEMINI_API_KEY` and `GEMINI_MODEL` to a model available to your Gemini account. Upload a PDF, DOCX or TXT resume, select a target role and either interview preparation questions or career roadmap. Extra skills and goals are optional. Confirm consent to transmit extracted text to Gemini. Obvious email and phone patterns are redacted, but other identifying data can remain. Remove sensitive data first. No model training or new AI feature was added beyond the requested V5 assistant update.
- **External search:** Job portal links (LinkedIn, Indeed, Naukri, Foundit, Instahyre, Freshersworld) work as external search links. They are not a stored list of verified vacancies. Remotive feed and industry skill demand require internet and can return no results; company postings work independently. The advanced search filters only filter known metadata in the in-app listing feed. External portal filter support varies and may require setting filters on the destination site.

## 3. Student workflow

- Resume Analyzer: upload or paste resume text, select target role and optional job description. The ATS score remains the existing V5 compatibility estimate. The score calculation card is removed, and suggestions are based on missing skills, actual detected sections, extracted length, and evidence of actions or measurable outcomes.
- Resume Builder: five templates, server-rendered A4 preview and PDF output including additional pages as needed. Save or edit a resume; rename it in My History.
- Job Search: search by role, location and advanced filters; open major job portals and official company careers websites. Search approved company jobs and the Remotive feed. Explore sampled industry skill demand.
- Career Assistant: uploaded resume + role + interview/roadmap selection; optional skills and goal.
- Company Jobs: browse, save, review full job and salary details, choose one or more jobs, select a saved resume and confirm sharing. Submit to platform companies only. Duplicate applications are prevented.
- My Applications: unified company submissions, externally self-reported tracker entries, saved jobs, status counts, resume name, job details, applied/updated time, interview time and withdrawal. Automatically refreshes from MongoDB through API calls every 10 seconds while visible, with manual refresh available. External actual submissions must be marked by the student; the app does not pretend to know external provider application status.
- My History, Feedback (including admin replies) and About are retained. The student analytics Dashboard was moved to the Company portal.

## 4. Company and Admin workflows

**Company**: register, wait for manual approval, open Dashboard / Job Listings / Post a Job / Applicants / Shortlist & Interviews / Company Profile. The dashboard measures resumes explicitly submitted to that particular company, excluding withdrawn resumes. Charts are generated in Python using Pandas and Matplotlib: ATS score, skill distribution, weekly submissions and role performance. A high score is not a hiring success metric. Candidate ATS estimates and required skill coverage are decision-support only; the recruiter reviews the submitted resume and makes their own decision. Company status updates are reflected in My Applications.

**Admin**: Dashboard, Company Approvals, Resume Analyses, Feedback, Activity Logs and Settings. Counts include registered students, companies, pending approvals, active jobs, applications, resume analyses, saved resumes and unanswered feedback. Supports Excel exports and feedback replies. Admin is not an unrestricted reader of private resume documents.

All three portals use consistent sidebar, tabs, logo and light/dark theme. Google sign-in appears only for students.

## 5. Database collections and optional V5 data migration

Live database is MongoDB; SQLite is not used by the running app. Collections: users, companies, analyses, resumes, feedback, tracker, jobs, applications, saved_jobs, admin_logs, evidence (retained for compatibility), counters. Integer IDs preserve V5 API compatibility. Unique indexes prevent duplicate accounts, saved jobs and applications. Submitted resume snapshots are immutable when a saved resume is edited. Student and company ownership is validated on the server.

The original ZIP contained no SQLite data file. If you want to retain your actual V5 local data, stop V5 and V6, back up the V5 `data/smart-resume.db` (include WAL data via SQLite backup or stop/checkpoint first). Then run the optional migration utility into a **new empty** MongoDB database:

```powershell
.\.venv\Scripts\python.exe migrate_v5_sqlite.py "C:\path\to\backup\smart-resume.db" --database ai_resume_analyzer_migrated
```

If successful, set MONGODB_DB=ai_resume_analyzer_migrated in .env and restart. Migration is one-way, reads the source file only, preserves V5 IDs, does not overwrite existing data, and requires review of counts afterward. It was not tested against your actual old SQLite file. If the migration fails partway, do not use the partial destination; review the error and retry with a fresh database. No credentials or existing user records are in this ZIP.

## 6. ATS methodology

There is no universal official ATS score. V5's reproducible local rubric is retained:
required unique skills 50, readable extracted text 15, email 5, skills heading 5, education heading 5, experience/projects heading 10, action-oriented statements 10. Company scoring uses actual employer-required skills. This is a local heuristic, not a specific vendor score, hiring prediction or verified competence. Scanned PDFs need OCR. Readability and skill matches are based on text, not a complete visual-layout audit.

## 7. Deployment

For future deployment, provision MongoDB Atlas, allow the backend's network access, configure a database user with minimal privileges, and replace `MONGODB_URI` and `MONGODB_DB` in server environment variables. A deployed backend cannot use localhost on your personal computer. Never expose database credentials in browser JS or Git.

Dockerfile is included; serve frontend and Python backend together (same origin) to preserve session cookies. In production set APP_ENV=production, HOST=0.0.0.0, appropriate PORT, random 32+ character SESSION_SECRET, ADMIN_ID, strong ADMIN_PASSWORD, MONGODB_URI, MONGODB_DB, optional PUBLIC_ORIGIN and external service keys. Use HTTPS and database backups. For public launch implement email verification/recovery, independent security review, distributed rate limits, monitoring, data retention and load testing. This is a production-oriented academic release, not an independently audited production system.

## 8. Tests

Install dependencies and the test-only mongomock package:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

See TEST-RESULTS.txt for the exact checks performed and limitations. No test double was included in the runtime or configured as a replacement for MongoDB. Test suite uses mongomock; Google, Gemini and external feed calls are mocked. Run the real MongoDB connection locally and validate role-based flows before submission.
