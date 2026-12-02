import { actionsOf, statusLabel, toneOf, type Action, type Development } from './status'

type Station = 'started' | 'running' | 'waiting' | 'stopped' | 'finished' | 'abandoned'
type Anchor = 'start' | 'middle' | 'end'

const PILL = { width: 104, height: 26 }

type Spot = { x: number; y: number; label: [number, number, Anchor]; here: [number, number]; wrap?: boolean }

type Edge = {
  id: string
  stations: [Station, Station]
  d: string
  tone: 'running' | 'waiting' | 'stopped' | 'abandoned'
  spur: boolean
  action?: Action
  label?: [string, number, number, Anchor?]
}

type Layout = { name: 'wide' | 'tall'; width: number; height: number; stations: Record<Station, Spot>; edges: Edge[] }

/** The map on a wide screen: the trunk runs left to right and the branches hang below it. */
const WIDE: Layout = {
  name: 'wide',
  width: 960,
  height: 252,
  stations: {
    started: { x: 80, y: 60, label: [80, 104, 'middle'], here: [0, 0] },
    running: { x: 480, y: 60, label: [480, 26, 'middle'], here: [590, 8] },
    finished: { x: 880, y: 60, label: [880, 104, 'middle'], here: [828, 2] },
    waiting: { x: 690, y: 128, label: [726, 133, 'start'], here: [726, 146] },
    stopped: { x: 270, y: 128, label: [236, 133, 'end'], here: [130, 158] },
    abandoned: { x: 480, y: 190, label: [480, 238, 'middle'], here: [548, 222] },
  },
  edges: [
    { id: 'start', stations: ['started', 'running'], d: 'M80 60 H480', tone: 'running', spur: false },
    { id: 'finish', stations: ['running', 'finished'], d: 'M480 60 H880', tone: 'running', spur: false },
    { id: 'ask', stations: ['running', 'waiting'], d: 'M480 60 L548 128 H690', tone: 'waiting', spur: true, action: 'answer', label: ['responder', 619, 117] },
    { id: 'stop', stations: ['running', 'stopped'], d: 'M480 60 L412 128 H270', tone: 'stopped', spur: true, action: 'retry', label: ['reintentar', 341, 117] },
    { id: 'abandon-waiting', stations: ['waiting', 'abandoned'], d: 'M690 128 L628 190 H480', tone: 'abandoned', spur: true, action: 'abandon', label: ['abandonar', 554, 180] },
    { id: 'abandon-stopped', stations: ['stopped', 'abandoned'], d: 'M270 128 L332 190 H480', tone: 'abandoned', spur: true, action: 'abandon', label: ['abandonar', 406, 180] },
  ],
}

/** The same map on a phone: the trunk runs top to bottom and the branches form a diamond to its right. */
const TALL: Layout = {
  name: 'tall',
  width: 370,
  height: 440,
  stations: {
    started: { x: 120, y: 40, label: [88, 46, 'end'], here: [0, 0] },
    running: { x: 120, y: 200, label: [88, 194, 'end'], here: [0, 144], wrap: true },
    finished: { x: 120, y: 410, label: [88, 416, 'end'], here: [152, 397] },
    stopped: { x: 180, y: 140, label: [180, 108, 'middle'], here: [128, 64] },
    waiting: { x: 180, y: 260, label: [180, 298, 'middle'], here: [128, 328], wrap: true },
    abandoned: { x: 240, y: 200, label: [272, 206, 'start'], here: [266, 216] },
  },
  // only one branch from the trunk is ever lit, so its label takes the middle of the diamond; those to Abandonado sit outside
  edges: [
    { id: 'start', stations: ['started', 'running'], d: 'M120 40 V200', tone: 'running', spur: false },
    { id: 'finish', stations: ['running', 'finished'], d: 'M120 200 V410', tone: 'running', spur: false },
    { id: 'ask', stations: ['running', 'waiting'], d: 'M120 200 L180 260', tone: 'waiting', spur: true, action: 'answer', label: ['responder', 180, 205] },
    { id: 'stop', stations: ['running', 'stopped'], d: 'M120 200 L180 140', tone: 'stopped', spur: true, action: 'retry', label: ['reintentar', 180, 205] },
    { id: 'abandon-waiting', stations: ['waiting', 'abandoned'], d: 'M180 260 L240 200', tone: 'abandoned', spur: true, action: 'abandon', label: ['abandonar', 222, 246, 'start'] },
    { id: 'abandon-stopped', stations: ['stopped', 'abandoned'], d: 'M180 140 L240 200', tone: 'abandoned', spur: true, action: 'abandon', label: ['abandonar', 222, 166, 'start'] },
  ],
}

