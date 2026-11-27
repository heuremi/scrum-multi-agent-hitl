import type { ChipState } from '../model/agenda'
import type { PointedStory } from '../model/question'
import { formatNumber } from '../model/sprint'

/** The approved stories with their points. */
export function PointChips({ stories }: { stories: PointedStory[] }) {
  return (
    <ul className="point-chips">
      {stories.map((story) => (
        <li key={story.key}>
          <span className="station-key">{story.key}</span>
          <span>{story.title}</span>
          <span className="point-chips__points">{formatNumber(story.points)} pts</span>
        </li>
      ))}
    </ul>
  )
}

const CHIP_TEXT: Record<ChipState, string> = { done: 'aprobada', current: 'en curso', ahead: 'pendiente' }

/** The sprint's stories while they are broken down, each with where it is. */
export function StoryChips({
  chips,
  preview,
}: {
  chips: { key: string; points: number | null; state: ChipState }[]
  preview?: number
}) {
  return (
    <ul className="story-chips" aria-label="Historias del sprint">
      {chips.map((chip, index) => (
        <li
          key={chip.key}
          className={`story-chip story-chip--${chip.state} ${preview === index ? 'story-chip--preview' : ''}`}
          title={`${chip.key}: ${CHIP_TEXT[chip.state]}`}
        >
          <span className="story-chip__mark" aria-hidden="true" />
          <span className="station-key">{chip.key}</span>
          {chip.points !== null && <span className="story-chip__points">{formatNumber(chip.points)}</span>}
          <span className="visually-hidden">, {CHIP_TEXT[chip.state]}</span>
        </li>
      ))}
    </ul>
  )
}
