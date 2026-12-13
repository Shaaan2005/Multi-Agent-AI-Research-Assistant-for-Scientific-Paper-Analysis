import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { gsap, ScrollTrigger } from '../lib/motion'
import './PipelineStory.css'

/* Everything shown here is real output of our system for this question (captured from /api/ask and /api/compare). */
const QUESTION = 'How does LoRA compare with adapters and prefix tuning?'
const TERMS = ['lora', 'compar', 'adapt', 'prefix', 'tun']
const DRAWERS = [
  { key: 'bm25', name: 'BM25', spec: '28,944 terms · k1 1.5 · b 0.75', kind: 'exact words',
    rows: [['Prefix-Tuning', 6, '18.36'], ['LoRA', 2, '18.35'], ['LoRA', 4, '18.28']] },
  { key: 'lsa', name: 'LSA', spec: '15,378 × 192 · our own SVD', kind: 'latent topics',
    rows: [['Prefix-Tuning', 9, '0.697'], ['LoRA', 2, '0.676'], ['Prefix-Tuning', 6, '0.671']] },
  { key: 'dense', name: 'Dense', spec: 'bge-small · 384-d vectors', kind: 'neural meaning',
    rows: [['LoRA', 8, '0.813'], ['AdaLoRA', 7, '0.793'], ['DoRA', 8, '0.791']] },
]
const FUSED = [
  ['Prefix-Tuning', 9, 'Inductive bias of prefix-tuning', 'bm25 #4 · lsa #1'],
  ['LoRA', 2, 'Introduction', 'bm25 #2 · lsa #2'],
  ['Prefix-Tuning', 6, 'Table-to-text generation', 'bm25 #1 · lsa #3'],
  ['LoRA', 4, 'Low-rank parametrized update matrices', 'bm25 #3 · lsa #4'],
]
const ANSWER = [
  'While prefix-tuning and adapter-tuning both freeze the pretrained parameters, they tune different sets of parameters to affect the activation layers of the Transformer.',
  'Adapter-tuning inserts trainable modules between LM layers, which directly add residual vectors to the activations.',
]
const STEPS = [
  ['Read', 'Every page of 117 papers is parsed, section headings repaired, reference lists thrown away.'],
  ['Chunk', 'Pages are cut on sentence boundaries into passages of about 170 words that overlap by 35, so no idea is cut in half.'],
  ['Index', 'Each passage is filed three ways: exact words (BM25), latent topics (LSA with our own SVD) and neural meaning (dense vectors).'],
  ['Fuse', 'A question pulls ranked lists from the drawers. Reciprocal Rank Fusion merges them: score = Σ w / (60 + rank). BM25 + LSA won our benchmark, so they lead.'],
  ['Answer', 'A gate checks the library covers the question. The answer may only quote retrieved passages, and every sentence carries its citation.'],
]

// ------------------------------------------------------------------ stage geometry (design px)
const W = 1160, H = 660
const N = 10
const strip = (i) => ({ x: 64, y: 172 + i * 36 })
const TEAR = Array.from({ length: N }, (_, i) => ({
  dx: [-16, 14, -8, 20, -20, 10, -12, 18, -6, 12][i],
  dy: i * 11 - 44,
  r: [-3, 2, -1.5, 3, -2, 1, -3.5, 2.5, -1, 2][i],
}))
const DRAWER_Y = [36, 250, 464]
const slot = (k, i) => ({ x: 820 + 24 + (i % 5) * 52, y: DRAWER_Y[k] + 96 + Math.floor(i / 5) * 24 })

function useStageScale(ref) {
  const [s, setS] = useState(1)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => {
      const { width, height } = e.contentRect
      setS(Math.min(width / W, height / H))
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [ref])
  return s
}

const Lines = ({ n = 2, w = [100, 72] }) => (
  <span className="lines">{Array.from({ length: n }, (_, j) => <i key={j} style={{ width: `${w[j % w.length]}%` }} />)}</span>
)

