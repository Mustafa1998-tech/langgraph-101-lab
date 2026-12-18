/** App shell: Carbon theme + UI shell header + client-side routes. */

import { useState } from 'react'
import { Content, Theme } from '@carbon/react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { AppHeader } from './components/AppHeader'
import { DashboardPage } from './pages/DashboardPage'
import { AuthenticationLabPage } from './pages/AuthenticationLabPage'
import { QuestionAnsweringLabPage } from './pages/QuestionAnsweringLabPage'
import { WorkflowVisualizerPage } from './pages/WorkflowVisualizerPage'
import { ExecutionMonitorPage } from './pages/ExecutionMonitorPage'
import { LearningPage } from './pages/LearningPage'

type CarbonTheme = 'white' | 'g100'

export default function App() {
  const [theme, setTheme] = useState<CarbonTheme>('white')

  return (
    <Theme theme={theme}>
      <AppHeader
        theme={theme}
        onToggleTheme={() => setTheme((current) => (current === 'white' ? 'g100' : 'white'))}
      />
      <Content className="app-content">
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/authentication" element={<AuthenticationLabPage />} />
          <Route path="/questions" element={<QuestionAnsweringLabPage />} />
          <Route path="/visualizer" element={<WorkflowVisualizerPage />} />
          <Route path="/executions" element={<ExecutionMonitorPage />} />
          <Route path="/learning" element={<LearningPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Content>
    </Theme>
  )
}
