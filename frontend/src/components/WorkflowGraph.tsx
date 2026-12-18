/**
 * React Flow rendering of a real LangGraph graph.
 *
 * `layoutGraph` is a pure function (unit tested): it places nodes on a BFS
 * depth grid and maps execution statuses to node data, so visual state always
 * comes from the backend trace, never from a decorative animation.
 */

import {
  Background,
  Controls,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type NodeTypes,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { WorkflowGraph } from '../api/types'
import { WorkflowNode, type NodeStatus, type WorkflowFlowNode } from './WorkflowNode'

const nodeTypes: NodeTypes = { workflow: WorkflowNode }

export interface LaidOutGraph {
  nodes: WorkflowFlowNode[]
  edges: Edge[]
}

/**
 * @param statuses  node id -> live status from the execution trace
 * @param executed  "source->target" pairs already executed, to highlight the real path
 */
export function layoutGraph(
  graph: WorkflowGraph,
  statuses: Record<string, NodeStatus> = {},
  executed: Set<string> = new Set(),
): LaidOutGraph {
  const outgoing = new Map<string, string[]>()
  for (const edge of graph.edges) {
    outgoing.set(edge.source, [...(outgoing.get(edge.source) ?? []), edge.target])
  }

  const depth = new Map<string, number>()
  const start = graph.nodes.find((node) => node.kind === 'start')?.id ?? graph.nodes[0]?.id
  if (start) {
    depth.set(start, 0)
    const queue = [start]
    while (queue.length > 0) {
      const current = queue.shift() as string
      for (const next of outgoing.get(current) ?? []) {
        if (!depth.has(next)) {
          depth.set(next, (depth.get(current) ?? 0) + 1)
          queue.push(next)
        }
      }
    }
  }

  const rows = new Map<number, number>()
  const nodes: WorkflowFlowNode[] = graph.nodes.map((node) => {
    const level = depth.get(node.id) ?? 0
    const row = rows.get(level) ?? 0
    rows.set(level, row + 1)
    return {
      id: node.id,
      type: 'workflow',
      position: { x: level * 250, y: row * 120 },
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      data: {
        label: node.label,
        kind: node.kind,
        status: statuses[node.id] ?? 'pending',
      },
    }
  })

  const edges: Edge[] = graph.edges.map((edge) => {
    const wasExecuted = executed.has(`${edge.source}->${edge.target}`)
    return {
      id: edge.id,
      source: edge.source,
      target: edge.target,
      type: 'smoothstep',
      label: edge.label ?? undefined,
      animated: wasExecuted,
      markerEnd: { type: MarkerType.ArrowClosed },
      style: {
        strokeDasharray: edge.conditional ? '6 4' : undefined,
        stroke: wasExecuted ? '#0f62fe' : undefined,
        strokeWidth: wasExecuted ? 2 : 1,
      },
      labelStyle: { fill: 'var(--cds-text-secondary)', fontSize: 11 },
    }
  })

  return { nodes, edges }
}

export function WorkflowGraphView({
  graph,
  statuses,
  executed,
}: {
  graph: WorkflowGraph
  statuses: Record<string, NodeStatus>
  executed: Set<string>
}) {
  const { nodes, edges } = layoutGraph(graph, statuses, executed)
  return (
    <div className="workflow-canvas" data-testid="workflow-canvas">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
      >
        <Background gap={16} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
