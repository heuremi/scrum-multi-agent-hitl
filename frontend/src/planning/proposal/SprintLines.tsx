import { Link } from 'react-router'
import { useTasks } from '../../tasks/queries'
import { badgeOf as developmentBadge } from '../../tasks/status'
import StatusBadge from '../../ui/StatusBadge'
import type { Sprint } from '../model/planning'
import type { PointedStory } from '../model/question'
import { storiesOf } from '../model/sprint'
import Verbatim from '../../ui/Verbatim'

/** The published sprint: each story is a line and each of its tasks a station that opens its development. */
export default function SprintLines({ sprint, titles }: { sprint: Sprint; titles: PointedStory[] }) {
  const tasks = useTasks()
  const developments = new Map(tasks.data?.map((task) => [task.key, task.development]))
  const stories = storiesOf(sprint)
  const titleOf = (key: string) => titles.find((story) => story.key === key)?.title

  return (
    <div className="sprint-lines">
      {stories.length === 0 ? (
        <p className="stop__ahead">El sprint se publicó sin subtareas.</p>
      ) : (
        stories.map((story) => (
          <section key={story.key} className="sprint-line" aria-label={`${story.key}: ${story.tasks.length} subtareas`}>
            <h3 className="sprint-line__story">
              <span className="station-key">{story.key}</span>
              {titleOf(story.key) && <span>{titleOf(story.key)}</span>}
            </h3>
            <ol className="sprint-line__stations">
              {story.tasks.map((key) => {
                const development = developments.get(key)
                return (
                  <li key={key} className={development ? `sprint-line__stop--${developmentBadge(development).tone}` : undefined}>
                    <Link to={`/tasks/${key}`} className="sprint-line__station">
                      <span className="sprint-line__dot" aria-hidden="true" />
                      <span className="station-key">{key}</span>
                    </Link>
                    {development ? (
                      <StatusBadge {...developmentBadge(development)} />
                    ) : (
                      <span className="sprint-line__none">Sin desarrollo</span>
                    )}
                  </li>
                )
              })}
            </ol>
          </section>
        ))
      )}
      {sprint.tracker_id && (
        <p className="sprint-lines__tracker">
          Id del sprint en Jira: <span className="mono">{sprint.tracker_id}</span>
        </p>
      )}
      {sprint.planning.summary && <Verbatim text={sprint.planning.summary} label="Resumen del planning" />}
    </div>
  )
}
