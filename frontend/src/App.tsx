import { Navigate, NavLink, Route, Routes } from 'react-router'
import PlanningPage from './planning/PlanningPage.tsx'
import StoriesPage from './stories/StoriesPage.tsx'
import DevelopmentPage from './tasks/DevelopmentPage.tsx'
import TasksPage from './tasks/TasksPage.tsx'

export default function App() {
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
        <Routes>
          <Route path="/stories" element={<StoriesPage />} />
          <Route path="/planning" element={<PlanningPage />} />
          <Route path="/tasks" element={<TasksPage />} />
          <Route path="/tasks/:key" element={<DevelopmentPage />} />
          <Route path="*" element={<Navigate to="/stories" replace />} />
        </Routes>
      </main>
    </div>
  )
}