function Stage() {
  return (
    <div className="stage-canvas" style={{ width: W, height: H }}>
      {/* the paper */}
      <div className="pg" data-pg>
        <div className="pg-head">
          <span className="mono">arXiv:2106.09685 · p.1</span>
          <b>LoRA: Low-Rank Adaptation of Large Language Models</b>
          <Lines n={1} w={[54]} />
        </div>
        <div className="pg-scan" data-scan />
      </div>
      {Array.from({ length: N }, (_, i) => (
        <div key={i} className="strip" data-strip style={{ left: strip(i).x, top: strip(i).y }}>
          {[0, 1, 2].map((k) => (
            <div key={k} className={`copy c${k}`} data-copy={k} data-i={i}>
              <span className="frame" data-frame />
              <Lines n={2} w={i % 3 ? [100, 64] : [96, 88]} />
              <span className="tag mono" data-tag>c.{String(412 + i).padStart(4, '0')}</span>
            </div>
          ))}
        </div>
      ))}

      {/* three drawers */}
      {DRAWERS.map((d, k) => (
        <div key={d.key} className={`bin b-${d.key}`} data-drawer={k} style={{ top: DRAWER_Y[k] }}>
          <div className="bin-head">
            <span className="bin-name display">{d.name}</span>
            <span className="mono">{d.kind}</span>
          </div>
          <span className="bin-spec mono">{d.spec}</span>
          <span className="bin-meter"><i data-meter={k} /></span>
          <ol className="bin-rows">
            {d.rows.map(([t, p, s], j) => (
              <li key={j} data-row={k}><span className="mono">#{j + 1}</span>{t} <em>p.{p}</em><span className="mono sc">{s}</span></li>
            ))}
          </ol>
          {d.key === 'dense' && <span className="bin-note mono" data-densenote>hybrid mode only</span>}
          <span className="bin-handle" />
        </div>
      ))}

      {/* query + fusion */}
      <div className="query" data-query>
        <span className="mono">Question</span>
        <p>{QUESTION}</p>
        <div className="terms">{TERMS.map((t) => <span key={t} className="term mono" data-term>{t}</span>)}</div>
      </div>
      <div className="fused" data-fused>
        <div className="fused-head"><span className="mono">Reciprocal rank fusion</span><span className="formula">Σ w / (60 + rank)</span></div>
        {FUSED.map(([t, p, h, src], i) => (
          <div key={i} className="frow" data-frow>
            <span className="frank display">{i + 1}</span>
            <span className="ftext"><b>{t} <em>p.{p}</em></b><small>{h}</small></span>
            <span className="fsrc mono">{src}</span>
          </div>
        ))}
      </div>

      {/* answer */}
      <div className="answer" data-answer>
        <div className="answer-top">
          <span className="mono">Answer · extractive, from 2 passages</span>
          <span className="stamp mono" data-stamp>Answerable · coverage 1.0</span>
        </div>
        {ANSWER.map((s, i) => (
          <p key={i}>
            {s.split(' ').map((w, j) => <span key={j} className="w" data-word>{w} </span>)}
            <span className="cite mono" data-cite>[1]</span>
          </p>
        ))}
        <span className="answer-foot mono">Prefix-Tuning · p.9 · “Inductive bias of prefix-tuning”</span>
      </div>
      <svg className="wire" width={W} height={H} aria-hidden="true">
        <path data-wire d="M 411 314 C 428 314, 424 286, 442 286" />
      </svg>
    </div>
  )
}

function StaticSteps() {
  return (
    <ol className="static-steps">
      {STEPS.map(([t, d], i) => (
        <li key={t} className="card">
          <span className="mono accent-text">0{i + 1}</span>
          <h3 className="display">{t}</h3>
          <p>{d}</p>
          {i === 2 && (
            <div className="mini-drawers">{DRAWERS.map((x) => <span key={x.key}><b>{x.name}</b><small className="mono">{x.spec}</small></span>)}</div>
          )}
          {i === 3 && (
            <ol className="mini-fused">{FUSED.map(([tt, p, , src], j) => <li key={j}><b>{tt} p.{p}</b><small className="mono">{src}</small></li>)}</ol>
          )}
          {i === 4 && <blockquote>“{ANSWER[0]}” <span className="cite mono">[1]</span></blockquote>}
        </li>
      ))}
    </ol>
  )
}

