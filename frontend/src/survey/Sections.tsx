import { useId, type ReactNode } from 'react'
import { progressOf, type Answers, type Question, type Section } from './model'

type Props = {
  sections: Section[]
  answers: Answers
  /** Draws one question. */
  children: (question: Question) => ReactNode
}

/** The questions under the title of their section, with how much of each section is answered. */
export default function Sections({ sections, answers, children }: Props) {
  const id = useId()
  return (
    <>
      {sections.map((section, index) => {
        const { answered, required } = progressOf(section, answers)
        const done = required > 0 && answered === required
        return (
          <section key={index} className="survey-section" aria-labelledby={section.title ? `${id}-${index}` : undefined}>
            {section.title && (
              <header className="survey-section__head">
                <h3 id={`${id}-${index}`} className="survey-section__title">
                  {section.title}
                </h3>
                <span className={`survey-section__count ${done ? 'survey-section__count--done' : ''}`.trim()}>
                  {required === 0 ? (
                    'Opcional'
                  ) : (
                    <>
                      {answered} de {required}
                      <span className="visually-hidden"> respondidas</span>
                    </>
                  )}
                </span>
              </header>
            )}
            {section.questions.map((question) => children(question))}
          </section>
        )
      })}
    </>
  )
}
