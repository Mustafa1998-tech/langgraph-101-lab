/**
 * TypeScript mirrors of the Pydantic models exposed by FastAPI.
 * Kept in one file so every screen shares the same contracts.
 */

export type Lang = 'ar' | 'en'

export interface OllamaStatus {
  reachable: boolean
  model: string
  model_installed: boolean
  installed_models: string[]
  detail: string
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  app: string
  ollama: OllamaStatus
}

export interface WorkflowSummary {
  id: string
  name: string
  description: string
}

export type NodeKind = 'start' | 'node' | 'end'

export interface GraphNode {
  id: string
  label: string
  kind: NodeKind
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  conditional: boolean
  label: string | null
}

export interface WorkflowGraph {
  workflow_id: string
  name: string
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface ExecutionStep {
  index: number
  node: string
  update: Record<string, unknown>
  elapsed_ms: number
}

export interface ExecutionRecord {
  execution_id: string
  workflow_id: string
  workflow_name: string
  status: 'success' | 'error'
  started_at: string
  finished_at: string
  duration_ms: number
  input: Record<string, unknown>
  steps: ExecutionStep[]
  node_order: string[]
  final_state: Record<string, unknown>
  error: string | null
}

export interface LoginResponse {
  authenticated: boolean
  username: string
  outcome: string
  message: string
}

// SSE payloads from POST /api/workflows/{id}/stream
export interface StreamStartEvent {
  execution_id: string
  workflow_id: string
  workflow_name: string
  input: Record<string, unknown>
}

export interface StreamNodeEvent {
  index: number
  node: string
  update: Record<string, unknown>
  elapsed_ms: number
}

export interface StreamFinalEvent {
  execution_id: string
  status: 'success' | 'error'
  duration_ms: number
  node_order: string[]
  final_state: Record<string, unknown>
  error: string | null
}
