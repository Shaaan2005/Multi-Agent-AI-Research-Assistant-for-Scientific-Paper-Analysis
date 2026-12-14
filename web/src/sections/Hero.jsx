import { useEffect, useRef, useState } from 'react'
import { useGSAP } from '@gsap/react'
import { SplitText as GSAPSplitText } from 'gsap/SplitText'
import { gsap, scrollToId } from '../lib/motion'
import CountUp from '../components/reactbits/CountUp'
import './Hero.css'

gsap.registerPlugin(GSAPSplitText)

// real opening lines of papers that live in our corpus
const SLIPS = [
  { id: '1706.03762', page: 1, text: 'The dominant sequence transduction models are based on complex recurrent or convolutional neural networks…', hl: 'sequence transduction' },
  { id: '2106.09685', page: 1, text: 'We freeze the pre-trained model weights and inject trainable rank decomposition matrices into each layer.', hl: 'rank decomposition' },
  { id: '2005.11401', page: 1, text: 'Large pre-trained language models have been shown to store factual knowledge in their parameters…', hl: 'factual knowledge' },
  { id: '2210.03629', page: 2, text: 'ReAct prompts LLMs to generate both verbal reasoning traces and actions in an interleaved manner.', hl: 'reasoning traces' },
  { id: '2205.14135', page: 1, text: 'We argue that a missing principle is making attention algorithms IO-aware…', hl: 'IO-aware' },
]

const FALLBACK = { n_papers: 117, n_chunks: 6541, n_pages: 3221, n_words: 953798 }
const FALLBACK_SAMPLES = [
  'How does LoRA compare with adapters and prefix tuning?',
  'Why does BM25 remain a strong baseline against dense retrievers?',
  'What makes FlashAttention faster than standard attention?',
]

function useTypedPlaceholder(samples, paused, reduced) {
  const [text, setText] = useState('')
  useEffect(() => {
    if (reduced) { setText(samples[0]); return }
    if (paused) return
    let i = 0, n = 0, dir = 1, hold = 0
    const id = setInterval(() => {
      const s = samples[i % samples.length]
      if (hold > 0) { hold--; return }
      n += dir
      if (n >= s.length) { dir = -1; hold = 38 }
      if (n <= 0) { dir = 1; i++; hold = 6 }
      setText(s.slice(0, n))
    }, 38)
    return () => clearInterval(id)
  }, [samples, paused, reduced])
  return text
}

function Slip({ slip, i }) {
  const parts = slip.text.split(slip.hl)
  return (
    <figure className={`slip slip-${i}`} data-depth={[0.35, 0.8, 0.5, 1.1, 0.65][i]} aria-hidden="true">
      <figcaption className="mono"><span>arXiv:{slip.id}</span><span>p.{slip.page}</span></figcaption>
      <p>{parts[0]}<mark className="hl">{slip.hl}</mark>{parts[1]}</p>
    </figure>
  )
}

