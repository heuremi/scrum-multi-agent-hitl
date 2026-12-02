import type { ReactNode } from 'react'

/** The human's answer in the conversation: its text, or what children show in its place. */
export default function YourAnswer({ text, children }: { text?: string; children?: ReactNode }) {
  return (
    <article className="message">
      <span className="avatar avatar--you" aria-hidden="true">
        Tú
      </span>
      <div className="message__main">
        <p className="message__who">
          <strong>Tú</strong>
          <span>Respuesta</span>
        </p>
        {children ?? <p className="message__answer">{text}</p>}
      </div>
    </article>
  )
}
