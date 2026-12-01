import type { Backlog, StoryRun } from './model/backlog'

/** The context document and the machine that drives the run, in one line; the instruction is in the context's station. */
export default function StoriesMeta({ backlog, run }: { backlog: Backlog; run: StoryRun }) {
  const title = titleOf(backlog.context)
  return (
    <dl className="stories-meta">
      {title && (
        <div>
          <dt>Contexto</dt>
          <dd title={title}>{title}</dd>
        </div>
      )}
      <div>
        <dt>Conducido desde</dt>
        <dd>{run.mine ? 'esta máquina' : 'otra máquina'}</dd>
      </div>
    </dl>
  )
}

/** The context document's first heading, which names it; null when it has none. */
function titleOf(context: string): string | null {
  return context.match(/^#{1,3}\s+(.+?)\s*#*\s*$/m)?.[1] ?? null
}
