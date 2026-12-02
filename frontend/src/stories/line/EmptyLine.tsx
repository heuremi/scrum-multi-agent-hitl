import Stop from '../../ui/Stop'

const STATIONS = [
  { id: 'context', label: 'Contexto', title: 'Preguntas del PO', ahead: 'El PO lee el contexto y te pregunta lo que falta.' },
  { id: 'goal', label: 'Objetivo', title: 'Product Goal', ahead: 'El PO propone el Product Goal; tú lo apruebas o pides cambios.' },
  {
    id: 'writing',
    label: 'Historias',
    title: 'Historias de usuario',
    ahead: 'El PO escribe las historias y te muestra cada una para que la revises.',
  },
  { id: 'close', label: 'Cierre', title: 'Publicación en Jira', ahead: 'El PO publica en Jira las historias que apruebes.' },
]

/** The line before the backlog exists: what each station will hold. */
export default function EmptyLine() {
  return (
    <ol className="agenda" aria-label="Recorrido del backlog">
      {STATIONS.map((station) => (
        <Stop
          key={station.id}
          id={`station-${station.id}`}
          label={station.label}
          title={station.title}
          state="ahead"
          tone="ahead"
          aside={<span className="stop__state">Pendiente</span>}
        >
          <p className="stop__ahead">{station.ahead}</p>
        </Stop>
      ))}
    </ol>
  )
}
