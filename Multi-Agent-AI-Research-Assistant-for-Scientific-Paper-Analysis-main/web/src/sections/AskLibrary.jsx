import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { api, MODE_LABELS } from '../lib/api'
import SplitText from '../components/reactbits/SplitText'
import './AskLibrary.css'

const EASE = [0.22, 1, 0.36, 1]
const OFF_TOPIC = 'What is the best recipe for chocolate cake?'
const MODE_ORDER = ['bm25+lsa', 'hybrid', 'bm25', 'lsa', 'dense']
const MODE_NOTE = {
  'bm25+lsa': 'Default: best on our benchmark',
  hybrid: 'Adds dense vectors with weight 1.2',
  bm25: 'Exact-word baseline',
  lsa: 'Latent topics only',
  dense: 'Neural vectors only',
}

/** wrap words that start with a query stem in a highlighter mark */
function highlight(text, terms) {
  if (!terms?.length) return text
  const re = new RegExp(`\\b(${terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})[a-z]*`, 'gi')
  const out = []
  let last = 0, m, n = 0
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index))
    out.push(<mark key={n++} className="hl" style={{ transitionDelay: `${Math.min(n, 12) * 60}ms` }}>{m[0]}</mark>)
    last = m.index + m[0].length
  }
  out.push(text.slice(last))
  return out
}

function AnswerText({ text, onCite, evidenceCount }) {
  // paragraphs -> sentences/words with citation chips; each word fades up in sequence
  let w = 0
  const paras = text.split(/\n{2,}|\n(?=[-*•])/).filter(Boolean)
  return paras.map((p, pi) => (
    <p key={pi}>
      {p.replace(/\*\*/g, '').split(/(\[\d+\])/).map((seg, si) => {
        const c = seg.match(/^\[(\d+)\]$/)
        if (c) {
          const n = Number(c[1])
          const ok = n >= 1 && n <= evidenceCount
          return (
            <motion.button key={si} className={`cite-chip ${ok ? '' : 'bad'}`} onClick={() => ok && onCite(n)}
              initial={{ opacity: 0, scale: 0.4 }} animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.15 + w * 0.018, type: 'spring', stiffness: 420, damping: 18 }}
              title={ok ? `Jump to passage ${n}` : 'invalid citation'}>{n}</motion.button>
          )
        }
        return seg.split(/(\s+)/).map((tok, ti) => {
          if (/^\s+$/.test(tok) || !tok) return tok
          const d = 0.1 + w++ * 0.018
          return (
            <motion.span key={`${si}-${ti}`} className="aw" initial={{ opacity: 0, y: 8, filter: 'blur(4px)' }}
              animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }} transition={{ delay: d, duration: 0.5, ease: EASE }}>
              {tok}
            </motion.span>
          )
        })
      })}
    </p>
  ))
}

