import { errorMessage } from '../api/client'
import ErrorAlert from '../ui/ErrorAlert'
import Icon from '../ui/Icon'
import StatusBadge from '../ui/StatusBadge'
import { badgeOf, guideOf, type Connection } from './model/connections'
import { useConnections } from './queries'
import './connections.css'

export default function ConnectionsPage() {
  const connections = useConnections()
  const checking = connections.isFetching

  return (
    <div className="page connections">
      <header className="connections-head">
        <div>
          <h1 className="page-title">Conexiones</h1>
          <p className="page-lede">Lo que los agentes necesitan para trabajar con Jira y GitHub desde esta máquina.</p>
        </div>
        <div className="connections-head__check">
          <p className="connections-head__when" role="status">
            {checking ? 'Probando las conexiones…' : connections.isSuccess && `Última prueba: ${timeOf(connections.dataUpdatedAt)}`}
          </p>
          <button
            type="button"
            className="button button--secondary"
            disabled={checking}
            onClick={() => connections.refetch()}
          >
            Probar de nuevo
          </button>
        </div>
      </header>
      {connections.isError ? (
        checking ? (
          <ConnectionsSkeleton />
        ) : (
          <ErrorAlert>
            No se pudieron probar las conexiones: revisa que la API esté en marcha y prueba de nuevo.{' '}
            {errorMessage(connections.error)}
          </ErrorAlert>
        )
      ) : connections.data ? (
        <ul className="card connection-list">
          {connections.data.map((connection) => (
            <ConnectionRow key={connection.id} connection={connection} checking={checking} />
          ))}
        </ul>
      ) : (
        <ConnectionsSkeleton />
      )}
    </div>
  )
}

function ConnectionRow({ connection, checking }: { connection: Connection; checking: boolean }) {
  const guide = guideOf(connection.id)
  const down = !checking && connection.state !== 'connected'

  return (
    <li className="connection">
      <div className="connection__id">
        <h2 className="connection__name">{connection.name}</h2>
        <StatusBadge {...badgeOf(connection, checking)} />
      </div>
      <div className="connection__detail">
        {guide && (
          <ul className="connection__uses">
            {guide.uses.map((use) => (
              <li key={use.who}>
                <strong>{use.who}:</strong> {use.what}
              </li>
            ))}
          </ul>
        )}
        {down && connection.state === 'failed' && (
          <div className="alert">
            <Icon name="alert" />
            <p className="alert__text">{connection.reason}</p>
          </div>
        )}
        {down && connection.state === 'not_configured' && <p className="notice connection__missing">{connection.reason}</p>}
        {down && guide && connection.state === 'not_configured' && (
          <p className="connection__review">
            {guide.without && `${guide.without} `}
            Agrega <Settings names={guide.settings} /> a <code>.env</code> y reinicia la API.
          </p>
        )}
        {down && guide && connection.state === 'failed' && (
          <p className="connection__review">
            Revisa <Settings names={guide.settings} /> en <code>.env</code> y reinicia la API.
          </p>
        )}
        {!down && guide?.note && <p className="connection__review">{guide.note}</p>}
      </div>
    </li>
  )
}

/** The names as a Spanish list: «A», «A y B», «A, B y C». */
function Settings({ names }: { names: string[] }) {
  return names.map((name, index) => (
    <span key={name}>
      {index > 0 && (index === names.length - 1 ? ' y ' : ', ')}
      <code>{name}</code>
    </span>
  ))
}

function ConnectionsSkeleton() {
  return (
    <div className="card connection-list" aria-busy="true" aria-label="Probando las conexiones">
      {[0, 1].map((row) => (
        <div className="connection" key={row}>
          <div className="connection__id">
            <span className="skeleton" style={{ width: '5rem', height: '1.5rem' }} />
            <span className="skeleton" style={{ width: '7rem' }} />
          </div>
          <div className="connection__detail">
            <span className="skeleton" style={{ width: 'min(100%, 28rem)' }} />
            <span className="skeleton" style={{ width: 'min(100%, 20rem)' }} />
          </div>
        </div>
      ))}
    </div>
  )
}

function timeOf(timestamp: number): string {
  return new Date(timestamp).toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', hour12: false })
}
