/**
 * D. Workflow Visualizer: the real LangGraph graph plus the live SSE trace.
 *
 * Node states come only from backend events:
 *   start  -> reset
 *   node   -> previous active becomes completed, current becomes active
 *   final  -> last active becomes completed (or error), final state shown
 */

import { useEffect, useRef, useState } from 'react'
import {
  Button,
  Column,
  Dropdown,
  Grid,
  InlineLoading,
  InlineNotification,
  PasswordInput,
  Tag,
  TextArea,
  TextInput,
  Tile,
} from '@carbon/react'
import { Play, Stop } from '@carbon/icons-react'
import { getWorkflowGraph, getWorkflows, streamWorkflow } from '../api/workflows'
import { toApiError } from '../api/client'
import type { StreamNodeEvent, WorkflowGraph, WorkflowSummary } from '../api/types'
import { JsonViewer, PageHeading } from '../components/Feedback'
import { WorkflowGraphView } from '../components/WorkflowGraph'
import type { NodeStatus } from '../components/WorkflowNode'
import { useLanguage } from '../i18n/LanguageContext'

export function WorkflowVisualizerPage() {
  const { t } = useLanguage()
  const [workflows, setWorkflows] = useState<WorkflowSummary[]>([])
  const [workflowId, setWorkflowId] = useState('authentication')
  const [graph, setGraph] = useState<WorkflowGraph | null>(null)
  const [graphError, setGraphError] = useState<string | null>(null)

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [question, setQuestion] = useState('')

  const [statuses, setStatuses] = useState<Record<string, NodeStatus>>({})
  const [executed, setExecuted] = useState<Set<string>>(new Set())
  const [steps, setSteps] = useState<StreamNodeEvent[]>([])
  const [finalState, setFinalState] = useState<Record<string, unknown> | null>(null)
  const [executionId, setExecutionId] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)

  const abortRef = useRef<AbortController | null>(null)

  useEffect(() => {
    getWorkflows()
      .then(setWorkflows)
      .catch(() => setWorkflows([]))
  }, [])

  useEffect(() => {
    let cancelled = false
    setGraph(null)
    setGraphError(null)
    getWorkflowGraph(workflowId)
      .then((data) => {
        if (!cancelled) setGraph(data)
      })
      .catch((cause: unknown) => {
        if (!cancelled) setGraphError(toApiError(cause).message)
      })
    // Reset run state when switching workflows.
    setStatuses({})
    setExecuted(new Set())
    setSteps([])
    setFinalState(null)
    setExecutionId(null)
    setRunError(null)
    return () => {
      cancelled = true
    }
  }, [workflowId])

  useEffect(() => () => abortRef.current?.abort(), [])

  const resetRun = () => {
    setStatuses({})
    setExecuted(new Set())
    setSteps([])
    setFinalState(null)
    setExecutionId(null)
    setRunError(null)
  }

  const run = async () => {
    resetRun()
    setRunning(true)
    const controller = new AbortController()
    abortRef.current = controller
    let previous: string | null = null

    const payload =
      workflowId === 'authentication'
        ? { username, password }
        : { question }

    try {
      await streamWorkflow(
        workflowId,
        payload,
        {
          onStart: (event) => setExecutionId(event.execution_id),
          onNode: (event) => {
            setSteps((current) => [...current, event])
            // Capture before the state updater runs: `previous` is reassigned
            // synchronously below, and updaters execute later.
            const previousNode = previous
            setStatuses((current) => {
              const next = { ...current }
              if (previousNode) next[previousNode] = 'completed'
              next[event.node] = 'active'
              return next
            })
            if (previousNode) {
              const pair = `${previousNode}->${event.node}`
              setExecuted((current) => new Set(current).add(pair))
            }
            previous = event.node
          },
          onFinal: (event) => {
            setFinalState(event.final_state)
            const lastNode = previous
            setStatuses((current) => {
              const next = { ...current }
              if (lastNode) {
                next[lastNode] = event.status === 'success' ? 'completed' : 'error'
              }
              return next
            })
          },
          onError: (message) => setRunError(message),
        },
        controller.signal,
      )
    } catch (cause) {
      if (!controller.signal.aborted) setRunError(toApiError(cause).message)
    } finally {
      setRunning(false)
      abortRef.current = null
    }
  }

  const cancel = () => {
    abortRef.current?.abort()
    setRunning(false)
  }

  return (
    <section>
      <PageHeading title={t('viz.title')} subtitle={t('viz.subtitle')} />

      <Grid condensed>
        <Column sm={4} md={8} lg={10}>
          {graphError ? (
            <InlineNotification kind="error" lowContrast title={t('common.error')} subtitle={graphError} hideCloseButton />
          ) : null}
          {graph ? (
            <WorkflowGraphView graph={graph} statuses={statuses} executed={executed} />
          ) : (
            <Tile className="empty-tile">
              {graphError ? t('common.error') : t('viz.noGraph')}
              {!graphError ? <InlineLoading description={t('common.loading')} /> : null}
            </Tile>
          )}
        </Column>

        <Column sm={4} md={8} lg={6}>
          <Tile className="panel">
            <Dropdown
              id="workflow-select"
              titleText={t('viz.workflow')}
              label={t('viz.workflow')}
              items={workflows}
              itemToString={(item) => (item ? item.name : '')}
              selectedItem={workflows.find((workflow) => workflow.id === workflowId) ?? null}
              onChange={({ selectedItem }) => {
                if (selectedItem) setWorkflowId(selectedItem.id)
              }}
            />

            <div className="panel__form">
              {workflowId === 'authentication' ? (
                <>
                  <TextInput
                    id="viz-username"
                    labelText={t('viz.username')}
                    value={username}
                    onChange={(event) => setUsername(event.target.value)}
                  />
                  <PasswordInput
                    id="viz-password"
                    labelText={t('viz.password')}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                  />
                </>
              ) : (
                <TextArea
                  id="viz-question"
                  labelText={t('viz.question')}
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  rows={2}
                />
              )}

              <div className="button-row">
                <Button renderIcon={Play} onClick={run} disabled={running}>
                  {running ? t('common.running') : t('common.run')}
                </Button>
                {running ? (
                  <Button kind="danger--ghost" renderIcon={Stop} onClick={cancel}>
                    {t('common.cancel')}
                  </Button>
                ) : null}
              </div>
            </div>

            {executionId ? (
              <p className="meta-line" dir="ltr">
                {t('viz.executionId')}: {executionId}
              </p>
            ) : null}

            {runError ? (
              <InlineNotification
                kind="error"
                lowContrast
                title={t('common.error')}
                subtitle={runError}
                onClose={() => setRunError(null)}
              />
            ) : null}

            <h2 className="panel__title">{t('viz.trace')}</h2>
            {steps.length === 0 ? (
              <p className="meta-line">{t('viz.idle')}</p>
            ) : (
              <ol className="trace-list">
                {steps.map((step) => (
                  <li key={`${step.index}-${step.node}`} className="trace-item">
                    <div className="trace-item__head">
                      <Tag type="blue">{step.node}</Tag>
                      <span className="meta-line">{step.elapsed_ms} ms</span>
                    </div>
                    <pre className="trace-item__state" dir="ltr">
                      {JSON.stringify(step.update)}
                    </pre>
                  </li>
                ))}
              </ol>
            )}

            {finalState ? (
              <>
                <h2 className="panel__title">{t('viz.finalState')}</h2>
                <JsonViewer value={finalState} />
              </>
            ) : null}
          </Tile>
        </Column>
      </Grid>
    </section>
  )
}
