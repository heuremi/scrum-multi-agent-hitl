import type { Proposal } from '../model/question'
import { formatNumber } from '../model/sprint'

type Tasks = Extract<Proposal, { kind: 'tasks' }>

export default function TaskTable({ proposal }: { proposal: Tasks }) {
  return (
    <table className="figures">
      <caption className="visually-hidden">
        Subtareas de {proposal.story.key}, {formatNumber(proposal.story.points)} puntos
      </caption>
      <thead>
        <tr>
          <th scope="col">Subtarea</th>
          <th scope="col" className="figures__num">
            Horas
          </th>
        </tr>
      </thead>
      <tbody>
        {proposal.tasks.map((task, index) => (
          <tr key={index}>
            <td>
              <span className="figures__line">
                <span className="figures__index">{index + 1}</span>
                <span className="figures__title">{task.summary}</span>
              </span>
              {task.description && <span className="figures__detail">{task.description}</span>}
              {task.criteria.length > 0 && (
                <ul className="figures__criteria" aria-label="Criterios de aceptación">
                  {task.criteria.map((criterion, number) => (
                    <li key={number}>{criterion}</li>
                  ))}
                </ul>
              )}
            </td>
            <td className="figures__num">{formatNumber(task.hours)}</td>
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr>
          <th scope="row">Total</th>
          <td className="figures__num">{formatNumber(proposal.total)}</td>
        </tr>
      </tfoot>
    </table>
  )
}
