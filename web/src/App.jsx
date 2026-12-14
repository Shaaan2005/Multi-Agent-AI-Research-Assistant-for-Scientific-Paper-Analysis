import { useCallback, useEffect, useState } from 'react'
import { api } from './lib/api'
import { scrollToId, usePointerLight, useReducedMotion, useSmoothScroll, ScrollTrigger } from './lib/motion'
import Nav from './sections/Nav'
import Hero from './sections/Hero'
import PipelineStory from './sections/PipelineStory'
import AskLibrary from './sections/AskLibrary'
import Results from './sections/Results'
import AnalyzePaper from './sections/AnalyzePaper'
import LibraryShelf from './sections/LibraryShelf'
import Footer from './sections/Footer'

export default function App() {
  const reduced = useReducedMotion()
  useSmoothScroll(!reduced)
  usePointerLight()

  const [overview, setOverview] = useState(null)
  const [apiDown, setApiDown] = useState(false)
  const [pending, setPending] = useState(null) // a question handed from the hero to the Ask section

  useEffect(() => {
    api.overview().then(setOverview).catch(() => setApiDown(true))
  }, [])

  // fonts and late data change section heights: re-measure scroll triggers once things settle
  useEffect(() => {
    const id = setTimeout(() => ScrollTrigger.refresh(), 900)
    return () => clearTimeout(id)
  }, [overview])

  const askFromAnywhere = useCallback((q) => {
    setPending({ q, t: Date.now() })
    scrollToId('ask-form', -110)
  }, [])

  return (
    <>
      <Nav generator={overview?.generator} apiDown={apiDown} />
      <main>
        <Hero overview={overview} onAsk={askFromAnywhere} reduced={reduced} />
        <PipelineStory reduced={reduced} />
        <AskLibrary overview={overview} pending={pending} />
        <Results />
        <AnalyzePaper />
        <LibraryShelf />
      </main>
      <Footer />
    </>
  )
}
