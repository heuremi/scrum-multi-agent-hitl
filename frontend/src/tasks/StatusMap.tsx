import { useEffect, useRef } from 'react'
import { actionsOf, statusLabel, toneOf, type Action, type Development } from './status'

type Station = 'started' | 'running' | 'waiting' | 'stopped' | 'finished' | 'abandoned'
type Anchor = 'start' | 'middle' | 'end'

const WIDTH = 960
const HEIGHT = 252
const PILL = { width: 104, height: 26 }

const STATIONS: Record<Station, { x: number; y: number; label: [number, number, Anchor]; here: [number, number] }> = {
  started: { x: 80, y: 60, label: [80, 104, 'middle'], here: [0, 0] },
  running: { x: 480, y: 60, label: [480, 26, 'middle'], here: [590, 8] },
  finished: { x: 880, y: 60, label: [880, 104, 'middle'], here: [828, 2] },
  waiting: { x: 690, y: 128, label: [726, 133, 'start'], here: [726, 146] },
  stopped: { x: 270, y: 128, label: [236, 133, 'end'], here: [130, 158] },
  abandoned: { x: 480, y: 190, label: [480, 238, 'middle'], here: [548, 222] },
}

type Edge = {
  id: string
  stations: [Station, Station]
  d: string
  tone: 'running' | 'waiting' | 'stopped' | 'abandoned'
  spur: boolean
  action?: Action
  label?: [string, number, number]
}

const EDGES: Edge[] = [
  { id: 'start', stations: ['started', 'running'], d: 'M80 60 H480', tone: 'running', spur: false },
  { id: 'finish', stations: ['running', 'finished'], d: 'M480 60 H880', tone: 'running', spur: false },
  { id: 'ask', stations: ['running', 'waiting'], d: 'M480 60 L548 128 H690', tone: 'waiting', spur: true, action: 'answer', label: ['responder', 619, 117] },
  { id: 'stop', stations: ['running', 'stopped'], d: 'M480 60 L412 128 H270', tone: 'stopped', spur: true, action: 'retry', label: ['reintentar', 341, 117] },
  { id: 'abandon-waiting', stations: ['waiting', 'abandoned'], d: 'M690 128 L628 190 H480', tone: 'abandoned', spur: true, action: 'abandon', label: ['abandonar', 554, 180] },
  { id: 'abandon-stopped', stations: ['stopped', 'abandoned'], d: 'M270 128 L332 190 H480', tone: 'abandoned', spur: true, action: 'abandon', label: ['abandonar', 406, 180] },
]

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
  const current: Station = development.status
  const scroller = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const element = scroller.current
    if (!element) {
      return
    }
    const overflows = element.scrollWidth > element.clientWidth
    element.classList.toggle('is-panning', overflows)
    if (overflows) {
      element.tabIndex = 0
      element.scrollLeft = (STATIONS[current].x / WIDTH) * element.scrollWidth - element.clientWidth / 2
    } else {
      element.removeAttribute('tabindex')
    }
  }, [current])

  const actions = actionsOf(development)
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
    EDGES.filter((edge) => edge.stations.includes(station)).every((edge) => edgeState(edge) === 'is-dim')
  const labels = { ...LABELS, waiting: development.mine ? 'Espera tu respuesta' : LABELS.waiting }
  const summary = `Mapa del recorrido. Estás en: ${statusLabel(development)}.${
    actions.length ? ` Puedes ${actions.map((action) => ACTION_WORDS[action]).join(' o ')}.` : ''
  }`
  const [hereX, hereY] = STATIONS[current].here

  return (
    <div className="map-scroll" ref={scroller}>
      <svg
        className={`map map--${toneOf(development)}`}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={summary}
      >
        {EDGES.map((edge) => {
          const state = edgeState(edge)
          return (
            <g key={edge.id} className={`map-edge map-edge--${edge.tone} ${state}`}>
              {edge.tone === 'waiting' && <path className="map-edge__casing" d={edge.d} />}
              <path className="map-edge__line" d={edge.d} />
              {(state === 'is-lit' || state === 'is-hot' || (state === 'is-calm' && isLit(edge))) && edge.label && (
                <text className="map-edge__label" x={edge.label[1]} y={edge.label[2]} textAnchor="middle">
                  {edge.label[0]}
                </text>
              )}
            </g>
          )
        })}
        {(Object.keys(STATIONS) as Station[]).map((station) => {
          const { x, y, label } = STATIONS[station]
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
                {labels[station]}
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
    </div>
  )
}
