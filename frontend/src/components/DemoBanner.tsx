interface DemoBannerProps {
  isDemoMode: boolean
  backendConnected: boolean
  onRunLive?: () => void
}

export function DemoBanner({ isDemoMode, backendConnected, onRunLive }: DemoBannerProps) {
  if (!isDemoMode) return null

  return (
    <div
      role="status"
      className="no-print border-b border-[#141E1A] bg-[#F5B800] px-4 py-2 text-xs text-[#141E1A] sm:px-6"
    >
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
        <p className="font-medium">
          <span className="mr-2 font-mono font-bold uppercase">[DEMO MODE]</span>
          {backendConnected
            ? 'Displaying realistic sample Odisha household data for exploration. Run the Calculator to compute live FastAPI results.'
            : 'FastAPI backend is offline; displaying clearly labeled illustrative Demo Mode calculations.'}
        </p>
        {backendConnected && onRunLive && (
          <button
            type="button"
            onClick={onRunLive}
            className="border border-[#141E1A] bg-white px-2.5 py-1 text-xs font-semibold text-[#141E1A] hover:bg-[#F7F6F2]"
          >
            Open Live Calculator
          </button>
        )}
      </div>
    </div>
  )
}
