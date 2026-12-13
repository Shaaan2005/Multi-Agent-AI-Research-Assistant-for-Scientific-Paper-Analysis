import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { api } from '../lib/api'
import { scrollToId } from '../lib/motion'
import SplitText from '../components/reactbits/SplitText'
import './AnalyzePaper.css'

const EASE = [0.22, 1, 0.36, 1]
const MAX_MB = Number(import.meta.env.VITE_MAX_UPLOAD_MB) || 25   // serverless hosts cap request bodies (Vercel: 4.5 MB)
const STAGES = ['Uploading PDF', 'Document agent: parsing pages', 'Chunking into passages', 'Indexing with BM25', 'Summariser + analyst agents', 'Matching against our library']
const PAPER_QS = ['What datasets were used?', 'What method does the paper propose?', 'What are the limitations?', 'How does it compare with the baselines?']
const titleCase = (t) => (t && t === t.toUpperCase() ? t.toLowerCase().replace(/(^|[\s:(-])([a-z])/g, (m, a, b) => a + b.toUpperCase()).replace(/\bLora\b/g, 'LoRA').replace(/ (Of|And|For|With|In|On|The|A|An|To|Via|By)(?= )/g, (m) => m.toLowerCase()) : t)

function TypedLog({ lines }) {
  const [n, setN] = useState(0)
  const box = useRef(null)
  useEffect(() => {
    setN(0)
    const id = setInterval(() => setN((x) => { if (x >= lines.length) { clearInterval(id); return x } return x + 1 }), 120)
    return () => clearInterval(id)
  }, [lines])
  useEffect(() => { box.current && (box.current.scrollTop = box.current.scrollHeight) }, [n])
  return (
    <div className="log" ref={box} data-lenis-prevent>
      {lines.slice(0, n).map((l, i) => {
        const m = l.match(/^\[(.*?)\]\s*\[(.*?)\]\s*(.*)$/)
        return (
          <motion.div key={i} className="log-line" initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.3 }}>
            {m ? <><span className="t">{m[1]}</span><span className="a">{m[2]}</span><span>{m[3]}</span></> : l}
          </motion.div>
        )
      })}
      {n < lines.length && <span className="log-caret" />}
    </div>
  )
}

function CitedText({ text, cites }) {
  const page = Object.fromEntries((cites || []).map((c) => [c.n, c]))
  return text.split(/(\[\d+\])/).map((seg, i) => {
    const m = seg.match(/^\[(\d+)\]$/)
    if (!m) return <span key={i}>{seg}</span>
    const c = page[Number(m[1])]
    return c ? <span key={i} className="pcite mono" title={c.section}>p.{c.page}</span> : null
  })
}

export default function AnalyzePaper() {
  const [drag, setDrag] = useState(false)
  const [busy, setBusy] = useState(false)
  const [stage, setStage] = useState(0)
  const [err, setErr] = useState('')
  const [res, setRes] = useState(null)
  const [fileName, setFileName] = useState('')
  const fileRef = useRef(null)

  useEffect(() => {
    if (!busy) return
    setStage(0)
    const id = setInterval(() => setStage((s) => Math.min(s + 1, STAGES.length - 1)), 1500)
    return () => clearInterval(id)
  }, [busy])

  const analyze = async (file) => {
    if (file && file.type && file.type !== 'application/pdf') { setErr('Please choose a PDF file.'); return }
    if (file && file.size > MAX_MB * 1024 * 1024) { setErr(`That PDF is larger than ${MAX_MB} MB.`); return }
    setErr(''); setBusy(true); setFileName(file ? file.name : 'sample_lora_paper.pdf')
    try {
      setRes(await api.analyze(file))
      requestAnimationFrame(() => scrollToId('analyze-out', -96))   // clear the fixed nav bar
    } catch (e) {
      setErr(e.message.includes('Failed to fetch') ? 'The API is not reachable.' : e.message)
    } finally {
      setBusy(false)
    }
  }

  const openPicker = () => { if (!busy) fileRef.current?.click() }

  const onDrop = (e) => {
    e.preventDefault(); setDrag(false)
    const f = e.dataTransfer.files?.[0]
    if (f) analyze(f)
  }

  return (
    <section id="analyze" className="section analyze" data-dark>
      <div className="wrap">
        <div className="section-head">
          <p className="eyebrow">Your paper · the multi-agent pipeline</p>
          <SplitText tag="h2" className="display" text="Bring your own paper." textAlign="left" effect="rise" splitType="words, chars" delay={22} duration={1.1} />
          <p className="lede">Drop a PDF. Our agents parse it, chunk it with the OwnRAG chunker, index it, write a brief where every line carries its page number, and then find its neighbours in our library.</p>
        </div>

        <div className="an-top">
          <div className={`drop ${drag ? 'is-drag' : ''} ${busy ? 'is-busy' : ''}`} onClick={openPicker}
            onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={onDrop}>
            <input ref={fileRef} type="file" accept="application/pdf,.pdf" className="sr-only" tabIndex={-1} aria-hidden="true" disabled={busy}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) analyze(f); e.target.value = '' }} />
            <svg className="drop-art" viewBox="0 0 120 140" aria-hidden="true">
              <path d="M18 8h62l26 26v96a6 6 0 0 1-6 6H18a6 6 0 0 1-6-6V14a6 6 0 0 1 6-6z" />
              <path d="M80 8v26h26" />
              {[52, 64, 76, 88, 100].map((y, i) => <line key={y} x1="28" x2={i % 2 ? 76 : 92} y1={y} y2={y} />)}
              <text x="28" y="40" className="pdf">PDF</text>
            </svg>
            {busy ? (
              <div className="drop-busy">
                <span className="spinner" />
                <AnimatePresence mode="wait">
                  <motion.span key={stage} className="mono" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}>{STAGES[stage]}…</motion.span>
                </AnimatePresence>
                <small className="mono">{fileName}</small>
              </div>
            ) : (
              <div className="drop-copy">
                <b className="display">Upload your paper</b>
                <span>Drag a PDF here, or use the button · up to {MAX_MB} MB · nothing is stored</span>
                <button type="button" className="btn accent drop-pick" onClick={(e) => { e.stopPropagation(); openPicker() }}>Choose a PDF <span className="arrow">↑</span></button>
              </div>
            )}
          </div>
          <div className="an-side">
            <p>No paper at hand? Run the full pipeline on the LoRA paper (26 pages).</p>
            <button className="btn accent" onClick={() => analyze(null)} disabled={busy}>Analyse the LoRA paper <span className="arrow">→</span></button>
            <ul className="an-agents mono">
              <li><i />Document processing agent</li>
              <li><i />OwnRAG chunker + BM25</li>
              <li><i />Summariser & research analyst</li>
              <li><i />Answer agent with citation guard</li>
            </ul>
            {err && <p className="an-err mono" role="alert">{err}</p>}
          </div>
        </div>

        <AnimatePresence>
          {res && <Result key={res.session_id} res={res} />}
        </AnimatePresence>
      </div>
    </section>
  )
}

