import { Navigate, NavLink, Route, Routes } from 'react-router'
import PlanningPage from './pages/PlanningPage.tsx'
import StoriesPage from './pages/StoriesPage.tsx'
import TasksPage from './pages/TasksPage.tsx'

export default function App() {
  return (
    <>
      <header>
        <nav>
          <NavLink to="/stories">Historias de usuario</NavLink>
          <NavLink to="/planning">Sprint planning</NavLink>
          <NavLink to="/tasks">Desarrollo de tareas</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/stories" element={<StoriesPage />} />
          <Route path="/planning" element={<PlanningPage />} />
          <Route path="/tasks" element={<TasksPage />} />
          <Route path="*" element={<Navigate to="/stories" replace />} />
        </Routes>
      </main>
    </>
  )
}
