import { scrollToId } from '../lib/motion'
import { REPO } from './Nav'
import './Footer.css'

export default function Footer() {
  return (
    <footer className="footer" data-dark>
      <div className="wrap">
        <div className="foot-cta">
          <p className="eyebrow">End-semester minor project · 2026</p>
          <h2 className="display">Every answer, <em className="accent-text">on the record.</em></h2>
          <div className="foot-actions">
            <button className="btn accent" onClick={() => scrollToId('ask-form', -110)}>Ask the library <span className="arrow">→</span></button>
            <a className="btn ghost" href={REPO} target="_blank" rel="noreferrer">Source code <span className="arrow">↗</span></a>
            <a className="btn ghost" href={`${REPO}/blob/main/DATASET.md`} target="_blank" rel="noreferrer">Dataset card <span className="arrow">↗</span></a>
          </div>
        </div>
        <div className="foot-grid">
          <div>
            <span className="mono">Built by</span>
            <p>Soham Kamble<br />Utkarsh Rai</p>
          </div>
          <div>
            <span className="mono">Supervisor</span>
            <p>Dr. O.P. Vyas</p>
          </div>
          <div>
            <span className="mono">Institute</span>
            <p>IIIT Naya Raipur</p>
          </div>
          <div>
            <span className="mono">Under the hood</span>
            <p>BM25 · LSA with our own randomized SVD · bge-small · reciprocal rank fusion · MMR · answerability gate · citation guard</p>
          </div>
        </div>
        <div className="foot-word display" aria-hidden="true">Own<em>RAG</em></div>
      </div>
    </footer>
  )
}
