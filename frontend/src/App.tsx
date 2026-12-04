import { Suspense, lazy, useEffect, useState } from 'react'
import {
  DEMO_CALCULATION_RESULT,
  DEMO_DISCOM_FALLBACK,
  DEMO_RULES_FALLBACK,
  solarApi,
} from './api/solarApi'
import { DemoBanner } from './components/DemoBanner'
import { Navbar } from './components/Navbar'
import { LandingPage } from './pages/LandingPage'
import type {
  DiscomOverviewResponse,
  PageId,
  RulesResponse,
  ScenarioKey,
  SolarCalculateRequest,
  SolarCalculateResponse,
} from './types/solar'

const UserDashboardPage = lazy(() =>
  import('./pages/UserDashboardPage').then((m) => ({ default: m.UserDashboardPage })),
)
const CalculatorPage = lazy(() =>
  import('./pages/CalculatorPage').then((m) => ({ default: m.CalculatorPage })),
)
const GenerationPredictionPage = lazy(() =>
  import('./pages/GenerationPredictionPage').then((m) => ({ default: m.GenerationPredictionPage })),
)
const FinancialSavingsPage = lazy(() =>
  import('./pages/FinancialSavingsPage').then((m) => ({ default: m.FinancialSavingsPage })),
)
const SubsidyInfoPage = lazy(() =>
  import('./pages/SubsidyInfoPage').then((m) => ({ default: m.SubsidyInfoPage })),
)
const LocationsPotentialPage = lazy(() =>
  import('./pages/LocationsPotentialPage').then((m) => ({ default: m.LocationsPotentialPage })),
)
const ConsumerReportsPage = lazy(() =>
  import('./pages/ConsumerReportsPage').then((m) => ({ default: m.ConsumerReportsPage })),
)
const DiscomAnalyticsPage = lazy(() =>
  import('./pages/DiscomAnalyticsPage').then((m) => ({ default: m.DiscomAnalyticsPage })),
)
const MethodologyPage = lazy(() =>
  import('./pages/MethodologyPage').then((m) => ({ default: m.MethodologyPage })),
)

export default function App() {
  const [activePage, setActivePage] = useState<PageId>('landing')
  const [scenarioKey, setScenarioKey] = useState<ScenarioKey>('expected')
  const [backendConnected, setBackendConnected] = useState<boolean>(false)
  const [isDemoMode, setIsDemoMode] = useState<boolean>(true)
  const [rules, setRules] = useState<RulesResponse>(DEMO_RULES_FALLBACK)
  const [discom, setDiscom] = useState<DiscomOverviewResponse>(DEMO_DISCOM_FALLBACK)
  const [calcResult, setCalcResult] = useState<SolarCalculateResponse>(DEMO_CALCULATION_RESULT)
  const [selectedCity, setSelectedCity] = useState<string>('bhubaneswar')
  const [isCalculating, setIsCalculating] = useState<boolean>(false)
  const [apiError, setApiError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function bootstrap() {
      try {
        await solarApi.getHealth()
        const [rulesData, discomData] = await Promise.all([
          solarApi.getRules(),
          solarApi.getDiscomOverview(),
        ])
        if (!cancelled) {
          setBackendConnected(true)
          setRules(rulesData)
          setDiscom(discomData)
        }
      } catch {
        if (!cancelled) {
          setBackendConnected(false)
          setIsDemoMode(true)
        }
      }
    }
    bootstrap()
    return () => {
      cancelled = true
    }
  }, [])

  const handleSubmitCalculation = async (payload: SolarCalculateRequest) => {
    setIsCalculating(true)
    setApiError(null)
    try {
      const liveResult = await solarApi.calculateSolar(payload)
      setCalcResult(liveResult)
      setBackendConnected(true)
      setIsDemoMode(false)
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Unable to reach FastAPI calculator'
      setApiError(`${msg} — displaying clearly labeled Demo Mode sample instead.`)
      setIsDemoMode(true)
    } finally {
      setIsCalculating(false)
    }
  }

  const handleEnableDemo = () => {
    setCalcResult(DEMO_CALCULATION_RESULT)
    setIsDemoMode(true)
    setActivePage('dashboard')
  }

  const handleSelectLocationForCalc = (citySlug: string) => {
    setSelectedCity(citySlug)
    setActivePage('calculator')
  }

  return (
    <div className="min-h-screen bg-white text-[#141E1A]">
      <Navbar
        activePage={activePage}
        onNavigate={setActivePage}
        backendConnected={backendConnected}
        isDemoMode={isDemoMode}
        onEnableDemo={handleEnableDemo}
      />

      <DemoBanner
        isDemoMode={isDemoMode}
        backendConnected={backendConnected}
        onRunLive={() => setActivePage('calculator')}
      />

      <main>
        <Suspense
          fallback={
            <div className="mx-auto max-w-7xl px-4 py-12 font-mono text-xs text-[#4B5563]">
              Loading module…
            </div>
          }
        >
          {activePage === 'landing' && (
            <LandingPage
              rules={rules}
              onNavigate={setActivePage}
              onStartDemo={handleEnableDemo}
            />
          )}
          {activePage === 'dashboard' && (
            <UserDashboardPage
              result={calcResult}
              scenarioKey={scenarioKey}
              onScenarioChange={setScenarioKey}
              onNavigate={setActivePage}
            />
          )}
          {activePage === 'calculator' && (
            <CalculatorPage
              rules={rules}
              result={calcResult}
              scenarioKey={scenarioKey}
              onScenarioChange={setScenarioKey}
              onSubmitCalculation={handleSubmitCalculation}
              onNavigate={setActivePage}
              initialLocation={selectedCity}
              isCalculating={isCalculating}
              apiError={apiError}
            />
          )}
          {activePage === 'generation' && (
            <GenerationPredictionPage
              result={calcResult}
              scenarioKey={scenarioKey}
              onScenarioChange={setScenarioKey}
            />
          )}
          {activePage === 'financials' && (
            <FinancialSavingsPage
              result={calcResult}
              scenarioKey={scenarioKey}
              onScenarioChange={setScenarioKey}
            />
          )}
          {activePage === 'subsidy' && (
            <SubsidyInfoPage rules={rules} onNavigate={setActivePage} />
          )}
          {activePage === 'locations' && (
            <LocationsPotentialPage
              rules={rules}
              onSelectLocationForCalculator={handleSelectLocationForCalc}
            />
          )}
          {activePage === 'reports' && (
            <ConsumerReportsPage
              result={calcResult}
              scenarioKey={scenarioKey}
              isDemoMode={isDemoMode}
            />
          )}
          {activePage === 'discom' && <DiscomAnalyticsPage discom={discom} />}
          {activePage === 'methodology' && <MethodologyPage rules={rules} />}
        </Suspense>
      </main>

      <footer className="no-print mt-12 border-t border-[#DCDAD2] bg-[#F7F6F2] px-4 py-6 text-xs text-[#4B5563] sm:px-6">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <p className="font-medium text-[#141E1A]">
            SuryaSetu · Odisha Rooftop Solar Intelligence Platform
          </p>
          <p className="font-mono">
            OERC Tariff v{rules.verified_rules.tariffs.version} · PM Surya Ghar v
            {rules.verified_rules.subsidy.version}
          </p>
        </div>
      </footer>
    </div>
  )
}
