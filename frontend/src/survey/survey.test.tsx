import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, beforeEach, expect, test, vi } from 'vitest'
import SessionSurvey from './SessionSurvey'
import { ANSWERED, QUESTIONNAIRE } from './survey.fixture'

type Reply = { status?: number; body: unknown }

const QUESTIONS = 'GET /api/survey/user_stories'
const RESPONSES = 'GET /api/survey/user_stories/sessions/run-1'
const SEND = 'POST /api/survey/user_stories/sessions/run-1'

let replies: Record<string, Reply | Reply[]>
let requests: { route: string; body: unknown }[]

// jsdom has no modal dialogs (opening and closing only toggle the open attribute) and does not scroll.
beforeAll(() => {
  Element.prototype.scrollIntoView = () => {}
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
})

beforeEach(() => {
  replies = { [QUESTIONS]: { body: QUESTIONNAIRE }, [RESPONSES]: { body: [] }, [SEND]: { status: 201, body: ANSWERED } }
  requests = []
  vi.stubGlobal('fetch', async (request: Request) => {
    const route = `${request.method} ${new URL(request.url).pathname}`
    const text = await request.text()
    requests.push({ route, body: text ? JSON.parse(text) : undefined })
    const reply = nextReply(route)
    return new Response(JSON.stringify(reply.body), {
      status: reply.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    })
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
})

function nextReply(route: string): Reply {
  const reply = replies[route]
  if (!reply) {
    return { status: 500, body: { detail: `No reply for ${route}` } }
  }
  if (Array.isArray(reply)) {
    return reply.length > 1 ? reply.shift()! : reply[0]
  }
  return reply
}

function renderSurvey() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <SessionSurvey
        flow="user_stories"
        sessionId="run-1"
        session={{ flow: 'Historias de usuario', outcome: { tone: 'completed', label: 'Terminado', note: 'Backlog generado' } }}
      />
    </QueryClientProvider>,
  )
}

function sent(route: string) {
  return requests.filter((request) => request.route === route).map((request) => request.body)
}

async function choose(statement: string, option: string) {
  const line = await screen.findByRole('radiogroup', { name: statement })
  fireEvent.click(within(line).getByRole('radio', { name: option }))
}

async function answerAll() {
  await choose('Las historias eran fáciles de entender.', 'De acuerdo')
  await choose('Las preguntas del PO-IA eran claras.', 'No aplica')
  await choose('¿Cuánto usaste otras herramientas de IA?', 'No las usé')
  fireEvent.click(screen.getByRole('checkbox', { name: 'Lo consulté con mi equipo' }))
  fireEvent.click(screen.getByRole('checkbox', { name: 'Lo comparé con lo que sé del producto' }))
}

const send = () => fireEvent.click(screen.getByRole('button', { name: 'Enviar respuestas' }))

test('the survey opens by itself for a session that has not answered, with the questionnaire of its flow', async () => {
  renderSurvey()

  const dialog = await screen.findByRole('dialog', { name: '¿Qué tal fue la sesión?' })
  const description = document.getElementById(dialog.getAttribute('aria-describedby') ?? '')
  expect(description?.textContent).toContain('Historias de usuario')
  expect(description?.textContent).toContain('Terminado')
  expect(await within(dialog).findByText('Responde pensando en lo que propuso el PO-IA.')).toBeTruthy()
  // Five points each, and one more where the question may not apply.
  expect(within(dialog).getAllByRole('radio')).toHaveLength(16)
  expect(within(dialog).getAllByRole('checkbox')).toHaveLength(3)
  expect(within(dialog).getByRole('textbox', { name: '¿Qué cambiarías de lo que propuso el PO-IA?' })).toBeTruthy()
  expect(within(dialog).getByText('0 de 4 respondidas')).toBeTruthy()
  expect(document.activeElement).toBe(within(dialog).getByRole('heading', { name: '¿Qué tal fue la sesión?' }))
})

