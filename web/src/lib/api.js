// Thin client for the OwnRAG FastAPI server. VITE_API_BASE lets the frontend live on another host.
const BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')

async function req(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, opts)
  if (!res.ok) {
    let detail = `${res.status}`
    try { detail = (await res.json()).detail || detail } catch { /* not json */ }
    throw new Error(detail)
  }
  return res.json()
}

const json = (body) => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

export const api = {
  overview: () => req('/api/overview'),
  papers: () => req('/api/papers'),
  evaluation: () => req('/api/eval'),
  ask: (question, opts = {}) => req('/api/ask', json({ question, ...opts })),
  compare: (query) => req('/api/compare', json({ query })),
  analyze: (file) => {
    const fd = new FormData()
    if (file) fd.append('file', file)
    else fd.append('demo', 'true')
    return req('/api/analyze', { method: 'POST', body: fd })
  },
  paperAsk: (session_id, question, paper = {}) => req('/api/paper/ask', json({ session_id, question, ...paper })),
}

export const MODE_LABELS = {
  'bm25+lsa': 'BM25 + LSA',
  hybrid: 'BM25 + LSA + Dense',
  bm25: 'BM25',
  lsa: 'LSA',
  dense: 'Dense',
  'bm25+dense': 'BM25 + Dense',
}