const LABELS: Record<Station, string> = {
  started: 'Iniciado',
  running: 'Developer trabajando',
  waiting: 'Espera respuesta',
  stopped: 'Detenido',
  finished: 'Terminado',
  abandoned: 'Abandonado',
}

const ACTION_WORDS: Record<Action, string> = { answer: 'responder', retry: 'reintentar', abandon: 'abandonar' }

export default function StatusMap({ development, highlight }: { development: Development; highlight: Action | null }) {
  const actions = actionsOf(development)
  const labels = { ...LABELS, waiting: development.mine ? 'Espera tu respuesta' : LABELS.waiting }
  const summary = `Mapa del recorrido. Estás en: ${statusLabel(development)}.${
    actions.length ? ` Puedes ${actions.map((action) => ACTION_WORDS[action]).join(' o ')}.` : ''
  }`

  // CSS shows one layout by the width of the card; the hidden one leaves the accessibility tree
  return (
    <div className="map-scroll">
      {[WIDE, TALL].map((layout) => (
        <Diagram
          key={layout.name}
          layout={layout}
          development={development}
          labels={labels}
          actions={actions}
          highlight={highlight}
          summary={summary}
        />
      ))}
    </div>
  )
}

function Diagram({
  layout,
  development,
  labels,
  actions,
  highlight,
  summary,
}: {
  layout: Layout
  development: Development
  labels: Record<Station, string>
  actions: Action[]
  highlight: Action | null
  summary: string
}) {
  const current: Station = development.status
  const { stations, edges } = layout
  const touches = (edge: Edge) => edge.stations.includes(current)
  const isLit = (edge: Edge) => touches(edge) && edge.action !== undefined && actions.includes(edge.action)
  const edgeState = (edge: Edge) => {
    if (!edge.spur) {
      return ''
    }
    if (!touches(edge)) {
      return 'is-dim'
    }
    if (!isLit(edge)) {
      return 'is-calm'
    }
    if (highlight) {
      return highlight === edge.action ? 'is-hot' : 'is-calm'
    }
    return 'is-lit'
  }
  const stationDim = (station: Station) =>
    edges.filter((edge) => edge.stations.includes(station)).every((edge) => edgeState(edge) === 'is-dim')
  const [hereX, hereY] = stations[current].here

  return (
    <svg
      className={`map map--${layout.name} map--${toneOf(development)}`}
      viewBox={`0 0 ${layout.width} ${layout.height}`}
      role="img"
      aria-label={summary}
    >
      {edges.map((edge) => {
        const state = edgeState(edge)
        return (
          <g key={edge.id} className={`map-edge map-edge--${edge.tone} ${state}`}>
            {edge.tone === 'waiting' && <path className="map-edge__casing" d={edge.d} />}
            <path className="map-edge__line" d={edge.d} />
            {(state === 'is-lit' || state === 'is-hot' || (state === 'is-calm' && isLit(edge))) && edge.label && (
              <text className="map-edge__label" x={edge.label[1]} y={edge.label[2]} textAnchor={edge.label[3] ?? 'middle'}>
                {edge.label[0]}
              </text>
            )}
          </g>
        )
      })}
      {(Object.keys(stations) as Station[]).map((station) => {
        const { x, y, label, wrap } = stations[station]
        const here = station === current
        const interchange = station === 'running' && !here
        return (
          <g
            key={station}
            className={`map-station map-station--${station} ${stationDim(station) ? 'is-dim' : ''} ${
              here ? 'is-here' : ''
            } ${interchange ? 'is-interchange' : ''}`}
          >
            {here && <circle className="map-station__halo" cx={x} cy={y} r={27} />}
            <circle className="map-station__dot" cx={x} cy={y} r={here ? 16 : interchange ? 13 : 11} />
            <text className="map-station__label" x={label[0]} y={label[1]} textAnchor={label[2]}>
              {wrap ? <Lines text={labels[station]} x={label[0]} /> : labels[station]}
            </text>
          </g>
        )
      })}
      <g className="map-here" aria-hidden="true">
        <rect x={hereX} y={hereY} width={PILL.width} height={PILL.height} rx={PILL.height / 2} />
        <text x={hereX + PILL.width / 2} y={hereY + 18} textAnchor="middle">
          Estás aquí
        </text>
      </g>
    </svg>
  )
}

/** A long station name on two lines, broken at its last space. */
function Lines({ text, x }: { text: string; x: number }) {
  const cut = text.lastIndexOf(' ')
  return (
    <>
      <tspan x={x}>{text.slice(0, cut)}</tspan>
      <tspan x={x} dy="1.15em">
        {text.slice(cut + 1)}
      </tspan>
    </>
  )
}