test('the questions come under the title of their section, with how much of it is answered', async () => {
  renderSurvey()

  const asked = await screen.findByRole('region', { name: 'Preguntas y refinamiento' })
  expect(within(asked).getByRole('radiogroup', { name: 'Las preguntas del PO-IA eran claras.' })).toBeTruthy()
  expect(within(asked).getByRole('textbox', { name: '¿Qué cambiarías de lo que propuso el PO-IA?' })).toBeTruthy()
  expect(within(asked).getByText('0 de 1')).toBeTruthy()
  expect(screen.getAllByRole('region').map((section) => within(section).getByRole('heading').textContent)).toEqual([
    'Historias propuestas',
    'Preguntas y refinamiento',
    'Bitácora',
  ])

  await choose('Las preguntas del PO-IA eran claras.', 'No aplica')

  expect(within(asked).getByText('1 de 1')).toBeTruthy()
  expect(within(screen.getByRole('region', { name: 'Bitácora' })).getByText('0 de 2')).toBeTruthy()
})

test('a questionnaire without sections shows its questions without titles', async () => {
  const questions = QUESTIONNAIRE.questions.map((question) => ({ ...question, section: null }))
  replies[QUESTIONS] = { body: { ...QUESTIONNAIRE, questions } }
  renderSurvey()

  expect(await screen.findByRole('radiogroup', { name: 'Las historias eran fáciles de entender.' })).toBeTruthy()
  expect(screen.queryAllByRole('region')).toHaveLength(0)
  expect(screen.getAllByRole('heading')).toHaveLength(1)
})

test('a session that already answered is not asked again', async () => {
  replies[RESPONSES] = { body: [ANSWERED] }
  renderSurvey()

  await waitFor(() => expect(sent(RESPONSES)).toHaveLength(1))
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(sent(QUESTIONS)).toHaveLength(0)
})

test('a session whose responses cannot be checked says so instead of skipping the survey', async () => {
  replies[RESPONSES] = [{ status: 404, body: { detail: 'No hay una sesión run-1' } }, { body: [] }]
  renderSurvey()

  expect(await screen.findByText(/No se pudo comprobar si esta sesión ya respondió la encuesta\./)).toBeTruthy()
  expect(screen.queryByRole('dialog')).toBeNull()

  fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }))

  expect(await screen.findByRole('dialog', { name: '¿Qué tal fue la sesión?' })).toBeTruthy()
})

test('the answers are not sent while a required question is missing', async () => {
  renderSurvey()
  await choose('Las historias eran fáciles de entender.', 'De acuerdo')
  expect(screen.getByText('1 de 4 respondidas')).toBeTruthy()

  send()

  expect(sent(SEND)).toHaveLength(0)
  const missing = screen.getByRole('radiogroup', { name: 'Las preguntas del PO-IA eran claras.' })
  expect(missing.getAttribute('aria-invalid')).toBe('true')
  expect(within(missing).getByText('Elige una opción.')).toBeTruthy()
  const options = screen.getByRole('group', { name: '¿Cómo verificaste lo que propuso el PO-IA?' })
  expect(within(options).getByText('Marca al menos una.')).toBeTruthy()
  expect(screen.getByText('Faltan 3 respuestas')).toBeTruthy()
  expect(document.activeElement).toBe(within(missing).getByRole('radio', { name: 'Muy en desacuerdo' }))

  await choose('Las preguntas del PO-IA eran claras.', 'No aplica')
  fireEvent.click(screen.getByRole('checkbox', { name: 'No lo verifiqué' }))
  expect(screen.getByText('Falta 1 respuesta')).toBeTruthy()
  expect(screen.getAllByText('Elige una opción.')).toHaveLength(1)
})

