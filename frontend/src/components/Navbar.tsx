import { useState } from 'react'
import type { PageId } from '../types/solar'
import { SuryaSetuMark } from './GeometricArt'

interface NavItem {
  id: PageId
  label: string
}

const NAV_ITEMS: NavItem[] = [
  { id: 'landing', label: 'Overview' },
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'calculator', label: 'Calculator' },
  { id: 'generation', label: 'Generation' },
  { id: 'financials', label: 'Financials' },
  { id: 'subsidy', label: 'Subsidy' },
  { id: 'locations', label: 'Locations' },
  { id: 'reports', label: 'Reports' },
  { id: 'discom', label: 'DISCOM' },
  { id: 'methodology', label: 'Methodology' },
]

interface NavbarProps {
  activePage: PageId
  onNavigate: (page: PageId) => void
  backendConnected: boolean
  isDemoMode: boolean
  onEnableDemo: () => void
}

export function Navbar({
  activePage,
  onNavigate,
  backendConnected,
  isDemoMode,
  onEnableDemo,
}: NavbarProps) {
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <header className="no-print sticky top-0 z-40 border-b border-[#DCDAD2] bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <button
          type="button"
          onClick={() => {
            onNavigate('landing')
            setMobileOpen(false)
          }}
          className="flex items-center gap-2.5 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B4F3A]"
        >
          <SuryaSetuMark className="h-8 w-8 shrink-0" />
          <div>
            <span className="block font-['Space_Grotesk'] text-base font-bold tracking-tight text-[#141E1A]">
              SuryaSetu
            </span>
            <span className="block font-mono text-[10px] uppercase tracking-wider text-[#4B5563]">
              Odisha Solar Intelligence
            </span>
          </div>
        </button>

        {/* Desktop navigation */}
        <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => {
            const active = activePage === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                aria-current={active ? 'page' : undefined}
                className={`px-2.5 py-1.5 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B4F3A] ${
                  active
                    ? 'border-b-2 border-[#0B4F3A] font-semibold text-[#0B4F3A]'
                    : 'text-[#374151] hover:text-[#0B4F3A]'
                }`}
              >
                {item.label}
              </button>
            )
          })}
        </nav>

        <div className="flex items-center gap-2">
          <span
            className={`hidden items-center gap-1.5 border px-2 py-1 font-mono text-[11px] sm:inline-flex ${
              backendConnected
                ? 'border-[#0B4F3A] bg-[#F7F6F2] text-[#0B4F3A]'
                : 'border-[#B45309] bg-[#FEF3C7] text-[#78350F]'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 ${backendConnected ? 'bg-[#0B4F3A]' : 'bg-[#B45309]'}`}
              aria-hidden="true"
            />
            {backendConnected ? 'API LIVE' : 'API OFFLINE'}
          </span>

          {!isDemoMode && (
            <button
              type="button"
              onClick={onEnableDemo}
              className="border border-[#141E1A] bg-[#F5B800] px-2.5 py-1.5 text-xs font-semibold text-[#141E1A] hover:bg-[#eab308] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B4F3A]"
            >
              Demo Data
            </button>
          )}

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            className="border border-[#DCDAD2] px-2.5 py-1.5 text-xs font-semibold text-[#141E1A] lg:hidden"
            aria-expanded={mobileOpen}
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? 'Close' : 'Menu'}
          </button>
        </div>
      </div>

      {/* Mobile menu */}
      {mobileOpen && (
        <nav
          className="grid grid-cols-2 gap-1 border-t border-[#DCDAD2] bg-[#F7F6F2] px-4 py-3 lg:hidden"
          aria-label="Mobile navigation"
        >
          {NAV_ITEMS.map((item) => {
            const active = activePage === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onNavigate(item.id)
                  setMobileOpen(false)
                }}
                className={`px-3 py-2 text-left text-xs font-medium ${
                  active
                    ? 'bg-[#0B4F3A] font-semibold text-white'
                    : 'bg-white text-[#141E1A] hover:bg-[#ECEAE3]'
                }`}
              >
                {item.label}
              </button>
            )
          })}
        </nav>
      )}
    </header>
  )
}
