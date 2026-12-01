import type { StoryText } from '../model/question'

/** A story as the team reads it: as a, I want, so that; its criteria; and what the client still has to answer. */
export default function StoryBody({ story }: { story: StoryText }) {
  return (
    <div className="story-body">
      <p className="story-body__line">
        <b>Como</b> {story.asA}, <b>quiero</b> {story.iWant}, <b>para</b> {story.soThat.replace(/\.$/, '')}.
      </p>
      {story.criteria.length > 0 && (
        <>
          <h3 className="story-body__label">Criterios de aceptación</h3>
          <ol className="story-body__list">
            {story.criteria.map((criterion, index) => (
              <li key={index}>{criterion}</li>
            ))}
          </ol>
        </>
      )}
      {story.pending.length > 0 && (
        <>
          <h3 className="story-body__label">Pendiente con el cliente</h3>
          <ul className="story-body__list story-body__list--pending">
            {story.pending.map((question, index) => (
              <li key={index}>{question}</li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
