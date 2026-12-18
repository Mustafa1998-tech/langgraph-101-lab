/** Shared fixtures for the frontend tests (clearly synthetic data). */

import type {
  ExecutionRecord,
  HealthResponse,
  WorkflowGraph,
  WorkflowSummary,
} from '../api/types'

export const healthFixture: HealthResponse = {
  status: 'ok',
  app: 'langgraph-101-lab',
  ollama: {
    reachable: true,
    model: 'qwen2.5:1.5b',
    model_installed: true,
    installed_models: ['qwen2.5:1.5b'],
    detail: "Model 'qwen2.5:1.5b' is ready.",
  },
}

export const workflowsFixture: WorkflowSummary[] = [
  {
    id: 'authentication',
    name: 'Authentication Workflow',
    description: 'Login graph',
  },
  {
    id: 'question_answering',
    name: 'Question Answering Workflow',
    description: 'Retrieval graph',
  },
]

export const authGraphFixture: WorkflowGraph = {
  workflow_id: 'authentication',
  name: 'Authentication Workflow',
  nodes: [
    { id: 'START', label: 'START', kind: 'start' },
    { id: 'validate_input', label: 'validate_input', kind: 'node' },
    { id: 'check_credentials', label: 'check_credentials', kind: 'node' },
    { id: 'success', label: 'success', kind: 'node' },
    { id: 'error', label: 'error', kind: 'node' },
    { id: 'END', label: 'END', kind: 'end' },
  ],
  edges: [
    { id: 'e0', source: 'START', target: 'validate_input', conditional: false, label: null },
    { id: 'e1', source: 'validate_input', target: 'check_credentials', conditional: true, label: 'check_credentials' },
    { id: 'e2', source: 'check_credentials', target: 'success', conditional: true, label: 'success' },
    { id: 'e3', source: 'success', target: 'END', conditional: false, label: null },
  ],
}

export const authSuccessRecord: ExecutionRecord = {
  execution_id: 'exec-test-auth-1',
  workflow_id: 'authentication',
  workflow_name: 'Authentication Workflow',
  status: 'success',
  started_at: '2026-01-01T10:00:00Z',
  finished_at: '2026-01-01T10:00:00.100Z',
  duration_ms: 100,
  input: { username: 'alice', status: 'pending' },
  steps: [
    { index: 1, node: 'validate_input', update: { status: 'pending' }, elapsed_ms: 10 },
    { index: 2, node: 'check_credentials', update: { authenticated: true }, elapsed_ms: 60 },
    { index: 3, node: 'success', update: { authenticated: true }, elapsed_ms: 90 },
  ],
  node_order: ['validate_input', 'check_credentials', 'success'],
  final_state: {
    authenticated: true,
    status: 'authenticated',
    message: 'مرحباً Alice، تم تسجيل الدخول بنجاح.',
  },
  error: null,
}

export const authRejectedRecord: ExecutionRecord = {
  ...authSuccessRecord,
  execution_id: 'exec-test-auth-2',
  status: 'success',
  node_order: ['validate_input', 'check_credentials', 'error'],
  final_state: {
    authenticated: false,
    status: 'rejected',
    message: 'اسم المستخدم أو كلمة المرور غير صحيحة.',
  },
}

export const qaRecord: ExecutionRecord = {
  execution_id: 'exec-test-qa-1',
  workflow_id: 'question_answering',
  workflow_name: 'Question Answering Workflow',
  status: 'success',
  started_at: '2026-01-01T10:00:00Z',
  finished_at: '2026-01-01T10:00:00.200Z',
  duration_ms: 200,
  input: { question: 'What is state?' },
  steps: [
    { index: 1, node: 'validate_question', update: { is_valid: true }, elapsed_ms: 5 },
    { index: 2, node: 'retrieve_context', update: { attempts: 1 }, elapsed_ms: 50 },
    { index: 3, node: 'generate_answer', update: { used_llm: false }, elapsed_ms: 120 },
    { index: 4, node: 'assess_answer', update: { coverage: 1.0 }, elapsed_ms: 140 },
  ],
  node_order: ['validate_question', 'classify_intent', 'retrieve_context', 'generate_answer', 'assess_answer'],
  final_state: {
    answer: 'الحالة هي الذاكرة المشتركة التي تمر عبر الرسم.',
    used_llm: false,
    attempts: 1,
    sources: [{ id: 'state-overview', title: 'State in LangGraph' }],
    status: 'answered',
  },
  error: null,
}
