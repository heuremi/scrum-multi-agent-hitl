export default function YourAnswer({ text }: { text: string }) {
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
        <p className="message__answer">{text}</p>
      </div>
    </article>
  )
}
