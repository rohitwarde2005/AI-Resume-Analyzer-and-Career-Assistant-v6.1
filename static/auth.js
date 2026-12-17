/* Smart Resume AI — user authentication (email/password + Google) and My History view. */
(function () {
  const gate = document.getElementById('authGate');
  let mode = 'login';
  let role = ['company','admin'].includes(new URLSearchParams(location.search).get('role')) ? new URLSearchParams(location.search).get('role') : 'student';
  let config = { googleClientId: '' };
  let currentUser = null;

  async function call(url, body) {
    if(location.protocol==='file:')throw Error('Start the Python server and open http://localhost:3000 instead of opening the HTML file directly.');
    const res = await fetch(url, {
      method: body ? 'POST' : 'GET',
      credentials: 'include',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    }).catch(()=>{throw Error('Cannot reach the Python server. Start app.py and verify the MongoDB service is running.');});
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  function initials(name = '') {
    return name.split(/\s+/).filter(Boolean).slice(0, 2).map(p => p[0].toUpperCase()).join('') || 'U';
  }
  function avatar(u, cls = '') {
    return u.avatar
      ? `<img class="avatar ${cls}" src="${esc(u.avatar)}" alt="" referrerpolicy="no-referrer">`
      : `<span class="avatar ${cls}">${esc(initials(u.name))}</span>`;
  }

  function setMode(next) {
    mode = role==='admin'?'login':next;
    const signup = mode === 'signup';
    document.querySelectorAll('.role-tab').forEach(t=>{t.classList.toggle('active',t.dataset.role===role);t.setAttribute('aria-selected',String(t.dataset.role===role));});
    document.querySelector('.auth-tabs').classList.toggle('hidden',role==='admin');
    document.querySelectorAll('.auth-tab').forEach(t=>t.classList.toggle('active',t.dataset.authTab===mode));
    document.getElementById('nameField').classList.toggle('hidden',!signup);
    document.getElementById('nameField').firstChild.textContent=role==='company'?'Company name':'Full name';
    document.getElementById('companyFields').classList.toggle('hidden',!(signup&&role==='company'));
    document.getElementById('googleBtnWrap').classList.toggle('hidden',role!=='student');
    document.querySelector('.auth-divider').classList.toggle('hidden',role!=='student');
    document.getElementById('emailLabel').textContent=role==='admin'?'Admin ID':'Email';
    document.getElementById('authEmail').type=role==='admin'?'text':'email';
    document.getElementById('authTitle').textContent=signup?(role==='company'?'Register your company':'Create your account'):(role==='student'?'Welcome back':role==='company'?'Company sign in':'Administrator sign in');
    document.getElementById('authSubtitle').textContent=role==='company'?'Manage job listings and recruitment. New companies require approval.':role==='admin'?'Use your configured administrator credentials.':'Analyze, build and improve your resume, then track your career journey.';
    document.querySelector('#authSubmit span').textContent=signup?'Create account':'Sign in';
    document.getElementById('authPassword').autocomplete=signup?'new-password':'current-password';
    document.getElementById('authSwitch').classList.toggle('hidden',role==='admin');
    document.getElementById('authSwitch').innerHTML=signup?'Already registered? <a href="#" data-switch="login">Sign in</a>':'New here? <a href="#" data-switch="signup">Create an account</a>';
    showError('');
    if(role==='student')renderGoogle();
  }
  document.querySelectorAll('.role-tab').forEach(t=>t.onclick=()=>{role=t.dataset.role;document.getElementById('authPassword').value='';setMode('login');});
  function showError(msg) {
    const el = document.getElementById('authError');
    el.textContent = msg;
    el.classList.toggle('hidden', !msg);
  }

  function renderUserChrome() {
    const card = document.getElementById('userCard');
    const menu = document.getElementById('userMenu');
    if (!currentUser) { card.innerHTML = ''; menu.innerHTML = ''; return; }
    const u = currentUser;
    card.innerHTML = `${avatar(u)}<div class="user-meta"><strong>${esc(u.name)}</strong><small>${esc(u.email)}</small></div>
      <button class="icon-btn small" id="logoutSide" title="Sign out" aria-label="Sign out"><i data-lucide="log-out"></i></button>`;
    menu.innerHTML = `<button class="user-chip" id="userChip" aria-haspopup="true">${avatar(u, 'sm')}<span>${esc(u.name.split(' ')[0])}</span><i data-lucide="chevron-down"></i></button>
      <div class="user-dropdown hidden" id="userDropdown">
        <div class="ud-head">${avatar(u)}<div><strong>${esc(u.name)}</strong><small>${esc(u.email)}</small></div></div>
        <span class="ud-badge">${u.provider === 'google' ? 'Google account' : 'Email account'}</span>
        <button data-go="history"><i data-lucide="history"></i> My History</button>
        <button data-go="builder"><i data-lucide="file-pen-line"></i> Resume Builder</button>
        <button id="logoutTop" class="danger"><i data-lucide="log-out"></i> Sign out</button>
      </div>`;
    document.getElementById('logoutSide').onclick = logout;
    document.getElementById('logoutTop').onclick = logout;
    document.getElementById('userChip').onclick = e => { e.stopPropagation(); document.getElementById('userDropdown').classList.toggle('hidden'); };
    menu.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { document.getElementById('userDropdown').classList.add('hidden'); navTo(b.dataset.go); });
    if (window.lucide) lucide.createIcons();
  }
  document.addEventListener('click', () => document.getElementById('userDropdown')?.classList.add('hidden'));

  function signedIn(user) {
    currentUser = user;
    gate.classList.remove('show');
    document.body.classList.remove('gated');
    renderUserChrome();
    navTo(new URLSearchParams(location.search).get('view')==='career'?'career':'home');
  }

  function showGate() {
    currentUser = null;
    if(typeof state!=='undefined'){state.builder=emptyBuilder();state.editResumeId=null;state.resumeFile=null;state.analysis=null;state.careerMessages=[];document.querySelectorAll('.view').forEach(v=>v.innerHTML='');}
    renderUserChrome();
    gate.classList.add('show');
    document.body.classList.add('gated');
    renderGoogle();
    if (window.lucide) lucide.createIcons();
  }

  async function logout() {
    try { await call('/api/auth/logout', {}); } catch {}
    try { window.google?.accounts?.id?.disableAutoSelect(); } catch {}
    document.getElementById('authPassword').value = '';
    showGate();
  }

  async function onGoogleCredential(resp) {
    if(role!=='student')return;
    showError('');
    try { const { user } = await call('/api/auth/google', { credential: resp.credential }); signedIn(user); }
    catch (err) { showError(err.message); }
  }

  let googleInitDone = false;
  function renderGoogle(attempt = 0) {
    if(role!=='student')return;
    const fallback = document.getElementById('googleFallback');
    const target = document.getElementById('googleBtn');
    if (!config.googleClientId) {
      fallback.classList.remove('hidden');
      fallback.onclick = () => showError('Google sign-in is not set up yet. Add your GOOGLE_CLIENT_ID to the .env file and restart the server (see README).');
      return;
    }
    if (!window.google?.accounts?.id) {
      if (attempt < 40) setTimeout(() => renderGoogle(attempt + 1), 150);
      else { fallback.classList.remove('hidden'); fallback.onclick = () => showError('Could not load Google sign-in. Check your internet connection.'); }
      return;
    }
    fallback.classList.add('hidden');
    if (!googleInitDone) {
      google.accounts.id.initialize({ client_id: config.googleClientId, callback: onGoogleCredential, ux_mode: 'popup' });
      googleInitDone = true;
    }
    target.innerHTML = '';
    google.accounts.id.renderButton(target, {
      theme: document.documentElement.dataset.theme === 'dark' ? 'filled_black' : 'outline',
      size: 'large', shape: 'pill', text: 'continue_with', width: Math.min(360, target.parentElement.clientWidth || 360),
    });
  }

  document.querySelectorAll('.auth-tab').forEach(t => t.onclick = () => setMode(t.dataset.authTab));
  document.getElementById('authSwitch').addEventListener('click', e => {
    const a = e.target.closest('[data-switch]'); if (!a) return; e.preventDefault(); setMode(a.dataset.switch);
  });
  document.getElementById('toggleAuthPassword').onclick = () => {
    const i = document.getElementById('authPassword'); i.type = i.type === 'password' ? 'text' : 'password';
  };
  document.getElementById('authForm').addEventListener('submit', async e => {
    e.preventDefault();
    const name = document.getElementById('authName').value.trim();
    const email = document.getElementById('authEmail').value.trim();
    const password = document.getElementById('authPassword').value;
    if (mode === 'signup' && name.length < 2) return showError('Please enter your full name.');
    if (role!=='admin' && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) return showError('Please enter a valid email address.');
    if (password.length < (mode === 'signup' ? 8 : 1)) return showError(mode === 'signup' ? 'Password must be at least 8 characters.' : 'Please enter your password.');
    const btn = document.getElementById('authSubmit'); btn.disabled = true; btn.classList.add('loading');
    try {
      if(role==='admin'){await call('/api/admin/login',{id:email,password});location.href='/admin';return;}
      if(role==='company'){await call('/api/company/'+(mode==='signup'?'register':'login'),{name,email,password,contact:document.getElementById('authContact').value,website:document.getElementById('authWebsite').value});location.href='/company';return;}
      const {user}=await call(mode==='signup'?'/api/auth/signup':'/api/auth/login',{name,email,password});signedIn(user);
    } catch (err) { showError(err.message); }
    finally { btn.disabled = false; btn.classList.remove('loading'); }
  });

  /* ---------- My History view ---------- */
  window.renderHistory = async function () {
    const root = document.getElementById('view-history');
    root.innerHTML = `<div class="history-head"><div><span class="eyebrow">Private to you</span><h1>My History</h1><p class="muted">Every resume you analysed or saved while signed in.</p></div></div><div class="history-loading">Loading…</div>`;
    try {
      const { analyses, resumes } = await call('/api/me/history');
      const avg = analyses.length ? Math.round(analyses.reduce((n, a) => n + a.ats, 0) / analyses.length) : 0;
      const best = analyses.reduce((m, a) => Math.max(m, a.ats), 0);
      const tone = s => (s >= 75 ? 'good' : s >= 50 ? 'mid' : 'low');
      root.innerHTML = `
        <div class="history-head"><div><span class="eyebrow">Private to you</span><h1>My History</h1><p class="muted">Every resume you analysed or saved while signed in.</p></div>
          <button class="btn primary" id="histNew"><i data-lucide="plus"></i> New analysis</button></div>
        <div class="history-stats">
          <div class="hs"><small>Analyses</small><strong>${analyses.length}</strong></div>
          <div class="hs"><small>Average ATS</small><strong>${avg}<em>%</em></strong></div>
          <div class="hs"><small>Best score</small><strong>${best}<em>%</em></strong></div>
          <div class="hs"><small>Saved resumes</small><strong>${resumes.length}</strong></div>
        </div>
        <div class="history-card">
          <h3>Resume analyses</h3>
          ${analyses.length ? `<div class="history-list">${analyses.map(a => `
            <div class="history-row">
              <span class="score-pill ${tone(a.ats)}">${a.ats}</span>
              <div class="hr-main"><strong>${esc(a.role)}</strong><small>${new Date(a.createdAt).toLocaleString()} • ${a.found.length} skills matched • ${a.missing.length} missing</small>
                ${a.missing.length ? `<div class="hr-tags">${a.missing.slice(0, 5).map(m => `<span>${esc(m)}</span>`).join('')}</div>` : ''}</div>
              <div class="hr-bars"><span>Keywords ${a.keyword}%</span><span>Format ${a.format_score}%</span><span>Impact ${a.impact}%</span></div>
              <button class="icon-btn small" data-del="${a.id}" title="Delete" aria-label="Delete analysis"><i data-lucide="trash-2"></i></button>
            </div>`).join('')}</div>`
          : `<div class="history-empty"><i data-lucide="file-search-2"></i><p>No analyses yet. Run your first resume analysis to see it here.</p></div>`}
        </div>
        <div class="history-card">
          <h3>Saved resumes</h3>
          ${resumes.length ? `<div class="history-list">${resumes.map(r => `
            <div class="history-row"><span class="score-pill doc"><i data-lucide="file-text"></i></span>
              <div class="hr-main"><strong>${esc(r.label || r.name || 'Untitled resume')}</strong><small>${esc(r.email || '')} • ${new Date(r.createdAt).toLocaleString()}</small></div><button class="btn small" data-res-edit="${r.id}">Edit</button><button class="btn small" data-res-name="${r.id}">Rename</button><button class="btn small" data-res-delete="${r.id}">Delete</button></div>`).join('')}</div>`
          : `<div class="history-empty"><i data-lucide="file-pen-line"></i><p>Resumes you save from the Resume Builder appear here.</p></div>`}
        </div>`;
      root.querySelectorAll('[data-res-edit]').forEach(b=>b.onclick=async()=>{try{const x=await API.json('/api/resumes/'+b.dataset.resEdit);state.builder={...emptyBuilder(),...x.data};state.builderTemplate=x.data.template||'Modern';state.editResumeId=x.id;navTo('builder');}catch(e){toast(e.message,'error');}});
      root.querySelectorAll('[data-res-name]').forEach(b=>b.onclick=async()=>{const label=prompt('Saved resume label');if(!label)return;try{await patch('/api/resumes/'+b.dataset.resName,{label});window.renderHistory();}catch(e){toast(e.message,'error');}});
      root.querySelectorAll('[data-res-delete]').forEach(b=>b.onclick=async()=>{if(!confirm('Delete this saved resume?'))return;try{await API.json('/api/resumes/'+b.dataset.resDelete,{method:'DELETE'});if(state.editResumeId===+b.dataset.resDelete)state.editResumeId=null;window.renderHistory();}catch(e){toast(e.message,'error');}});
      document.getElementById('histNew').onclick = () => navTo('analyzer');
      root.querySelectorAll('[data-del]').forEach(b => b.onclick = async () => {
        if (!confirm('Delete this analysis from your history?')) return;
        try { await fetch(`/api/me/analyses/${b.dataset.del}`, { method: 'DELETE', credentials: 'include' }); window.renderHistory(); }
        catch { toast('Could not delete analysis.', 'error'); }
      });
      if (window.lucide) lucide.createIcons();
    } catch (err) {
      root.textContent = err.message;
    }
  };

  window.SRAuth = { showGate, user: () => currentUser };

  window.addEventListener('DOMContentLoaded', async () => {
    setMode('login');
    try { config = await call('/api/config'); } catch {}
    if(role==='company'||role==='admin'){showGate();return;}
    try {
      const { user } = await call('/api/auth/me');
      if (user) signedIn(user); else showGate();
    } catch { showGate(); }
  });
})();
