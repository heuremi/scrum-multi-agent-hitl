import type { StoryLine } from '../model/question'

export default function CandidateList({ stories }: { stories: StoryLine[] }) {
  return (
    <>
      <ul className="story-list">
        {stories.map((story) => (
          <li key={story.key}>
            <span className="station-key">{story.key}</span>
            <span>{story.title}</span>
          </li>
        ))}
      </ul>
      <p className="proposal__next">Después, el Developer las estima y deja en el sprint las que caben en la capacidad.</p>
    </>
  )
}
