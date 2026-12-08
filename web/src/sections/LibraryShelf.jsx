import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, LayoutGroup, motion } from 'motion/react'
import { api } from '../lib/api'
import SplitText from '../components/reactbits/SplitText'
import './LibraryShelf.css'

const EASE = [0.22, 1, 0.36, 1]
// one cloth colour per topic, in a fixed order (identity, not rank)
const CLOTH = ['#8c3b2a', '#2f4a63', '#5c6b3a', '#7a5a2e', '#4b3b5c', '#2f6b5f', '#6b4a3a', '#3d3f45']

export default function LibraryShelf() {
  const [papers, setPapers] = useState([])
  const [topic, setTopic] = useState('All')
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(null)
  useEffect(() => { api.papers().then(setPapers).catch(() => {}) }, [])
  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && setOpen(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  const topics = useMemo(() => [...new Set(papers.map((p) => p.topic))], [papers])
  const color = (t) => CLOTH[Math.max(0, topics.indexOf(t)) % CLOTH.length]
  const shown = papers.filter((p) => (topic === 'All' || p.topic === topic) &&
    (!query || `${p.title} ${p.authors.join(' ')} ${p.year}`.toLowerCase().includes(query.toLowerCase())))
  const sel = papers.find((p) => p.id === open)

  return (
    <section id="library" className="section library">
      <div className="wrap">
        <div className="section-head">
          <p className="eyebrow">Our dataset</p>
          <SplitText tag="h2" className="display" text="The shelf we built." textAlign="left" effect="rise" splitType="words, chars" delay={22} duration={1.1} />
          <p className="lede">{papers.length || 117} landmark papers from 2015 to 2024, chosen by hand across eight topics and read in full. Pull a book off the shelf.</p>
        </div>

        <div className="shelf-ctrl">
          <div className="shelf-topics">
            {['All', ...topics].map((t) => (
              <button key={t} className="chip" aria-pressed={topic === t} onClick={() => { setTopic(t); setOpen(null) }}>
                {t !== 'All' && <i className="dot" style={{ background: color(t) }} />}{t}
                <small className="mono">{t === 'All' ? papers.length : papers.filter((p) => p.topic === t).length}</small>
              </button>
            ))}
          </div>
          <label className="shelf-search">
            <span className="sr-only">Search titles</span>
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search title, author, year" />
          </label>
        </div>

        <LayoutGroup>
          <motion.div className="shelf" layout data-lenis-prevent-touch>
            <AnimatePresence initial={false}>
              {shown.map((p) => {
                const h = 210 + Math.min(70, p.n_pages * 1.4)
                const w = 34 + Math.min(26, p.n_chunks / 6)
                return (
                  <motion.button key={p.id} layout className={`spine ${open === p.id ? 'is-open' : ''}`}
                    style={{ '--cloth': color(p.topic), height: h, width: w }}
                    initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, scale: 0.8 }}
                    transition={{ duration: 0.6, ease: EASE }} onClick={() => setOpen(open === p.id ? null : p.id)}
                    aria-expanded={open === p.id} title={p.title}>
                    <span className="spine-title">{p.title.split(':')[0]}</span>
                    <span className="spine-year mono">{String(p.year).slice(2)}</span>
                  </motion.button>
                )
              })}
            </AnimatePresence>
          </motion.div>
        </LayoutGroup>
        <div className="shelf-board" aria-hidden="true" />
        <p className="shelf-hint mono muted">Swipe the shelf · tap a book to open it</p>
        {shown.length === 0 && <p className="muted">No paper matches “{query}”.</p>}

        <AnimatePresence mode="wait">
          {sel && (
            <motion.div key="veil" className="book-veil" onClick={() => setOpen(null)} data-lenis-prevent
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.35 }}>
            <motion.article key={sel.id} className="book card" style={{ '--cloth': color(sel.topic) }} role="dialog" aria-modal="true" aria-label={sel.title}
              onClick={(e) => e.stopPropagation()}
              initial={{ opacity: 0, y: 60, rotateX: -18, scale: 0.94 }} animate={{ opacity: 1, y: 0, rotateX: 0, scale: 1 }} exit={{ opacity: 0, y: 30, scale: 0.97 }}
              transition={{ duration: 0.7, ease: EASE }}>
              <div className="book-cover"><span className="mono">{sel.topic}</span><b className="display">{sel.title}</b><span className="mono">{sel.year}</span></div>
              <div className="book-body">
                <p className="mono muted">{sel.authors.join(', ')}</p>
                <p>{sel.abstract}{sel.abstract.length >= 420 ? '…' : ''}</p>
                <div className="book-meta mono"><span>{sel.n_pages} pages</span><span>{sel.n_chunks} passages</span><span>arXiv:{sel.id}</span></div>
                <div className="book-actions">
                  <a className="btn" href={sel.url} target="_blank" rel="noreferrer">Read on arXiv <span className="arrow">↗</span></a>
                  <button className="btn ghost" autoFocus onClick={() => setOpen(null)}>Put it back</button>
                </div>
              </div>
            </motion.article>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </section>
  )
}
