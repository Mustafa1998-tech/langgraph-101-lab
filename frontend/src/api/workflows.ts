/**
 * API service layer: every HTTP call the UI needs, in one place.
 * Screens never call axios/fetch directly and never talk to Ollama themselves.
 */

import { api, API_BASE_URL, ApiError, toApiError } from './client'
import type {
  ExecutionRecord,
  HealthResponse,
  OllamaStatus,
  StreamFinalEvent,
  StreamNodeEvent,
  StreamStartEvent,
  WorkflowGraph,
  WorkflowSummary,
} from './types'

export const getHealth = (): Promise<HealthResponse> =>
  api.get('/api/health').then((r) => r.data)

export const getOllamaStatus = (): Promise<OllamaStatus> =>
  api.get('/api/ollama/status').then((r) => r.data)

export const getWorkflows = (): Promise<WorkflowSummary[]> =>
  api.get('/api/workflows').then((r) => r.data)

export const getWorkflowGraph = (workflowId: string): Promise<WorkflowGraph> =>
  api.get(`/api/workflows/${workflowId}/graph`).then((r) => r.data)

export const getExecutions = (): Promise<ExecutionRecord[]> =>
  api.get('/api/executions').then((r) => r.data)

export const getExecution = (executionId: string): Promise<ExecutionRecord> =>
  api.get(`/api/executions/${executionId}`).then((r) => r.data)

export const executeWorkflow = (
  workflowId: string,
  payload: Record<string, unknown>,
): Promise<ExecutionRecord> =>
  api.post(`/api/workflows/${workflowId}/execute`, payload).then((r) => r.data)

// ---------------------------------------------------------------------------
// Server-Sent Events (POST + fetch stream; EventSource only supports GET)
// ---------------------------------------------------------------------------
export interface SseEvent {
  event: string
  data: unknown
}

/** Incremental SSE frame parser. Pure function, easy to unit test. */
export function parseSseEvents(buffer: string): { events: SseEvent[]; rest: string } {
  const events: SseEvent[] = []
  let rest = buffer
  let boundary = rest.indexOf('\n\n')

  while (boundary !== -1) {
    const frame = rest.slice(0, boundary)
    rest = rest.slice(boundary + 2)

    const lines = frame.split('\n')
    const event =
      lines.find((line) => line.startsWith('event:'))?.slice('event:'.length).trim() ??
      'message'
    const dataLines = lines
      .filter((line) => line.startsWith('data:'))
      .map((line) => line.slice('data:'.length).trim())

    if (dataLines.length > 0) {
      try {
        events.push({ event, data: JSON.parse(dataLines.join('\n')) })
      } catch {
        // Ignore malformed frames instead of killing the stream.
      }
    }
    boundary = rest.indexOf('\n\n')
  }

  return { events, rest }
}

export interface StreamHandlers {
  onStart?: (event: StreamStartEvent) => void
  onNode?: (event: StreamNodeEvent) => void
  onFinal?: (event: StreamFinalEvent) => void
  onError?: (message: string) => void
}

/** Run a workflow and consume its real SSE events as they arrive. */
export async function streamWorkflow(
  workflowId: string,
  payload: Record<string, unknown>,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}/api/workflows/${workflowId}/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(payload),
      signal,
    })
  } catch (error) {
    if (signal?.aborted) throw new ApiError('Streaming cancelled')
    throw toApiError(error)
  }

  if (!response.ok) {
    let detail: unknown
    try {
      detail = await response.json()
    } catch {
      detail = undefined
    }
    const message =
      detail && typeof detail === 'object' && 'detail' in detail
        ? typeof (detail as { detail: unknown }).detail === 'string'
          ? String((detail as { detail: unknown }).detail)
          : JSON.stringify((detail as { detail: unknown }).detail)
        : `HTTP ${response.status}`
    throw new ApiError(message, response.status, detail)
  }

  if (!response.body) {
    throw new ApiError('The browser did not expose the response stream.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parsed = parseSseEvents(buffer)
    buffer = parsed.rest

    for (const { event, data } of parsed.events) {
      if (event === 'start') handlers.onStart?.(data as StreamStartEvent)
      else if (event === 'node') handlers.onNode?.(data as StreamNodeEvent)
      else if (event === 'final') handlers.onFinal?.(data as StreamFinalEvent)
      else if (event === 'error') {
        const message =
          data && typeof data === 'object' && 'message' in data
            ? String((data as { message: unknown }).message)
            : 'Workflow error'
        handlers.onError?.(message)
      }
    }
  }
}
