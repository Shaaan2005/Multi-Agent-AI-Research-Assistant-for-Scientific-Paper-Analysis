import { useEffect, useState } from 'react'
import { scrollToId } from '../lib/motion'
import './Nav.css'

const LINKS = [
  ['story', 'How it reads'],
  ['ask', 'Ask'],
  ['results', 'Results'],
  ['analyze', 'Your paper'],
  ['library', 'Library'],
]
export const REPO = 'https://github.com/Shaaan2005/Multi-Agent-AI-Research-Assistant-for-Scientific-Paper-Analysis'

export default function Nav({ generator, apiDown }) {
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState('')
  const [dark, setDark] = useState(false)

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 24)
      // switch to the ink theme while a dark section sits under the bar
      const y = 32
      setDark([...document.querySelectorAll('[data-dark]')].some((el) => { const r = el.getBoundingClientRect(); return r.top <= y && r.bottom >= y }))
    }
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  // highlight the section currently in view
  useEffect(() => {
    const io = new IntersectionObserver(
      (entries) => entries.forEach((e) => e.isIntersecting && setActive(e.target.id)),
      { rootMargin: '-45% 0px -50% 0px' },
    )
    const t = setTimeout(() => LINKS.forEach(([id]) => { const el = document.getElementById(id); if (el) io.observe(el) }), 400)
    return () => { clearTimeout(t); io.disconnect() }
  }, [])

  useEffect(() => {
    document.documentElement.style.overflow = open ? 'hidden' : ''
  }, [open])

  const go = (id) => { setOpen(false); scrollToId(id) }

  const status = apiDown
    ? { cls: 'down', label: 'API offline' }
    : generator
      ? { cls: generator.kind === 'llm' ? 'llm' : 'ext', label: generator.kind === 'llm' ? generator.label.split(' · ')[0] : 'Extractive' }
      : { cls: 'wait', label: 'Connecting…' }

  return (
    <header className={`nav ${scrolled ? 'is-scrolled' : ''} ${open ? 'is-open' : ''} ${dark && !open ? 'is-dark' : ''}`}>
      <div className="nav-inner wrap">
        <a href="#top" className="brand" onClick={(e) => { e.preventDefault(); setOpen(false); window.scrollY > 0 && scrollToId('top', 0) }}>
          <span className="brand-mark" aria-hidden="true">R<i /></span>
          <span className="brand-word">Own<em>RAG</em></span>
        </a>

        <nav className="nav-links" aria-label="Sections">
          {LINKS.map(([id, label]) => (
            <a key={id} href={`#${id}`} className={active === id ? 'is-active' : ''}
               onClick={(e) => { e.preventDefault(); go(id) }}>{label}</a>
          ))}
        </nav>

        <div className="nav-right">
          <span className={`status ${status.cls}`} title={generator?.label || ''}>
            <i aria-hidden="true" />{status.label}
          </span>
          <a className="btn ghost nav-gh" href={REPO} target="_blank" rel="noreferrer">
            Source <span className="arrow">↗</span>
          </a>
          <button className="burger" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open}
                  onClick={() => setOpen((o) => !o)}>
            <span /><span />
          </button>
        </div>
      </div>

      <div className="drawer" aria-hidden={!open}>
        {LINKS.map(([id, label], i) => (
          <a key={id} href={`#${id}`} style={{ '--i': i }} tabIndex={open ? 0 : -1}
             onClick={(e) => { e.preventDefault(); go(id) }}>
            <span className="mono">0{i + 1}</span>{label}
          </a>
        ))}
        <a className="drawer-gh" href={REPO} target="_blank" rel="noreferrer" tabIndex={open ? 0 : -1} style={{ '--i': LINKS.length }}>
          <span className="mono">↗</span>Source on GitHub
        </a>
      </div>
    </header>
  )
}
