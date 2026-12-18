/** Workflow visualiser: pure layout mapping + live SSE-driven node states. */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { WorkflowVisualizerPage } from '../pages/WorkflowVisualizerPage'
import { renderWithProviders } from './utils'
import { getWorkflowGraph, getWorkflows, streamWorkflow } from '../api/workflows'
import { authGraphFixture, workflowsFixture } from './fixtures'
import { layoutGraph } from '../components/WorkflowGraph'

vi.mock('../api/workflows', () => ({
  getWorkflows: vi.fn(),
  getWorkflowGraph: vi.fn(),
  streamWorkflow: vi.fn(),
}))

// React Flow needs real layout measurements which jsdom does not provide;
// the mock renders the nodes (and their live status) as plain elements.
vi.mock('@xyflow/react', () => ({
  ReactFlow: ({
    nodes,
  }: {
    nodes: Array<{ id: string; data: { label: string; status: string } }>
  }) => (
    <div data-testid="rf-mock">
      {nodes.map((node) => (
        <div key={node.id} data-testid={`rf-${node.id}`} data-status={node.data.status}>
          {node.data.label}
        </div>
      ))}
    </div>
  ),
  Background: () => null,
  Controls: () => null,
  MarkerType: { ArrowClosed: 'arrowclosed' },
  Position: { Right: 'right', Left: 'left' },
}))

const mockedWorkflows = vi.mocked(getWorkflows)
const mockedGraph = vi.mocked(getWorkflowGraph)
const mockedStream = vi.mocked(streamWorkflow)

beforeEach(() => {
  vi.resetAllMocks()
  mockedWorkflows.mockResolvedValue(workflowsFixture)
  mockedGraph.mockResolvedValue(authGraphFixture)
})

describe('layoutGraph', () => {
  it('maps live statuses and highlights executed edges', () => {
    const { nodes, edges } = layoutGraph(
      authGraphFixture,
      { validate_input: 'completed' },
      new Set(['START->validate_input']),
    )

    expect(nodes.find((node) => node.id === 'validate_input')?.data.status).toBe('completed')
    expect(nodes.find((node) => node.id === 'check_credentials')?.data.status).toBe('pending')
    expect(edges.find((edge) => edge.id === 'e0')?.animated).toBe(true)
    expect(edges.find((edge) => edge.id === 'e1')?.style?.strokeDasharray).toBe('6 4')
  })

  it('places nodes on increasing columns following the graph', () => {
    const { nodes } = layoutGraph(authGraphFixture)
    const x = (id: string) => nodes.find((node) => node.id === id)!.position.x
    expect(x('START')).toBeLessThan(x('validate_input'))
    expect(x('validate_input')).toBeLessThan(x('check_credentials'))
  })
})

describe('WorkflowVisualizerPage', () => {
  it('updates node statuses from the real SSE events', async () => {
    mockedStream.mockImplementation(async (_id, _payload, handlers) => {
      handlers.onStart?.({
        execution_id: 'exec-1',
        workflow_id: 'authentication',
        workflow_name: 'Authentication Workflow',
        input: {},
      })
      handlers.onNode?.({
        index: 1,
        node: 'validate_input',
        update: { status: 'pending' },
        elapsed_ms: 1,
      })
      handlers.onNode?.({
        index: 2,
        node: 'check_credentials',
        update: { authenticated: true },
        elapsed_ms: 2,
      })
      handlers.onFinal?.({
        execution_id: 'exec-1',
        status: 'success',
        duration_ms: 3,
        node_order: ['validate_input', 'check_credentials'],
        final_state: { authenticated: true },
        error: null,
      })
    })

    const user = userEvent.setup()
    renderWithProviders(<WorkflowVisualizerPage />)

    expect(await screen.findByTestId('rf-validate_input')).toHaveAttribute(
      'data-status',
      'pending',
    )

    await user.click(screen.getByRole('button', { name: 'تشغيل سير العمل' }))

    await waitFor(() =>
      expect(screen.getByTestId('rf-check_credentials')).toHaveAttribute(
        'data-status',
        'completed',
      ),
    )
    expect(screen.getByTestId('rf-validate_input')).toHaveAttribute('data-status', 'completed')
    expect(screen.getByText(/exec-1/)).toBeInTheDocument()
  })

  it('surfaces stream errors', async () => {
    mockedStream.mockImplementation(async (_id, _payload, handlers) => {
      handlers.onError?.('stream exploded')
    })

    const user = userEvent.setup()
    renderWithProviders(<WorkflowVisualizerPage />)
    await screen.findByTestId('rf-validate_input')
    await user.click(screen.getByRole('button', { name: 'تشغيل سير العمل' }))

    expect(await screen.findByText('stream exploded')).toBeInTheDocument()
  })
})