function Result({ res }) {
  const m = res.metadata
  const brief = res.brief
  const an = res.analysis || {}
  const cards = brief
    ? brief.map((b) => ({ k: b.key, label: b.label, body: <CitedText text={b.text} cites={b.cites} /> }))
    : [
        { k: 'sum', label: 'Executive summary', body: String(res.summary?.executive_summary || '') },
        { k: 'problem', label: 'Research problem', body: String(an.research_problem || '') },
        { k: 'method', label: 'Method', body: String(an.methodology || '') },
        { k: 'data', label: 'Datasets & benchmarks', body: String(an.datasets_benchmarks || '') },
        { k: 'results', label: 'Key results', body: String(an.key_results || '') },
        { k: 'limits', label: 'Limitations', body: String(an.limitations || '') },
      ]
  return (
    <motion.div id="analyze-out" className="an-out" initial={{ opacity: 0, y: 40 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.9, ease: EASE }}>
      <div className="an-head">
        <div>
          <span className="mono an-kicker">Analysed in {res.seconds} s · {res.generator.label}</span>
          <h3 className="display">{titleCase(m.title)}</h3>
          <div className="an-facts mono">
            <span>{m.num_pages} pages</span><span>{res.n_passages} passages</span>
            {res.sections.map((s) => <span key={s}>{s}</span>)}
          </div>
        </div>
        <TypedLog lines={res.logs} />
      </div>

      <div className="brief">
        {cards.map((c, i) => (
          <motion.article key={c.k} className="brief-card lit" initial={{ opacity: 0, y: 30 }} whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: '-10% 0px' }} transition={{ delay: i * 0.07, duration: 0.8, ease: EASE }}>
            <span className="mono">0{i + 1} · {c.label}</span>
            <p>{c.body}</p>
          </motion.article>
        ))}
      </div>

      <PaperQA sid={res.session_id} title={m.title} passages={res.passages} />

      {res.related?.length > 0 && (
        <div className="related">
          <h4 className="mono">Closest papers in our library</h4>
          <div className="related-row">
            {res.related.map((p, i) => (
              <motion.a key={p.id} href={p.url} target="_blank" rel="noreferrer" className="rel-card"
                initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.06, duration: 0.7, ease: EASE }}>
                <span className="mono">{p.topic}</span>
                <b>{p.title}</b>
                <small className="mono">{p.year} · matched p.{p.page} ↗</small>
              </motion.a>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  )
}

function PaperQA({ sid, title, passages }) {
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const [thread, setThread] = useState([])
  const [err, setErr] = useState('')
  const ask = async (question) => {
    const text = (question ?? q).trim()
    if (text.length < 3) return
    setBusy(true); setErr(''); setQ('')
    try {
      const r = await api.paperAsk(sid, text, { title, passages })
      setThread((t) => [{ q: text, ...r }, ...t])
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return (
    <div className="pqa">
      <h4 className="display">Ask this paper</h4>
      <form className="pqa-form" onSubmit={(e) => { e.preventDefault(); ask() }}>
        <label htmlFor="pqa-q" className="sr-only">Question about this paper</label>
        <input id="pqa-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about methods, data, results…" />
        <button className="btn accent" disabled={busy}>{busy ? <span className="spinner" /> : 'Ask'}</button>
      </form>
      <div className="pqa-sugg">{PAPER_QS.map((x) => <button key={x} className="chip" onClick={() => ask(x)} disabled={busy}>{x}</button>)}</div>
      {err && <p className="an-err mono">{err}</p>}
      <AnimatePresence initial={false}>
        {thread.map((t) => (
          <motion.div key={t.q + t.answer.length} className="pqa-item" layout initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease: EASE }}>
            <div className="pqa-q"><span className="mono">{t.intent.replace('_', ' ')}</span>{t.q}</div>
            <p className="pqa-a"><CitedText text={t.answer} cites={t.cites} /></p>
            <details>
              <summary className="mono">{t.chunks.length} passages retrieved · {t.answer_kind}</summary>
              {t.chunks.map((c) => <blockquote key={c.n}><span className="mono">[{c.n}] p.{c.page} · {c.section}</span>{c.text}</blockquote>)}
            </details>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
