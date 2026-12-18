/** Dashboard: loading, real status rendering, empty state and API error. */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import { DashboardPage } from '../pages/DashboardPage'
import { renderWithProviders } from './utils'
import { getExecutions, getHealth, getWorkflows } from '../api/workflows'
import { authSuccessRecord, healthFixture, workflowsFixture } from './fixtures'

vi.mock('../api/workflows', () => ({
  getHealth: vi.fn(),
  getWorkflows: vi.fn(),
  getExecutions: vi.fn(),
}))

const mockedHealth = vi.mocked(getHealth)
const mockedWorkflows = vi.mocked(getWorkflows)
const mockedExecutions = vi.mocked(getExecutions)

beforeEach(() => {
  vi.resetAllMocks()
})

describe('DashboardPage', () => {
  it('renders backend, model, workflows and the last execution', async () => {
    mockedHealth.mockResolvedValue(healthFixture)
    mockedWorkflows.mockResolvedValue(workflowsFixture)
    mockedExecutions.mockResolvedValue([authSuccessRecord])

    renderWithProviders(<DashboardPage />)

    expect(await screen.findByText('langgraph-101-lab')).toBeInTheDocument()
    expect(screen.getAllByText('qwen2.5:1.5b').length).toBeGreaterThan(0)
    expect(screen.getByText('Authentication Workflow')).toBeInTheDocument()
    expect(screen.getAllByText(/exec-test-auth-1/).length).toBeGreaterThan(0)
  })

  it('shows the empty state when no execution exists', async () => {
    mockedHealth.mockResolvedValue(healthFixture)
    mockedWorkflows.mockResolvedValue(workflowsFixture)
    mockedExecutions.mockResolvedValue([])

    renderWithProviders(<DashboardPage />)

    expect(await screen.findByText('لا توجد تنفيذات بعد')).toBeInTheDocument()
  })

  it('shows an error notification when the API fails', async () => {
    mockedHealth.mockRejectedValue(new Error('backend down'))
    mockedWorkflows.mockResolvedValue([])
    mockedExecutions.mockResolvedValue([])

    renderWithProviders(<DashboardPage />)

    expect(await screen.findByText('حدث خطأ ما')).toBeInTheDocument()
    expect(screen.getByText('backend down')).toBeInTheDocument()
  })
})