export default function PipelineStory({ reduced }) {
  const wrap = useRef(null)
  const stageBox = useRef(null)
  const scale = useStageScale(stageBox)
  const [step, setStep] = useState(0)
  const [wide, setWide] = useState(() => window.matchMedia('(min-width: 900px)').matches)
  const animated = wide && !reduced

  useEffect(() => {
    const mq = window.matchMedia('(min-width: 900px)')
    const on = () => setWide(mq.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])

  useLayoutEffect(() => {
    if (!animated) return
    const ctx = gsap.context(() => {
      const $ = gsap.utils.selector(wrap)
      gsap.set($('[data-copy="1"], [data-copy="2"]'), { opacity: 0 })
      gsap.set($('[data-frame], [data-tag]'), { opacity: 0 })
      gsap.set($('[data-meter]'), { scaleX: 0 })
      gsap.set($('[data-row], [data-frow], [data-term]'), { opacity: 0 })
      gsap.set($('[data-query]'), { opacity: 0, y: -40 })
      gsap.set($('[data-fused]'), { opacity: 0 })
      gsap.set($('[data-answer]'), { opacity: 0, y: 60 })
      gsap.set($('[data-word]'), { opacity: 0.08 })
      gsap.set($('[data-cite]'), { opacity: 0, scale: 0.4 })
      gsap.set($('[data-stamp]'), { opacity: 0, scale: 2.2, rotate: -14 })
      gsap.set($('[data-densenote]'), { opacity: 0 })
      gsap.set($('[data-drawer]'), { x: 60, opacity: 0 })
      const wire = wrap.current.querySelector('[data-wire]')
      const len = wire.getTotalLength()
      gsap.set(wire, { strokeDasharray: len, strokeDashoffset: len })

      const tl = gsap.timeline({
        defaults: { ease: 'none' },
        scrollTrigger: {
          trigger: wrap.current, start: 'top top', end: 'bottom bottom', scrub: 0.8,
          onUpdate: (self) => setStep(Math.min(4, Math.floor(self.progress * 5.0001))),
        },
      })
      // 1 · READ — a scan line sweeps the page, drawers slide in
      tl.fromTo($('[data-scan]'), { yPercent: 0, opacity: 0 }, { yPercent: 1250, opacity: 1, duration: 1.6, ease: 'power1.inOut' }, 0.1)
        .to($('[data-scan]'), { opacity: 0, duration: 0.2 }, 1.6)
        .to($('[data-drawer]'), { x: 0, opacity: 1, stagger: 0.15, duration: 0.8, ease: 'power3.out' }, 0.6)

      // 2 · CHUNK — the page tears into passages
        .to($('[data-pg]'), { opacity: 0.12, scale: 0.97, duration: 0.8 }, 2.0)
        .to($('[data-strip]'), {
          x: (i) => TEAR[i].dx, y: (i) => TEAR[i].dy, rotate: (i) => TEAR[i].r,
          duration: 1.2, stagger: 0.04, ease: 'back.out(1.4)',
        }, 2.1)
        .to($('[data-frame], [data-tag]'), { opacity: 1, duration: 0.5, stagger: 0.01 }, 2.4)

      // 3 · INDEX — every passage is filed in all three drawers
        .set($('[data-copy="1"], [data-copy="2"]'), { opacity: 1 }, 4.0)
        .to($('[data-tag]'), { opacity: 0, duration: 0.2 }, 4.0)
        .to($('[data-strip]'), { rotate: 0, duration: 0.6 }, 4.0)
      $('[data-copy]').forEach((el) => {
        const k = Number(el.dataset.copy), i = Number(el.dataset.i)
        const s = slot(k, i), o = strip(i)
        tl.to(el, {
          x: s.x - (o.x + TEAR[i].dx), y: s.y - (o.y + TEAR[i].dy), scaleX: 0.14, scaleY: 0.55,
          transformOrigin: '0 0', duration: 1.1, ease: 'power2.inOut',
        }, 4.05 + i * 0.07 + k * 0.05)
      })
      tl.to($('[data-meter]'), { scaleX: 1, duration: 1.4, stagger: 0.1 }, 4.4)
        .to($('[data-pg]'), { opacity: 0, duration: 0.5 }, 4.6)

      // 4 · FUSE — question arrives, drawers answer, RRF merges
        .to($('[data-query]'), { opacity: 1, y: 0, duration: 0.6, ease: 'power3.out' }, 6.0)
        .to($('[data-term]'), { opacity: 1, stagger: 0.08, duration: 0.3 }, 6.3)
        .to($('[data-copy]'), { opacity: 0, duration: 0.4 }, 6.4)
        .to($('[data-row]'), { opacity: 1, stagger: 0.05, duration: 0.3 }, 6.5)
        .to($(".b-dense"), { opacity: 0.5, duration: 0.4 }, 7.0)
        .to($('[data-densenote]'), { opacity: 1, duration: 0.3 }, 7.1)
        .to($('[data-fused]'), { opacity: 1, duration: 0.4 }, 6.9)
        .fromTo($('[data-frow]'), { opacity: 0, x: 120 }, { opacity: 1, x: 0, stagger: 0.14, duration: 0.7, ease: 'power3.out' }, 7.0)

      // 5 · ANSWER — gate stamps, words land, citation wires to its source
        .to($('[data-answer]'), { opacity: 1, y: 0, duration: 0.6, ease: 'power3.out' }, 8.0)
        .to($('[data-stamp]'), { opacity: 1, scale: 1, rotate: -6, duration: 0.4, ease: 'back.out(2)' }, 8.3)
        .to($('[data-word]'), { opacity: 1, stagger: 0.012, duration: 0.2 }, 8.4)
        .to($('[data-cite]'), { opacity: 1, scale: 1, duration: 0.3, stagger: 0.3, ease: 'back.out(2)' }, 9.0)
        .to(wire, { strokeDashoffset: 0, duration: 0.6 }, 9.3)
        .to($('[data-frow]').slice(1), { opacity: 0.62, duration: 0.3 }, 9.3)
        .to($('[data-frow]')[0], { boxShadow: '0 0 0 2px #e0482b, 0 20px 40px -20px rgba(224,72,43,.6)', duration: 0.3 }, 9.3)
        .to({}, { duration: 0.5 }, 9.9) // hold the final frame
    }, wrap)
    const id = setTimeout(() => ScrollTrigger.refresh(), 300)
    return () => { clearTimeout(id); ctx.revert() }
  }, [animated])

  return (
    <section id="story" data-dark className={`story ${animated ? 'is-animated' : 'is-static'}`} ref={wrap}>
      <div className="story-sticky">
        <div className="story-top wrap">
          <div className="story-title">
            <p className="eyebrow">How it reads · scroll</p>
            <h2 className="display">From a page to a <em className="accent-text">cited</em> answer</h2>
          </div>
          {animated && (
            <div className="story-step" aria-live="polite">
              <span className="mono accent-text">0{step + 1} / 05</span>
              <div className="step-text" key={step}>
                <b className="display">{STEPS[step][0]}</b>
                <p>{STEPS[step][1]}</p>
              </div>
            </div>
          )}
        </div>
        {animated ? (
          <>
            <div className="stage-box" ref={stageBox}>
              <div className="stage-scale" style={{ transform: `translate(-50%, -50%) scale(${scale})` }}><Stage /></div>
            </div>
            <div className="story-progress wrap" aria-hidden="true">
              {STEPS.map(([t], i) => (
                <span key={t} className={i <= step ? 'on' : ''}><i />{t}</span>
              ))}
            </div>
          </>
        ) : (
          <div className="wrap"><StaticSteps /></div>
        )}
      </div>
    </section>
  )
}
