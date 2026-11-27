import Markdown from '../../ui/Markdown'

type Props = { text: string; open?: boolean; label?: string }

/** The agent's own text, as it wrote it: shown in place when it could not be read, or behind a toggle. */
export default function Verbatim({ text, open = false, label = 'Texto original del agente' }: Props) {
  if (open) {
    return (
      <div className="message__body verbatim">
        <Markdown>{text}</Markdown>
      </div>
    )
  }
  return (
    <details className="verbatim-toggle">
      <summary>{label}</summary>
      <div className="message__body verbatim">
        <Markdown>{text}</Markdown>
      </div>
    </details>
  )
}
