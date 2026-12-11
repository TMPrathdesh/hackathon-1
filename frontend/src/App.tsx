import { Suspense, lazy, useEffect, useState } from 'react'
import { solarApi } from './api/solarApi'
import { Footer, Header } from './components/Brand'
import sampleRules from './data/sampleRules.json'
import { useRoute } from './lib/router'
import { HomePage } from './pages/HomePage'
import type { RulesResponse } from './types/solar'

const PlanPage = lazy(() => import('./pages/PlanPage').then((m) => ({ default: m.PlanPage })))
const ApplyPage = lazy(() => import('./pages/ApplyPage').then((m) => ({ default: m.ApplyPage })))
const DiscomPage = lazy(() => import('./pages/DiscomPage').then((m) => ({ default: m.DiscomPage })))
const MethodPage = lazy(() => import('./pages/MethodPage').then((m) => ({ default: m.MethodPage })))

const TITLES: Record<string, string> = {
  home: 'SuryaSetu: rooftop solar, worked out for Odisha homes',
  plan: 'Your rooftop solar plan | SuryaSetu',
  apply: 'Subsidy and how to apply | SuryaSetu',
  discom: 'Rooftop solar for DISCOMs | SuryaSetu',
  method: 'How we calculate | SuryaSetu',
}

export default function App() {
  const route = useRoute()
  // Rules load instantly from the bundled copy and are refreshed from the API when it is running
  const [rules, setRules] = useState<RulesResponse>(sampleRules as unknown as RulesResponse)

  useEffect(() => {
    solarApi
      .rules()
      .then((r) => r.origin === 'live' && setRules(r.data))
      .catch(() => undefined)
  }, [])

  useEffect(() => {
    document.title = TITLES[route.name]
  }, [route.name])

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        onClick={(e) => {
          e.preventDefault()
          document.getElementById('main')?.focus()
        }}
        className="sr-only z-50 rounded-full bg-ink px-4 py-2 text-white focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <Header current={route.name} />
      <main id="main" tabIndex={-1} className="flex-1 outline-none">
        <Suspense fallback={<p className="mx-auto max-w-6xl px-5 py-16 text-ink-2">Loading…</p>}>
          {route.name === 'home' && <HomePage rules={rules} />}
          {route.name === 'plan' && <PlanPage query={route.query} />}
          {route.name === 'apply' && <ApplyPage rules={rules} />}
          {route.name === 'discom' && <DiscomPage />}
          {route.name === 'method' && <MethodPage rules={rules} />}
        </Suspense>
      </main>
      <Footer />
    </div>
  )
}
