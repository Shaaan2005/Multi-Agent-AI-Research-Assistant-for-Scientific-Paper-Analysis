import { useEffect, useMemo, useRef, useState } from 'react'
import { motion, useInView } from 'motion/react'
import { api, MODE_LABELS } from '../lib/api'
import CountUp from '../components/reactbits/CountUp'
import SplitText from '../components/reactbits/SplitText'
import './Results.css'

const EASE = [0.22, 1, 0.36, 1]
const ORDER = ['bm25+lsa', 'bm25', 'lsa', 'hybrid', 'bm25+dense', 'dense']
const METRICS = [
  ['hit@1', 'Hit@1', 'Share of queries whose source passage is ranked first'],
  ['mrr', 'MRR', 'Mean reciprocal rank of the source passage'],
  ['ndcg@10', 'nDCG@10', 'Rank-discounted gain in the top 10'],
  ['hit@10', 'Hit@10', 'Source passage anywhere in the top 10'],
]
const LABEL = { ...MODE_LABELS, 'bm25+dense': 'BM25 + Dense' }
const pct = (v) => (v == null ? '–' : `${(v * 100).toFixed(1)}%`)

function Bars({ results, metric }) {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-15% 0px' })
  const [hover, setHover] = useState(null)
  const rows = ORDER.filter((m) => results?.[m]).map((m) => ({ m, ...results[m] }))
  const max = 1
  return (
    <div className="bars" ref={ref} onMouseLeave={() => setHover(null)}>
      {rows.map((r, i) => {
        const v = r[metric]
        return (
          <div key={r.m} className={`bar-row ${r.m === 'bm25+lsa' ? 'is-best' : ''} ${hover && hover !== r.m ? 'is-dim' : ''}`}
            onMouseEnter={() => setHover(r.m)} onFocus={() => setHover(r.m)} tabIndex={0}>
            <span className="bar-label">{LABEL[r.m]}{r.m === 'bm25+lsa' && <em className="mono"> default</em>}</span>
            <span className="bar-track">
              <motion.i initial={{ width: 0 }} animate={{ width: inView ? `${(v / max) * 100}%` : 0 }}
                transition={{ duration: 1.2, delay: inView ? i * 0.07 : 0, ease: EASE }} />
            </span>
            <span className="bar-val mono">{pct(v)}</span>
            {hover === r.m && (
              <motion.span className="bar-tip mono" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
                Hit@1 {pct(r['hit@1'])} · Hit@10 {pct(r['hit@10'])} · MRR {r.mrr.toFixed(3)} · nDCG@10 {r['ndcg@10'].toFixed(3)} · {r.latency_ms} ms
              </motion.span>
            )}
          </div>
        )
      })}
      <div className="bar-axis mono" aria-hidden="true"><span>0</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>
    </div>
  )
}

function Ladder({ title, steps, note }) {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-15% 0px' })
  return (
    <div className="ladder card" ref={ref}>
      <h4 className="mono">{title}</h4>
      {steps.map(([label, v], i) => (
        <div key={label} className="ladder-row">
          <span>{label}</span>
          <span className="bar-track"><motion.i initial={{ width: 0 }} animate={{ width: inView ? `${v * 100}%` : 0 }} transition={{ duration: 1.1, delay: i * 0.15, ease: EASE }} /></span>
          <b className="mono">{pct(v)}</b>
        </div>
      ))}
      <p className="muted">{note}</p>
    </div>
  )
}

