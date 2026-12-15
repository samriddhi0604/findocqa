// FinDocQA web UI: plain JavaScript, no build step. Talks to the same REST API as any other client.
(() => {
  const $ = (id) => document.getElementById(id);
  const KEY_STORE = 'findocqa.key';
  const EMAIL_STORE = 'findocqa.email';
  const SAMPLE_URL = 'sample/meridian-freight-fy2026-sample.pdf';
  const SAMPLE_NAME = 'meridian-freight-fy2026-sample.pdf';

  const SAMPLE_QUESTIONS = [
    'What was total revenue and how much did it grow?',
    'How much debt does the company have?',
    'What are the main risks?',
  ];
  const GENERIC_QUESTIONS = [
    'What was total revenue?',
    'What are the main risk factors?',
    'What is the outlook for next year?',
  ];

  const state = { key: null, email: null, docs: [], active: null, busy: false, static: false };
  const SAMPLE_CHUNKS_URL = 'sample/chunks.json';

  // ---------- storage ----------
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode: keep in memory only */ } },
    del(k) { try { localStorage.removeItem(k); } catch { /* ignore */ } },
  };

  // ---------- helpers ----------
  let toastTimer;
  function toast(msg, isError = false) {
    const t = $('toast');
    t.textContent = msg;
    t.className = 'toast' + (isError ? ' is-error' : '');
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, isError ? 6000 : 3000);
  }

  // Static mode: no server, so the browser plays the part of the API (see static-engine.js).
  async function staticApi(path, opts) {
    const E = window.StaticEngine;
    const method = opts.method || 'GET';
    if (path === '/health') return E.health();
    if (path === '/auth/register') return { email: opts.json.email, api_key: 'browser-demo-key' };
    if (path === '/documents' && method === 'GET') return E.list();
    if (path === '/documents/upload') throw new Error('Uploading PDFs needs the real server. In this hosted demo, use the sample filing or paste text.');
    if (path === '/query') return E.query(opts.json.document_id, opts.json.question);
    const del = path.match(/^\/documents\/(\d+)$/);
    if (del && method === 'DELETE') return E.remove(Number(del[1]));
    throw new Error('Not available in the hosted demo.');
  }

  async function api(path, opts = {}) {
    if (state.static) return staticApi(path, opts);
    const headers = { ...(opts.headers || {}) };
    if (state.key) headers['X-API-Key'] = state.key;
    if (opts.json !== undefined) {
      headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(opts.json);
    }
    let res;
    try {
      res = await fetch(path, { method: opts.method || 'GET', headers, body: opts.body });
    } catch {
      throw new Error('Could not reach the server.');
    }
    let data = null;
    try { data = await res.json(); } catch { /* empty body */ }
    if (!res.ok) {
      let detail = data && data.detail;
      if (Array.isArray(detail)) detail = detail.map((d) => d.msg).join('; ');
      if (res.status === 401) signOut(true);
      throw new Error(detail || `Request failed (${res.status}).`);
    }
    return data;
  }

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }

  // ---------- health / mode ----------
  async function loadHealth() {
    try {
      let h = null;
      try {
        const r = await fetch('/health');
        const ct = r.headers.get('content-type') || '';
        if (r.ok && ct.includes('json')) h = await r.json();
      } catch { /* no server */ }
      if (!h) { state.static = true; h = window.StaticEngine.health(); document.body.classList.add('is-static'); }
      const pill = $('mode-pill');
      const label = { live: 'Live', demo: 'Demo mode', static: 'Hosted demo' }[h.mode] || h.mode;
      pill.hidden = false;
      pill.textContent = label;
      pill.className = 'pill' + (h.mode === 'live' ? '' : ' pill--demo');
      $('demo-banner').hidden = h.mode === 'live';
      if (h.mode === 'static') {
        $('demo-banner').innerHTML = '<strong>Hosted demo.</strong> This page runs entirely in your browser on a made-up sample filing: no server, no AI model. Search matches shared words and the answer is the best-matching sentences, so it shows how the app works, not the real answer quality. The full app (PDF upload, OpenAI embeddings and answers) runs from the repo.';
      }
      document.querySelectorAll('[data-k]').forEach((n) => {
        const v = h[n.dataset.k];
        if (v !== null && v !== undefined) n.textContent = v;
      });
    } catch { /* the page still works without this */ }
  }

  // ---------- auth ----------
  function renderAuth() {
    const signedIn = !!state.key;
    $('key-form').hidden = signedIn;
    $('key-ready').hidden = !signedIn;
    $('who').textContent = state.email || 'your account';
    $('drop').classList.toggle('is-disabled', !signedIn);
    $('sample-btn').disabled = !signedIn || state.busy;
    if (!signedIn) { state.docs = []; state.active = null; renderDocs(); renderAsk(); }
  }

  function signOut(silent) {
    state.key = null; state.email = null;
    store.del(KEY_STORE); store.del(EMAIL_STORE);
    renderAuth();
    if (!silent) toast('Key forgotten in this browser.');
    else toast('That key was not accepted. Please create a new one.', true);
  }

  async function register() {
    const email = $('email').value.trim();
    if (!email) { toast('Enter an email address first.', true); return; }
    $('register-btn').disabled = true;
    try {
      const r = await api('/auth/register', { method: 'POST', json: { email } });
      state.key = r.api_key; state.email = r.email;
      store.set(KEY_STORE, r.api_key); store.set(EMAIL_STORE, r.email);
      renderAuth();
      toast('API key created. It is shown only once, and saved in this browser.');
      await loadDocs();
    } catch (e) {
      toast(e.message, true);
    } finally {
      $('register-btn').disabled = false;
    }
  }

  // ---------- documents ----------
  async function loadDocs() {
    if (!state.key) return;
    try {
      const r = await api('/documents');
      state.docs = r.documents;
      if (!state.docs.some((d) => d.id === state.active)) {
        state.active = state.docs.length ? state.docs[state.docs.length - 1].id : null;
      }
    } catch (e) { toast(e.message, true); }
    renderDocs(); renderAsk();
  }

  function renderDocs() {
    const ul = $('docs');
    ul.replaceChildren();
    state.docs.forEach((d) => {
      const li = el('li', d.id === state.active ? 'is-active' : '');
      li.append(el('span', 'docs__name', d.filename));
      li.append(el('span', 'docs__meta', `${d.num_chunks} pieces · id ${d.id}`));
      const del = el('button', 'docs__del', '×');
      del.title = 'Delete this document';
      del.setAttribute('aria-label', `Delete ${d.filename}`);
      del.addEventListener('click', (ev) => { ev.stopPropagation(); removeDoc(d); });
      li.append(del);
      li.addEventListener('click', () => { state.active = d.id; renderDocs(); renderAsk(); });
      ul.append(li);
    });
  }

  async function uploadFile(file) {
    if (!state.key) { toast('Create an API key first.', true); return; }
    if (!file.name.toLowerCase().endsWith('.pdf')) { toast('Only PDF files are supported.', true); return; }
    state.busy = true; renderBusy(true);
    toast(`Reading and indexing ${file.name}…`);
    try {
      const form = new FormData();
      form.append('file', file, file.name);
      const d = await api('/documents/upload', { method: 'POST', body: form });
      state.active = d.id;
      toast(`Indexed ${d.num_chunks} pieces from ${d.filename}.`);
      await loadDocs();
      $('question').focus();
    } catch (e) { toast(e.message, true); }
    finally { state.busy = false; renderBusy(false); }
  }

  async function useSample() {
    if (state.static) {
      try {
        const d = await window.StaticEngine.addSample(SAMPLE_CHUNKS_URL);
        state.active = d.id; toast(`Loaded ${d.num_chunks} pieces from the sample filing.`);
        await loadDocs();
        $('question').focus();
      } catch (e) { toast(e.message, true); }
      return;
    }
    try {
      const res = await fetch(SAMPLE_URL);
      if (!res.ok) throw new Error('Sample file not found.');
      const blob = await res.blob();
      await uploadFile(new File([blob], SAMPLE_NAME, { type: 'application/pdf' }));
    } catch (e) { toast(e.message, true); }
  }

  async function removeDoc(d) {
    if (!confirm(`Delete "${d.filename}" and its stored vectors?`)) return;
    try {
      await api(`/documents/${d.id}`, { method: 'DELETE' });
      toast('Document deleted.');
      await loadDocs();
    } catch (e) { toast(e.message, true); }
  }

  function renderBusy(b) {
    $('sample-btn').disabled = b || !state.key;
    $('drop').classList.toggle('is-disabled', b || !state.key);
  }

  // ---------- ask ----------
  function activeDoc() { return state.docs.find((d) => d.id === state.active) || null; }

  function renderAsk() {
    const d = activeDoc();
    $('ask-title').textContent = d ? d.filename : 'Pick a document to begin.';
    $('ask-sub').textContent = d
      ? `${d.num_chunks} searchable pieces. Answers use only this document.`
      : (state.key ? 'Add a PDF on the left, or try the sample filing.' : 'Create a key, then add a PDF on the left.');
    $('question').disabled = !d;
    $('ask-btn').disabled = !d;
    const chips = $('chips');
    chips.replaceChildren();
    if (d) {
      const list = d.filename === SAMPLE_NAME ? SAMPLE_QUESTIONS : GENERIC_QUESTIONS;
      list.forEach((q) => {
        const c = el('button', 'chip', q);
        c.type = 'button';
        c.addEventListener('click', () => { $('question').value = q; $('question').focus(); });
        chips.append(c);
      });
    }
  }

  function sourcesBlock(sources) {
    const wrap = el('details', 'sources');
    wrap.open = true;
    wrap.append(el('summary', '', `Sources (${sources.length})`));
    sources.forEach((s) => {
      const box = el('div', 'src');
      const page = s.page === null || s.page === undefined ? '?' : s.page + 1;
      box.append(el('div', 'src__tag', `page ${page} · piece ${s.chunk_index}`));
      box.append(el('div', 'src__text', s.text));
      wrap.append(box);
    });
    return wrap;
  }

  async function ask(ev) {
    ev.preventDefault();
    const d = activeDoc();
    const q = $('question').value.trim();
    if (!d || !q) return;

    const turn = el('article', 'turn is-loading');
    turn.append(el('p', 'turn__q', q));
    const a = el('p', 'turn__a');
    a.append(document.createTextNode('Reading the document'), el('span', 'dots'));
    turn.append(a);
    $('thread').prepend(turn);
    $('question').value = '';
    $('ask-btn').disabled = true;

    try {
      const r = await api('/query', { method: 'POST', json: { document_id: d.id, question: q } });
      turn.classList.remove('is-loading');
      a.textContent = r.answer;
      const meta = el('div', 'turn__meta');
      meta.append(el('span', '', r.latency_ms < 1000 ? `${Math.max(1, Math.round(r.latency_ms))} ms` : `${(r.latency_ms / 1000).toFixed(2)} s`));
      meta.append(el('span', '', `${r.sources.length} sources`));
      meta.append(el('span', '', d.filename));
      turn.append(meta);
      if (r.sources.length) turn.append(sourcesBlock(r.sources));
    } catch (e) {
      turn.classList.remove('is-loading'); turn.classList.add('is-error');
      a.textContent = e.message;
    } finally {
      $('ask-btn').disabled = !activeDoc();
    }
  }

  // ---------- wire up ----------
  function init() {
    $('register-btn').addEventListener('click', register);
    $('email').addEventListener('keydown', (e) => { if (e.key === 'Enter') register(); });
    $('forget-btn').addEventListener('click', () => signOut(false));
    $('sample-btn').addEventListener('click', useSample);
    $('paste-btn').addEventListener('click', async () => {
      try {
        const d = window.StaticEngine.addText('pasted-text', $('paste-text').value);
        $('paste-text').value = ''; state.active = d.id;
        toast(`Indexed ${d.num_chunks} pieces from your text.`);
        await loadDocs();
      } catch (e) { toast(e.message, true); }
    });
    $('ask-form').addEventListener('submit', ask);
    $('question').addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) $('ask-form').requestSubmit();
    });

    const drop = $('drop');
    $('file').addEventListener('change', (e) => {
      const f = e.target.files[0]; e.target.value = '';
      if (f) uploadFile(f);
    });
    ['dragenter', 'dragover'].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.add('is-over'); }));
    ['dragleave', 'drop'].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.remove('is-over'); }));
    drop.addEventListener('drop', (e) => { const f = e.dataTransfer.files[0]; if (f) uploadFile(f); });

    state.key = store.get(KEY_STORE);
    state.email = store.get(EMAIL_STORE);
    renderAuth(); renderAsk();
    loadHealth().then(() => {
      if (state.static) {
        state.key = 'browser-demo-key'; state.email = 'this browser';
        renderAuth(); renderAsk(); loadDocs();
      } else if (state.key) loadDocs();
    });
  }

  init();
})();