export default function Hero({ overview, onAsk, reduced }) {
  const root = useRef(null)
  const [q, setQ] = useState('')
  const [focused, setFocused] = useState(false)
  const samples = overview?.samples?.length ? overview.samples : FALLBACK_SAMPLES
  const placeholder = useTypedPlaceholder(samples, focused || q.length > 0, reduced)
  const s = overview?.stats || FALLBACK
  const best = overview?.headline?.best_hit1 ?? 0.6925

  useGSAP((ctx, contextSafe) => {
    const q = gsap.utils.selector(root)
    let dead = false
    if (reduced) {
      gsap.set(q('.slip'), { opacity: 1 })
      q('.slip mark.hl').forEach((m) => m.classList.add('on'))
      return
    }
    const run = contextSafe(() => {
      if (dead) return
      const split = GSAPSplitText.create(q('.hero-title .line'), { type: 'chars', mask: 'lines', charsClass: 'ch' })
      const tl = gsap.timeline({ defaults: { ease: 'expo.out' } })
      tl.from(split.chars, { yPercent: 110, rotate: 6, duration: 1.3, stagger: 0.022 }, 0.15)
        .from(q('.hero-eyebrow'), { opacity: 0, y: 12, duration: 0.9 }, 0.1)
        .from(q('.hero-lede, .askbar, .hero-chips'), { opacity: 0, y: 26, duration: 1.1, stagger: 0.09 }, 0.7)
        .from(q('.stat'), { opacity: 0, y: 30, duration: 1, stagger: 0.07 }, 0.9)
        .from(q('.slip'), {
          opacity: 0, y: 140, rotate: (i) => [-14, 10, -8, 12, -6][i], scale: 0.85, duration: 1.6, stagger: 0.08, ease: 'power4.out',
        }, 0.35)
        .add(() => q('.slip mark.hl').forEach((m, i) => setTimeout(() => m.classList.add('on'), i * 180)), 1.5)

      // scroll: slips drift up at different depths, the title eases back
      gsap.to(q('.slip'), {
        y: (i, el) => -260 * Number(el.dataset.depth), ease: 'none',
        scrollTrigger: { trigger: root.current, start: 'top top', end: 'bottom top', scrub: 0.6 },
      })
      gsap.to(q('.hero-copy'), {
        yPercent: -8, opacity: 0.25, ease: 'none',
        scrollTrigger: { trigger: root.current, start: 'center center', end: 'bottom top', scrub: 0.6 },
      })
    })
    if (!document.fonts || document.fonts.status === 'loaded') run()
    else document.fonts.ready.then(run)
    return () => { dead = true }
  }, { scope: root, dependencies: [reduced] })

  // pointer parallax on the slips (fine pointers only)
  useEffect(() => {
    if (reduced || !window.matchMedia('(pointer: fine)').matches) return
    const field = root.current.querySelector('.slips')
    const xTo = gsap.quickTo(field, 'x', { duration: 1.2, ease: 'power3' })
    const yTo = gsap.quickTo(field, 'y', { duration: 1.2, ease: 'power3' })
    const move = (e) => { xTo((e.clientX / innerWidth - 0.5) * -26); yTo((e.clientY / innerHeight - 0.5) * -18) }
    window.addEventListener('pointermove', move, { passive: true })
    return () => window.removeEventListener('pointermove', move)
  }, [reduced])

  const submit = (e) => {
    e.preventDefault()
    const text = q.trim() || placeholder.trim() || samples[0]
    if (text.length >= 2) onAsk(text.length > 6 ? text : samples[0])
  }

  return (
    <section id="top" className="hero" ref={root}>
      <div className="slips">{SLIPS.map((slip, i) => <Slip key={slip.id} slip={slip} i={i} />)}</div>

      <div className="hero-copy wrap">
        <p className="eyebrow hero-eyebrow">Minor project · our own RAG on our own dataset</p>
        <h1 className="hero-title display">
          <span className="line">A library that</span>
          <span className="line"><em className="accent-text">reads</em> before</span>
          <span className="line">it answers.</span>
        </h1>
        <p className="lede hero-lede">
          {s.n_papers} landmark AI papers, read page by page into {s.n_chunks.toLocaleString()} passages and
          indexed by retrievers we wrote from scratch. Ask a question: every sentence of the answer points at the page
          it came from, and if the library does not know, it says so.
        </p>

        <form className="askbar lit" onSubmit={submit} role="search">
          <span className="askbar-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.6"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          </span>
          <label htmlFor="hero-q" className="sr-only">Ask the library</label>
          <input id="hero-q" value={q} onChange={(e) => setQ(e.target.value)} autoComplete="off"
                 onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
                 placeholder={focused ? 'Ask anything about LLMs, retrieval, agents…' : `${placeholder}${reduced ? '' : '▏'}`} />
          <button className="btn accent" type="submit">Ask <span className="arrow">→</span></button>
        </form>

        <div className="hero-chips">
          <span className="mono muted">Try</span>
          {samples.slice(0, 3).map((x) => (
            <button key={x} className="chip" onClick={() => onAsk(x)}>{x}</button>
          ))}
        </div>
      </div>

      <div className="hero-stats wrap">
        <div className="stat"><b className="display"><CountUp to={s.n_papers} duration={1.6} /></b><span className="mono">papers, full text</span></div>
        <div className="stat"><b className="display"><CountUp to={s.n_chunks} separator="," duration={1.8} /></b><span className="mono">passages indexed</span></div>
        <div className="stat"><b className="display"><CountUp to={s.n_pages} separator="," duration={1.8} /></b><span className="mono">pages read</span></div>
        <div className="stat"><b className="display"><CountUp to={Math.round(best * 1000) / 10} decimals={1} suffix="%" duration={2} /></b><span className="mono">top-1 hit rate, BM25 + LSA</span></div>
        <button className="scroll-cue" onClick={() => scrollToId('story')}>
          <span className="mono">Watch a paper being read</span>
          <span className="cue-line" aria-hidden="true"><i /></span>
        </button>
      </div>
    </section>
  )
}