function Evidence({ e, i, terms, focused, cited }) {
  const ref = useRef(null)
  const [on, setOn] = useState(false)
  useEffect(() => {
    const io = new IntersectionObserver(([x]) => { if (x.isIntersecting) { setOn(true); io.disconnect() } }, { threshold: 0.35 })
    io.observe(ref.current)
    return () => io.disconnect()
  }, [])
  useEffect(() => {
    if (focused) ref.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [focused])
  const pages = e.page_start === e.page_end ? `p.${e.page_start}` : `pp.${e.page_start}–${e.page_end}`
  return (
    <motion.article ref={ref} id={`ev-${e.rank}`} layout
      className={`ev card lit ${on ? 'on' : ''} ${focused ? 'is-focused' : ''} ${cited ? 'is-cited' : ''}`}
      initial={{ opacity: 0, y: 40, rotate: i % 2 ? 0.6 : -0.6 }} animate={{ opacity: 1, y: 0, rotate: 0 }}
      exit={{ opacity: 0, y: -10 }} transition={{ delay: 0.06 * i, duration: 0.8, ease: EASE }}>
      <header>
        <span className="ev-rank display">{e.rank}</span>
        <div className="ev-title">
          <a href={e.paper.url} target="_blank" rel="noreferrer">{e.paper.title}</a>
          <span className="mono">{e.paper.authors.join(', ')} · {e.paper.year}</span>
        </div>
      </header>
      <div className="ev-meta mono">
        <span>{pages}</span><span>{e.heading || e.section}</span>
        {Object.entries(e.sources).map(([k, r]) => <span key={k} className={`src s-${k}`}>{k} #{r}</span>)}
        {cited && <span className="src s-cited">cited</span>}
      </div>
      <p className="ev-text">{highlight(e.text.length > 900 ? e.text.slice(0, 900) + '…' : e.text, terms)}</p>
    </motion.article>
  )
}

export default function AskLibrary({ overview, pending }) {
  const [q, setQ] = useState('')
  const [mode, setMode] = useState('bm25+lsa')
  const [k, setK] = useState(6)
  const [topics, setTopics] = useState([])
  const [showFilters, setShowFilters] = useState(false)
  const [loading, setLoading] = useState(false)
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')
  const [focus, setFocus] = useState(null)
  const inputRef = useRef(null)

  const modes = useMemo(() => MODE_ORDER.filter((m) => !overview?.modes || overview.modes.includes(m)), [overview])
  const allTopics = Object.keys(overview?.stats?.topics || {})
  const samples = overview?.samples || []

  const run = useCallback(async (question) => {
    const text = (question ?? q).trim()
    if (text.length < 2) { inputRef.current?.focus(); return }
    setQ(text); setLoading(true); setErr(''); setFocus(null)
    try {
      setRes(await api.ask(text, { mode, k, topics }))
    } catch (e) {
      setErr(e.message.includes('Failed to fetch') ? 'The API is not reachable. Start it with: uvicorn api.server:app --port 8000' : e.message)
    } finally {
      setLoading(false)
    }
  }, [q, mode, k, topics])

  useEffect(() => { if (pending?.q) run(pending.q) }, [pending]) // eslint-disable-line react-hooks/exhaustive-deps

  const cite = (n) => { setFocus(null); requestAnimationFrame(() => setFocus(n)) }
  const cited = new Set(res?.cited || [])
  const refused = res && res.status !== 'answered'
  const gate = res?.gate

  return (
    <section id="ask" className="section ask">
      <div className="wrap">
        <div className="section-head">
          <p className="eyebrow">Ask the library</p>
          <SplitText tag="h2" className="display" text="It cites, or it refuses." textAlign="left" effect="rise" splitType="words, chars" delay={22} duration={1.1} />
          <p className="lede">Answers are built only from passages our retrievers found. Click a citation to see the exact page it came from. Ask something outside the library and it will tell you so.</p>
        </div>

        <form id="ask-form" className="ask-form card lit" onSubmit={(e) => { e.preventDefault(); run() }}>
          <label htmlFor="ask-q" className="sr-only">Your question</label>
          <textarea id="ask-q" ref={inputRef} rows={2} value={q} placeholder="e.g. Why does retrieval reduce hallucination?"
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); run() } }} />
          <div className="ask-controls">
            <div className="seg" role="radiogroup" aria-label="Retriever">
              {modes.map((m) => (
                <button type="button" key={m} role="radio" aria-checked={mode === m} className={mode === m ? 'on' : ''}
                  onClick={() => setMode(m)} title={MODE_NOTE[m]}>
                  {mode === m && <motion.span layoutId="seg-pill" className="seg-pill" transition={{ type: 'spring', stiffness: 420, damping: 34 }} />}
                  <span>{MODE_LABELS[m]}</span>
                </button>
              ))}
            </div>
            <label className="kpick mono">
              Passages <b>{k}</b>
              <input type="range" min={3} max={10} value={k} onChange={(e) => setK(Number(e.target.value))} />
            </label>
            <button type="button" className={`chip ${topics.length ? 'has' : ''}`} aria-expanded={showFilters} onClick={() => setShowFilters((s) => !s)}>
              Topics {topics.length ? `· ${topics.length}` : ''} <span aria-hidden="true">{showFilters ? '−' : '+'}</span>
            </button>
            <button className="btn accent ask-go" type="submit" disabled={loading}>
              {loading ? <><span className="spinner" /> Reading</> : <>Ask <span className="arrow">→</span></>}
            </button>
          </div>
          <AnimatePresence initial={false}>
            {showFilters && (
              <motion.div className="topic-filter" initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.5, ease: EASE }}>
                <div className="topic-inner">
                  {allTopics.map((t) => (
                    <button type="button" key={t} className="chip" aria-pressed={topics.includes(t)}
                      onClick={() => setTopics((x) => (x.includes(t) ? x.filter((y) => y !== t) : [...x, t]))}>
                      {t} <small className="mono">{overview.stats.topics[t]}</small>
                    </button>
                  ))}
                  {topics.length > 0 && <button type="button" className="chip" onClick={() => setTopics([])}>Clear</button>}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </form>

        <div className="ask-samples">
          {samples.slice(0, 4).map((s) => <button key={s} className="chip" onClick={() => run(s)}>{s}</button>)}
          <button className="chip chip-off" onClick={() => run(OFF_TOPIC)}>Off-topic test: {OFF_TOPIC}</button>
        </div>

        {err && <p className="ask-err mono" role="alert">{err}</p>}

        <div className="ask-results" aria-live="polite" aria-busy={loading}>
          {loading && !res && (
            <div className="ask-grid">
              <div className="answer-card card"><div className="skeleton" style={{ height: 22, width: '40%' }} /><div className="skeleton" style={{ height: 120, marginTop: 18 }} /></div>
              <div className="ev-list">{[0, 1, 2].map((i) => <div key={i} className="card skeleton" style={{ height: 150 }} />)}</div>
            </div>
          )}
          <AnimatePresence mode="wait">
            {res && (
              <motion.div key={res.question + res.mode + res.total_ms} className={`ask-grid ${loading ? 'is-stale' : ''}`}
                initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.2 } }}>
                <div className="answer-col">
                  <motion.div className={`answer-card card ${refused ? 'is-refused' : ''}`}
                    initial={{ y: 30, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ duration: 0.8, ease: EASE }}>
                    <div className="answer-head">
                      <span className="mono muted">{res.answer_kind === 'llm' ? 'Generated from passages' : res.answer_kind === 'gate' ? 'Answerability gate' : 'Extractive answer'}</span>
                      <span className={`pill ${refused ? 'red' : 'green'} mono`}>{res.status === 'answered' ? 'Grounded' : res.status === 'blocked' ? 'Blocked: uncited' : 'Refused'}</span>
                    </div>
                    <h3 className="answer-q">{res.question}</h3>
                    {refused ? (
                      <div className="refusal">
                        <span className="refusal-stamp display" aria-hidden="true">Not in the library</span>
                        <p>{res.answer}</p>
                        {gate && !gate.answerable && (
                          <p className="muted">{gate.reason}{gate.unknown_terms?.length ? <> · words we have never seen: {gate.unknown_terms.map((t) => <code key={t}>{t}</code>)}</> : null}</p>
                        )}
                      </div>
                    ) : (
                      <div className="answer-body"><AnswerText text={res.answer} onCite={cite} evidenceCount={res.evidence.length} /></div>
                    )}
                    <dl className="answer-stats mono">
                      <div><dt>Coverage</dt><dd>{gate ? Math.round(gate.coverage * 100) : '–'}%</dd></div>
                      <div><dt>LSA match</dt><dd>{gate?.lsa_top?.toFixed(2) ?? '–'}</dd></div>
                      <div><dt>Retrieval</dt><dd>{res.trace.retrieval_ms} ms</dd></div>
                      <div><dt>Total</dt><dd>{res.total_ms >= 1000 ? `${(res.total_ms / 1000).toFixed(1)} s` : `${res.total_ms} ms`}</dd></div>
                    </dl>
                    {res.llm_error && <p className="mono muted small">LLM unavailable, fell back to extractive.</p>}
                  </motion.div>

                  <Trace trace={res.trace} mode={res.mode} />
                </div>

                <div className={`ev-list ${refused ? 'is-unused' : ''}`}>
                  <div className="ev-list-head mono"><span>{refused ? `Closest ${res.evidence.length} passages: not used` : `${res.evidence.length} passages · ${MODE_LABELS[res.mode]}`}</span><span>query terms: {res.trace.query_terms.join(' · ')}</span></div>
                  {res.evidence.map((e, i) => (
                    <Evidence key={`${e.paper.id}-${e.page_start}-${i}`} e={e} i={i} terms={res.trace.query_terms}
                      focused={focus === e.rank} cited={cited.has(e.rank)} />
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </section>
  )
}

function Trace({ trace, mode }) {
  const [open, setOpen] = useState(false)
  const stages = Object.entries(trace.stages)
  if (!stages.length) return null
  return (
    <div className="trace">
      <button className="trace-toggle mono" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        <span>{open ? '−' : '+'}</span> Retrieval trace: what each retriever saw before fusion ({MODE_LABELS[mode]})
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div className="trace-body" initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.5, ease: EASE }}>
            <div className="trace-grid">
              {stages.map(([name, rows]) => (
                <div key={name}>
                  <b className="mono">{name}</b>
                  <ol>{rows.map((r, i) => <Fragment key={i}><li><span>{r.title}</span> <em>p.{r.page}</em> <small className="mono">{r.score.toFixed(3)}</small></li></Fragment>)}</ol>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
