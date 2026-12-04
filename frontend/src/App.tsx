import { lazy, Suspense } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router'
import { menuNote } from './connections/model/connections'
import { useConnections } from './connections/queries'
import ScreenError from './ui/ScreenError'

// Each screen loads on its own, so opening one does not download the others.
const StoriesPage = lazy(() => import('./stories/StoriesPage.tsx'))
const PlanningPage = lazy(() => import('./planning/PlanningPage.tsx'))
const TasksPage = lazy(() => import('./tasks/TasksPage.tsx'))
const DevelopmentPage = lazy(() => import('./tasks/DevelopmentPage.tsx'))
const ConnectionsPage = lazy(() => import('./connections/ConnectionsPage.tsx'))

export default function App() {
  const { pathname } = useLocation()
  // Asked here, once, when the app opens: the menu warns from any screen.
  const note = menuNote(useConnections().data)

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="sidebar__inner">
          <p className="brand">
            Scrum multi-agent
            <span className="brand__note">Humano en el ciclo</span>
          </p>
          <nav className="nav" aria-label="Flujos">
            <NavLink className="nav__link" to="/stories">
              Historias de usuario
            </NavLink>
            <NavLink className="nav__link" to="/planning">
              Sprint planning
            </NavLink>
            <NavLink className="nav__link" to="/tasks">
              Desarrollo de tareas
            </NavLink>
          </nav>
          <nav className="nav nav--system" aria-label="Sistema">
            <NavLink className={note?.failed ? 'nav__link nav__link--alert' : 'nav__link'} to="/connections">
              Conexiones
              {note && <span className="nav__note"> {note.text}</span>}
            </NavLink>
          </nav>
        </div>
      </aside>
      <main className="content">
        <ScreenError key={pathname}>
          <Suspense
            fallback={
              <div className="page" aria-busy="true">
                <p className="visually-hidden" role="status">
                  Cargando la pantalla…
                </p>
              </div>
            }
          >
            <Routes>
              <Route path="/stories" element={<StoriesPage />} />
              <Route path="/planning" element={<PlanningPage />} />
              <Route path="/tasks" element={<TasksPage />} />
              <Route path="/tasks/:key" element={<DevelopmentPage />} />
              <Route path="/connections" element={<ConnectionsPage />} />
              <Route path="*" element={<Navigate to="/stories" replace />} />
            </Routes>
          </Suspense>
        </ScreenError>
      </main>
    </div>
  )
}
