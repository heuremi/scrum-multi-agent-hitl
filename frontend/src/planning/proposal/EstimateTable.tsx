import type { ReactNode } from 'react'
import type { PointedStory, Proposal } from '../model/question'
import { formatNumber } from '../model/sprint'

type Estimate = Extract<Proposal, { kind: 'estimate' }>

export default function EstimateTable({ proposal }: { proposal: Estimate }) {
  return (
    <table className="figures">
      <caption className="visually-hidden">Story points de las historias candidatas</caption>
      <thead>
        <tr>
          <th scope="col">Historia</th>
          <th scope="col" className="figures__num">
            Puntos
          </th>
        </tr>
      </thead>
      <tbody>
        <GroupRow>
          En el sprint · {formatNumber(proposal.points)} de {formatNumber(proposal.capacity)} puntos
        </GroupRow>
        {proposal.inSprint.map((story) => (
          <StoryRow key={story.key} story={story} />
        ))}
      </tbody>
      {proposal.inBacklog.length > 0 && (
        <tbody className="figures__out">
          <GroupRow>Quedan en el backlog</GroupRow>
          {proposal.inBacklog.map((story) => (
            <StoryRow key={story.key} story={story} />
          ))}
        </tbody>
      )}
    </table>
  )
}

function GroupRow({ children }: { children: ReactNode }) {
  return (
    <tr className="figures__group">
      <th scope="rowgroup" colSpan={2}>
        {children}
      </th>
    </tr>
  )
}

function StoryRow({ story }: { story: PointedStory }) {
  return (
    <tr>
      <td>
        <span className="figures__line">
          <span className="station-key">{story.key}</span>
          <span className="figures__title">{story.title}</span>
        </span>
        {story.change && <span className="figures__detail">{story.change}</span>}
      </td>
      <td className="figures__num">{formatNumber(story.points)}</td>
    </tr>
  )
}