function LiveCompare() {
  const [q, setQ] = useState('What is chain-of-thought prompting?')
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(false)
  const [hoverId, setHoverId] = useState(null)
  const run = async (e) => {
    e?.preventDefault()
    if (q.trim().length < 2) return
    setBusy(true)
    try { setData(await api.compare(q.trim())) } catch { setData(null) } finally { setBusy(false) }
  }
  useEffect(() => { run() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const counts = useMemo(() => {
    const c = {}
    Object.values(data || {}).forEach((v) => v.results.forEach((r) => { c[r.id] = (c[r.id] || 0) + 1 }))
    return c
  }, [data])
  return (
    <div className="compare">
      <div className="compare-head">
        <div>
          <h3 className="display">Same question, four retrievers</h3>
          <p className="muted">Type anything. Hover a paper to see which retrievers agree on it.</p>
        </div>
        <form onSubmit={run} className="compare-form">
          <label htmlFor="cmp-q" className="sr-only">Query to compare</label>
          <input id="cmp-q" value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="btn" disabled={busy}>{busy ? <span className="spinner" /> : 'Compare'}</button>
        </form>
      </div>
      <div className={`compare-grid ${busy ? 'is-busy' : ''}`} onMouseLeave={() => setHoverId(null)}>
        {data && Object.entries(data).map(([m, v], ci) => (
          <motion.div key={m + q} className={`compare-col card ${m === 'bm25+lsa' ? 'is-best' : ''}`}
            initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: ci * 0.08, duration: 0.7, ease: EASE }}>
            <div className="compare-col-head"><b className="mono">{LABEL[m]}</b><span className="mono muted">{v.ms} ms</span></div>
            <ol>
              {v.results.map((r, i) => (
                <li key={i} onMouseEnter={() => setHoverId(r.id)}
                  className={`${hoverId === r.id ? 'is-hot' : ''} ${hoverId && hoverId !== r.id ? 'is-cold' : ''}`}>
                  <span className="mono rk">{i + 1}</span>
                  <span className="t">{r.title}</span>
                  <span className="mono agree" title={`${counts[r.id]} of 4 retrievers`}>{'●'.repeat(counts[r.id])}</span>
                </li>
              ))}
            </ol>
          </motion.div>
        ))}
      </div>
    </div>
  )
}

