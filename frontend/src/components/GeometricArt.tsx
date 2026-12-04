export function SuryaSetuMark({ className = 'h-7 w-7' }: { className?: string }) {
  return (
    <svg viewBox="0 0 36 36" fill="none" className={className} aria-hidden="true">
      <rect x="2" y="2" width="32" height="32" rx="4" fill="#0B4F3A" />
      <path d="M8 24H28" stroke="#FFFFFF" strokeWidth="1.75" />
      <path d="M11 24L18 11L25 24" stroke="#F5B800" strokeWidth="2" strokeLinejoin="miter" />
      <circle cx="25.5" cy="10.5" r="3.2" fill="#F5B800" />
      <path d="M14.5 18H21.5" stroke="#FFFFFF" strokeWidth="1.5" />
    </svg>
  )
}

/**
 * Abstract architectural solar-grid schematic:
 * Combines Odisha sun-arc elevation geometry, orthographic PV cell tessellation,
 * and feeder distribution vectors in flat, un-blurred strokes.
 */
export function SolarGridAbstractArt() {
  return (
    <svg
      viewBox="0 0 460 360"
      fill="none"
      className="w-full h-auto border border-[#DCDAD2] bg-[#F7F6F2]"
      role="img"
      aria-label="Abstract architectural schematic of solar incidence arcs and photovoltaic cell grid"
    >
      {/* Orthographic grid lines */}
      <g stroke="#DCDAD2" strokeWidth="1">
        <line x1="0" y1="60" x2="460" y2="60" />
        <line x1="0" y1="120" x2="460" y2="120" />
        <line x1="0" y1="180" x2="460" y2="180" />
        <line x1="0" y1="240" x2="460" y2="240" />
        <line x1="0" y1="300" x2="460" y2="300" />
        <line x1="92" y1="0" x2="92" y2="360" />
        <line x1="184" y1="0" x2="184" y2="360" />
        <line x1="276" y1="0" x2="276" y2="360" />
        <line x1="368" y1="0" x2="368" y2="360" />
      </g>

      {/* Concentric solar elevation arcs */}
      <path d="M60 280 A 180 180 0 0 1 400 280" stroke="#0B4F3A" strokeWidth="1.5" strokeDasharray="4 4" />
      <path d="M105 280 A 135 135 0 0 1 355 280" stroke="#0B4F3A" strokeWidth="1.25" />

      {/* Solid solar geometry disc */}
      <circle cx="332" cy="96" r="34" fill="#F5B800" />
      <circle cx="332" cy="96" r="46" stroke="#141E1A" strokeWidth="1.25" />

      {/* Incidence rays */}
      <line x1="292" y1="130" x2="168" y2="216" stroke="#141E1A" strokeWidth="1.25" strokeDasharray="3 3" />
      <line x1="312" y1="142" x2="224" y2="232" stroke="#0B4F3A" strokeWidth="1.5" />

      {/* Tessellated flat photovoltaic module plane */}
      <g transform="translate(86, 178)">
        <polygon points="0,48 168,0 232,62 64,110" fill="#0B4F3A" stroke="#141E1A" strokeWidth="1.5" />
        <line x1="42" y1="36" x2="106" y2="98" stroke="#F7F6F2" strokeWidth="1" strokeOpacity="0.65" />
        <line x1="84" y1="24" x2="148" y2="86" stroke="#F7F6F2" strokeWidth="1" strokeOpacity="0.65" />
        <line x1="126" y1="12" x2="190" y2="74" stroke="#F7F6F2" strokeWidth="1" strokeOpacity="0.65" />
        <line x1="32" y1="79" x2="200" y2="31" stroke="#F7F6F2" strokeWidth="1" strokeOpacity="0.65" />
        {/* Highlighted active energy cell */}
        <polygon points="84,24 126,12 158,43 116,55" fill="#F5B800" />
      </g>

      {/* Net-metering bidirectional node bridge */}
      <g>
        <rect x="46" y="294" width="12" height="12" fill="#0B4F3A" />
        <rect x="224" y="294" width="12" height="12" fill="#F5B800" stroke="#141E1A" strokeWidth="1" />
        <rect x="402" y="294" width="12" height="12" fill="#141E1A" />
        <line x1="58" y1="300" x2="224" y2="300" stroke="#0B4F3A" strokeWidth="2" />
        <line x1="236" y1="300" x2="402" y2="300" stroke="#141E1A" strokeWidth="2" strokeDasharray="6 3" />
      </g>

      {/* Technical callout labels */}
      <text x="24" y="34" fill="#0B4F3A" fontFamily="IBM Plex Mono, monospace" fontSize="10" fontWeight="600">
        20.2961° N · ODISHA SOLAR GEOMETRY
      </text>
      <text x="46" y="328" fill="#4B5563" fontFamily="IBM Plex Mono, monospace" fontSize="9.5">
        PV ARRAY
      </text>
      <text x="196" y="328" fill="#0B4F3A" fontFamily="IBM Plex Mono, monospace" fontSize="9.5" fontWeight="600">
        BI-DIR METER
      </text>
      <text x="368" y="328" fill="#4B5563" fontFamily="IBM Plex Mono, monospace" fontSize="9.5">
        11KV FEEDER
      </text>
    </svg>
  )
}
