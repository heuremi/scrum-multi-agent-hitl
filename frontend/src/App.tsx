import { lazy, Suspense } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router'
import ScreenError from './ui/ScreenError'

// Each screen loads on its own, so opening one does not download the others.
const StoriesPage = lazy(() => import('./stories/StoriesPage.tsx'))
const PlanningPage = lazy(() => import('./planning/PlanningPage.tsx'))
const TasksPage = lazy(() => import('./tasks/TasksPage.tsx'))
const DevelopmentPage = lazy(() => import('./tasks/DevelopmentPage.tsx'))
const SurveyPage = lazy(() => import('./survey/SurveyPage.tsx'))

export default function App() {
  const { pathname } = useLocation()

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
              {/* Test route for the survey mockup, left out of the menu on purpose. */}
              <Route path="/encuesta" element={<SurveyPage />} />
              <Route path="*" element={<Navigate to="/stories" replace />} />
            </Routes>
          </Suspense>
        </ScreenError>
      </main>
    </div>
  )
}