test('sending saves every kind of answer and thanks with what was saved', async () => {
  renderSurvey()
  await answerAll()
  fireEvent.change(screen.getByRole('textbox', { name: '¿Qué cambiarías de lo que propuso el PO-IA?' }), {
    target: { value: ' Menos historias ' },
  })
  expect(screen.getByText('4 de 4 respondidas')).toBeTruthy()

  send()

  expect(await screen.findByRole('heading', { name: 'Gracias por responder' })).toBeTruthy()
  expect(sent(SEND)).toEqual([
    {
      moment: 'end',
      answers: { i1: 4, i14: 'not_applicable', change: 'Menos historias', b1: ['knowledge', 'team'], b4: 0 },
    },
  ])
  const saved = screen.getAllByRole('term').map((term) => {
    const answer = term.nextElementSibling as HTMLElement
    const marked = within(answer).queryAllByRole('listitem')
    return [term.textContent, marked.length ? marked.map((item) => item.textContent) : answer.textContent]
  })
  expect(saved).toEqual([
    ['Las historias eran fáciles de entender.', 'De acuerdo'],
    ['Las preguntas del PO-IA eran claras.', 'No aplica'],
    ['¿Qué cambiarías de lo que propuso el PO-IA?', 'Sin respuesta'],
    ['¿Cómo verificaste lo que propuso el PO-IA?', ['Lo comparé con lo que sé del producto', 'Lo consulté con mi equipo']],
    ['¿Cuánto usaste otras herramientas de IA?', 'No las usé'],
  ])
  expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Gracias por responder' }))
})

test('a failed save says so, keeps the answers and can be sent again', async () => {
  replies[SEND] = [{ status: 500, body: { detail: 'Sin conexión con la base de datos' } }, { status: 201, body: ANSWERED }]
  renderSurvey()
  await answerAll()

  send()

  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toContain('No se pudo guardar la encuesta. Tus respuestas siguen aquí: envíalas de nuevo.')
  expect(alert.textContent).toContain('Sin conexión con la base de datos')
  expect(screen.queryByRole('heading', { name: 'Gracias por responder' })).toBeNull()
  const line = screen.getByRole('radiogroup', { name: 'Las historias eran fáciles de entender.' })
  expect((within(line).getByRole('radio', { name: 'De acuerdo' }) as HTMLInputElement).checked).toBe(true)

  send()

  expect(await screen.findByRole('heading', { name: 'Gracias por responder' })).toBeTruthy()
  expect(sent(SEND)).toHaveLength(2)
})

test('a session answered meanwhile shows what it had saved', async () => {
  replies[RESPONSES] = [{ body: [] }, { body: [ANSWERED] }]
  replies[SEND] = { status: 409, body: { detail: 'The session already answered at the end' } }
  renderSurvey()
  await answerAll()

  send()

  expect(await screen.findByRole('heading', { name: 'Gracias por responder' })).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull()
})

test('a questionnaire that does not load can be asked for again', async () => {
  replies[QUESTIONS] = [{ status: 404, body: { detail: 'El archivo de preguntas no existe' } }, { body: QUESTIONNAIRE }]
  renderSurvey()

  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toContain('No se pudo cargar la encuesta.')
  expect(alert.textContent).toContain('El archivo de preguntas no existe')

  fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }))

  expect(await screen.findByRole('radiogroup', { name: 'Las historias eran fáciles de entender.' })).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull()
})

test('a survey closed without its questions stays one button away', async () => {
  replies[QUESTIONS] = [{ status: 404, body: { detail: 'El archivo de preguntas no existe' } }, { body: QUESTIONNAIRE }]
  renderSurvey()
  await screen.findByRole('alert')

  fireEvent.click(screen.getByRole('button', { name: 'Cerrar' }))

  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByText('Falta responder la encuesta de esta sesión.')).toBeTruthy()
  const open = screen.getByRole('button', { name: 'Responder la encuesta' })
  expect(document.activeElement).toBe(open)

  fireEvent.click(open)

  expect(await screen.findByRole('radiogroup', { name: 'Las historias eran fáciles de entender.' })).toBeTruthy()
})

test('escape does not close the survey before it is saved', async () => {
  renderSurvey()
  const dialog = await screen.findByRole('dialog')
  await screen.findByRole('radiogroup', { name: 'Las historias eran fáciles de entender.' })

  const escape = new Event('cancel', { cancelable: true })
  fireEvent(dialog, escape)

  expect(escape.defaultPrevented).toBe(true)
  expect(screen.getByRole('dialog')).toBeTruthy()
})

test('closing after the thanks leaves nothing to answer', async () => {
  renderSurvey()
  await answerAll()
  send()
  await screen.findByRole('heading', { name: 'Gracias por responder' })

  fireEvent.click(screen.getByRole('button', { name: 'Cerrar' }))

  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.queryByRole('button', { name: 'Responder la encuesta' })).toBeNull()
})
