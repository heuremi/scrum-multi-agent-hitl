import type { Station } from '../model/line'

/** The station's title: what this part of the generation is, or the story with its key as the station name. */
export default function StationTitle({ station }: { station: Station }) {
  switch (station.kind) {
    case 'context':
      return 'Preguntas del PO'
    case 'goal':
      return 'Product Goal'
    case 'writing':
      return 'Historias de usuario'
    case 'story':
      return <Named id={station.story.id} title={station.story.title} />
    case 'saved':
      return <Named id={station.story.id} title={station.story.i_want} />
    case 'pending': {
      const count = station.last - station.first + 1
      return station.keys ?? `${count} ${count === 1 ? 'historia más' : 'historias más'}`
    }
    case 'run':
      return station.story ? <Named id={station.story.id} title={station.story.title} /> : 'Historia en curso'
    case 'close':
      return 'Publicación en Jira'
  }
}

function Named({ id, title }: { id: string; title: string }) {
  return (
    <>
      <span className="stop__key">{id}</span> {title.charAt(0).toUpperCase() + title.slice(1)}
    </>
  )
}
