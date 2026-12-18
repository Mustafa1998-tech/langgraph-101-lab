/** Custom React Flow node: one LangGraph node with its live execution status. */

import type { Node, NodeProps } from '@xyflow/react'
import type { NodeKind } from '../api/types'

export type NodeStatus = 'pending' | 'active' | 'completed' | 'error'

export interface WorkflowNodeData extends Record<string, unknown> {
  label: string
  kind: NodeKind
  status: NodeStatus
}

export type WorkflowFlowNode = Node<WorkflowNodeData, 'workflow'>

const STATUS_SYMBOL: Record<NodeStatus, string> = {
  pending: '○',
  active: '▶',
  completed: '✓',
  error: '✕',
}

export function WorkflowNode({ data }: NodeProps<WorkflowFlowNode>) {
  const { label, kind, status } = data
  return (
    <div
      className={`workflow-node workflow-node--${status} workflow-node--kind-${kind}`}
      data-testid={`wf-node-${label}`}
      data-status={status}
    >
      <span className="workflow-node__kind">{kind === 'node' ? 'NODE' : kind.toUpperCase()}</span>
      <span className="workflow-node__label">{label}</span>
      <span className="workflow-node__status" aria-label={`status: ${status}`}>
        {STATUS_SYMBOL[status]} {status}
      </span>
    </div>
  )
}
