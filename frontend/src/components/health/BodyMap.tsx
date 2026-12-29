// A schematic body made for this app (Phase 22). It marks no result and shows no person: every reader sees the same drawing.
export interface Sys { id: string; name: string; system?: string; map_region: string }

// Marker positions on the schematic (viewBox 0 0 200 420). Positions show roughly where to look; sizes mean nothing.
const POS: Record<string, [number, number]> = { brain: [100, 32], endocrine: [100, 84], lungs: [78, 122], heart: [112, 134],
  liver: [82, 168], pancreas: [112, 180], kidneys: [133, 201], digestive: [98, 214], musculoskeletal: [80, 310] }

// `numbered`: each marker carries its place in the list beside the drawing. The chosen marker is larger, filled and has a
// second ring, so that it is not told apart by colour alone.
export function BodyMap({ systems, current, onPick, className, numbered }: { systems: Sys[]; current: string
  onPick?: (id: string) => void; className?: string; numbered?: boolean }) {
  return (
    // The list beside this drawing offers the same choices to keyboard and screen-reader users.
    <svg viewBox="0 0 200 420" className={className ?? "mx-auto h-96 w-auto lg:h-[26rem]"} aria-hidden="true" focusable="false">
      <g fill="var(--brand-lavender)" stroke="var(--primary)" strokeOpacity="0.45" strokeWidth="1.5" strokeLinejoin="round">
        <path d="M58 98 Q42 102 38 124 L26 208 Q24 220 32 221 Q39 222 41 210 L58 140 Z" />
        <path d="M142 98 Q158 102 162 124 L174 208 Q176 220 168 221 Q161 222 159 210 L142 140 Z" />
        <path d="M64 226 L70 392 Q71 404 82 404 Q92 404 92 392 L98 246 L102 246 L108 392 Q108 404 118 404 Q129 404 130 392 L136 226 Z" />
        <path d="M88 60 L88 84 Q62 92 57 104 Q64 160 62 190 Q62 216 64 232 Q100 256 136 232 Q138 216 138 190 Q136 160 143 104 Q138 92 112 84 L112 60 Z" />
        <ellipse cx="100" cy="38" rx="25" ry="31" />
      </g>
      {systems.map((s, i) => {
        const [x, y] = POS[s.map_region] ?? [100, 210]
        const on = s.id === current
        return (
          <g key={s.id} onClick={onPick && (() => onPick(s.id))} className={onPick && "cursor-pointer"}>
            <circle cx={x} cy={y} r="17" fill="transparent" />
            {on && <circle cx={x} cy={y} r="17" fill="none" stroke="var(--foreground)" strokeWidth="2" data-ring />}
            <circle cx={x} cy={y} r={numbered ? (on ? 13 : 11) : on ? 9 : 6} fill={on ? "var(--primary)" : "var(--card)"}
              stroke="var(--primary)" strokeWidth="2.5" />
            {numbered && <text x={x} y={y} textAnchor="middle" dominantBaseline="central" fontSize={on ? 15 : 13} fontWeight="700"
              fill={on ? "var(--primary-foreground)" : "var(--foreground)"}>{i + 1}</text>}
          </g>)
      })}
    </svg>
  )
}