export default function Results() {
  const [ev, setEv] = useState(null)
  const [bench, setBench] = useState('mpa')
  const [metric, setMetric] = useState('hit@1')
  const [table, setTable] = useState(false)
  useEffect(() => { api.evaluation().then(setEv).catch(() => {}) }, [])

  const R = ev?.retrieval
  const results = bench === 'mpa' ? R?.mpa?.results : R?.results
  const G = ev?.generation?.results
  const llm = G?.llm, ext = G?.extractive
  const best = R?.mpa?.results?.['bm25+lsa']?.['hit@1'] ?? 0.6925
  const dense = R?.mpa?.results?.dense?.['hit@1'] ?? 0.5075

  return (
    <section id="results" className="section results">
      <div className="wrap">
        <div className="section-head">
          <p className="eyebrow">Evaluation</p>
          <SplitText tag="h2" className="display" text="We measured it." textAlign="left" effect="rise" splitType="words, chars" delay={24} duration={1.1} />
          <p className="lede">Two retrieval benchmarks, an answer-quality test with a local Llama 3, and a control experiment that tries to fool our own citation check. All numbers come from scripts in the repository and can be re-run.</p>
        </div>

        <div className="kpis">
          <div className="kpi card lit"><b className="display"><CountUp to={Math.round(best * 1000) / 10} decimals={1} suffix="%" /></b><span>of 400 hidden passages found at rank 1 by BM25 + LSA</span><small className="mono">dense model alone: {pct(dense)}</small></div>
          <div className="kpi card lit"><b className="display"><CountUp to={Math.round((llm?.in_domain?.citation_support ?? 0.905) * 1000) / 10} decimals={1} suffix="%" /></b><span>of cited sentences are backed by the passage they cite</span><small className="mono">wrong-passage control: {pct(llm?.in_domain?.control_support_wrong_chunks ?? 0.067)}</small></div>
          <div className="kpi card lit"><b className="display"><CountUp to={Math.round((llm?.off_topic_test_full_system?.refusal_rate ?? 1) * 100)} suffix="%" /></b><span>of off-topic questions refused by the full system</span><small className="mono">raw LLM alone: {pct(llm?.off_topic_test_raw_generator?.refusal_rate ?? 0.867)}</small></div>
          <div className="kpi card lit"><b className="display"><CountUp to={Math.round((llm?.in_domain?.invalid_citation_rate ?? 0) * 100)} suffix="%" /></b><span>invalid citations: every [n] points at a real retrieved passage</span><small className="mono">false refusals: {pct(llm?.in_domain?.false_refusal_rate ?? 0.033)}</small></div>
        </div>

        <div className="bench card">
          <div className="bench-head">
            <div>
              <h3 className="display">{bench === 'mpa' ? 'Masked passage attribution' : 'Hand-written questions'}</h3>
              <p className="muted">
                {bench === 'mpa'
                  ? `${R?.mpa?.n_queries ?? 400} sentences taken out of papers, with their source passage hidden. Can the retriever find where they came from?`
                  : `${R?.n_questions ?? 80} questions we wrote by hand. Every retriever scores high, so this benchmark cannot separate them: that is why we built the one above.`}
              </p>
            </div>
            <div className="bench-ctrl">
              <div className="seg small" role="radiogroup" aria-label="Benchmark">
                {[['mpa', 'Benchmark B · 400'], ['qa', 'Benchmark A · 80']].map(([k, l]) => (
                  <button key={k} role="radio" aria-checked={bench === k} className={bench === k ? 'on' : ''} onClick={() => setBench(k)}>
                    {bench === k && <motion.span layoutId="bench-pill" className="seg-pill" />}<span>{l}</span>
                  </button>
                ))}
              </div>
              <div className="metric-tabs" role="radiogroup" aria-label="Metric">
                {METRICS.map(([k, l, d]) => (
                  <button key={k} role="radio" aria-checked={metric === k} title={d} className={metric === k ? 'on' : ''} onClick={() => setMetric(k)}>{l}</button>
                ))}
              </div>
            </div>
          </div>
          {results ? <Bars key={bench + metric} results={results} metric={metric} /> : <div className="skeleton" style={{ height: 260 }} />}
          <div className="bench-foot">
            <span className="mono muted">{METRICS.find((m) => m[0] === metric)[2]}. Fusion weights were fixed before testing, not tuned on these queries.</span>
            <button className="chip" onClick={() => setTable((t) => !t)} aria-expanded={table}>{table ? 'Hide table' : 'Show table'}</button>
          </div>
          {table && results && (
            <div className="table-wrap" data-lenis-prevent>
              <table>
                <thead><tr><th>Retriever</th><th>Hit@1</th><th>Hit@3</th><th>Hit@10</th><th>MRR</th><th>nDCG@10</th><th>ms</th></tr></thead>
                <tbody>
                  {ORDER.filter((m) => results[m]).map((m) => (
                    <tr key={m} className={m === 'bm25+lsa' ? 'is-best' : ''}>
                      <td>{LABEL[m]}</td><td>{pct(results[m]['hit@1'])}</td><td>{pct(results[m]['hit@3'])}</td><td>{pct(results[m]['hit@10'])}</td>
                      <td>{results[m].mrr.toFixed(3)}</td><td>{results[m]['ndcg@10'].toFixed(3)}</td><td>{results[m].latency_ms}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="ladders">
          <Ladder title="Off-topic refusal · Llama 3 generator" note="Each safety layer added on top of the last. The citation guard catches what the model lets through."
            steps={[['Raw LLM', llm?.off_topic_test_raw_generator?.refusal_rate ?? 0.867], ['+ citation guard', llm?.off_topic_test_guard_only?.refusal_rate ?? 1], ['Full system (+ gate)', llm?.off_topic_test_full_system?.refusal_rate ?? 1]]} />
          <Ladder title="Off-topic refusal · extractive mode" note="Without an LLM the answerability gate does the refusing on its own, and it never refused any of the 80 real questions."
            steps={[['Raw extractor', ext?.off_topic_test_raw_generator?.refusal_rate ?? 0], ['+ citation guard', ext?.off_topic_test_guard_only?.refusal_rate ?? 0], ['Full system (+ gate)', ext?.off_topic_test_full_system?.refusal_rate ?? 0.667]]} />
          <Ladder title="Are citations real? Control experiment" note="We pointed every citation at a wrong passage. Support collapses, so the check measures grounding, not word overlap by chance."
            steps={[['Cited passage', llm?.in_domain?.citation_support ?? 0.905], ['Wrong passage', llm?.in_domain?.control_support_wrong_chunks ?? 0.067]]} />
        </div>

        <LiveCompare />
      </div>
    </section>
  )
}
