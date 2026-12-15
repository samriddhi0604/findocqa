// In-browser stand-in for the API, used when no server is reachable (the GitHub Pages demo).
// It mirrors Python demo mode (app/rag/demo.py): word-hash vectors for search, and the
// best-matching sentences as the "answer". It is not the real OpenAI-backed pipeline.
window.StaticEngine = (() => {
  const SIZE = 512, K = 3, CHUNK = 1000, OVERLAP = 150;
  const STOP = new Set('the a an of to in on and or is was were are for by with what how much many did does do that this it its as at from be than which who when'.split(' '));
  const words = (t) => (t.toLowerCase().match(/[a-z0-9$%.]+/g) || []).map((w) => w.replace(/^\.+|\.+$/g, '')).filter((w) => w && !STOP.has(w));
  const fnv = (s) => { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; };
  const embed = (t) => {
    const v = new Float32Array(SIZE);
    words(t).forEach((w) => { v[fnv(w) % SIZE] += 1; });
    const n = Math.sqrt(v.reduce((a, x) => a + x * x, 0)) || 1;
    return v.map((x) => x / n);
  };
  const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);

  const docs = []; // {id, filename, num_chunks, created_at, chunks:[{chunk_index,page,text,vec}]}
  let nextId = 1;

  function split(text) {
    const flat = text.replace(/\s+/g, ' ').trim();
    const out = [];
    for (let i = 0; i < flat.length; i += CHUNK - OVERLAP) {
      out.push(flat.slice(i, i + CHUNK));
      if (i + CHUNK >= flat.length) break;
    }
    return out;
  }

  function add(filename, chunks) {
    const doc = {
      id: nextId++, filename, num_chunks: chunks.length, created_at: new Date().toISOString(),
      chunks: chunks.map((c, i) => ({ chunk_index: c.chunk_index ?? i, page: c.page ?? null, text: c.text, vec: embed(c.text) })),
    };
    docs.push(doc);
    return pub(doc);
  }
  const pub = (d) => ({ id: d.id, filename: d.filename, num_chunks: d.num_chunks, created_at: d.created_at });

  function answer(question, hits) {
    const wanted = new Set(words(question));
    const sents = [];
    hits.forEach((h) => h.text.replace(/\s+/g, ' ').split(/(?<=[.!?])\s+/).forEach((s) => sents.push({ s: s.trim(), w: new Set(words(s)) })));
    // Words found in many sentences (like "total") say little; rarer words count more.
    const df = (w) => sents.reduce((n, x) => n + (x.w.has(w) ? 1 : 0), 0);
    const scored = sents.map((x) => {
      let score = 0; wanted.forEach((w) => { if (x.w.has(w)) score += 1 / df(w); });
      return [score, x.s];
    }).filter((x) => x[0] > 0);
    if (!scored.length) return 'The retrieved excerpts do not seem to contain an answer to that question.';
    scored.sort((a, b) => b[0] - a[0]);
    return scored.slice(0, 2).map((x) => x[1]).join(' ');
  }

  async function addSample(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error('Sample data not found.');
    return add('meridian-freight-fy2026-sample.pdf', await res.json());
  }

  return {
    health: () => ({ status: 'ok', mode: 'static', embedding_model: 'in-browser word hashing (demo)', llm_model: 'extractive (demo)', chunk_size: CHUNK, chunk_overlap: OVERLAP, retrieval_k: K }),
    list: () => ({ documents: docs.map(pub) }),
    addSample,
    addText: (name, text) => {
      const parts = split(text);
      if (!parts.length) throw new Error('Paste some text first.');
      return add(name, parts.map((t) => ({ text: t })));
    },
    remove: (id) => { const i = docs.findIndex((d) => d.id === id); if (i >= 0) docs.splice(i, 1); return { id, deleted: true }; },
    query(id, question) {
      const d = docs.find((x) => x.id === id);
      if (!d) throw new Error('Document not found.');
      const t0 = performance.now();
      const q = embed(question);
      const hits = d.chunks.map((c) => ({ c, s: dot(q, c.vec) })).sort((a, b) => b.s - a.s).slice(0, K).map((x) => x.c);
      return {
        document_id: id, question, answer: answer(question, hits),
        sources: hits.map((c) => ({ chunk_index: c.chunk_index, page: c.page, text: c.text.slice(0, 300) })),
        latency_ms: performance.now() - t0,
      };
    },
  };
})();
