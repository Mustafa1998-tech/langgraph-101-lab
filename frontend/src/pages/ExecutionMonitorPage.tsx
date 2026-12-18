/** E. Execution Monitor: every traceable execution with per-node results. */

import { useEffect, useState } from 'react'
import {
  Button,
  InlineLoading,
  InlineNotification,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
  Tag,
  Tile,
} from '@carbon/react'
import { Renew, View } from '@carbon/icons-react'
import { getExecution, getExecutions } from '../api/workflows'
import { toApiError } from '../api/client'
import type { ExecutionRecord } from '../api/types'
import { JsonViewer, NodeTrace, PageHeading } from '../components/Feedback'
import { useLanguage } from '../i18n/LanguageContext'

export function ExecutionMonitorPage() {
  const { t } = useLanguage()
  const [executions, setExecutions] = useState<ExecutionRecord[]>([])
  const [selected, setSelected] = useState<ExecutionRecord | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    getExecutions()
      .then((data) => {
        if (!cancelled) setExecutions(data)
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(toApiError(cause).message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [reloadKey])

  const openDetails = async (executionId: string) => {
    try {
      setSelected(await getExecution(executionId))
    } catch (cause) {
      setError(toApiError(cause).message)
    }
  }

  return (
    <section>
      <PageHeading title={t('exec.title')} subtitle={t('exec.subtitle')} />

      <div className="button-row">
        <Button
          kind="ghost"
          size="sm"
          renderIcon={Renew}
          onClick={() => setReloadKey((key) => key + 1)}
        >
          {t('common.refresh')}
        </Button>
      </div>

      {loading ? <InlineLoading description={t('common.loading')} /> : null}
      {error ? (
        <InlineNotification kind="error" lowContrast title={t('common.error')} subtitle={error} onClose={() => setError(null)} />
      ) : null}

      {!loading && executions.length === 0 ? (
        <Tile className="empty-tile">{t('exec.empty')}</Tile>
      ) : null}

      {executions.length > 0 ? (
        <TableContainer title={t('exec.title')} description={t('exec.subtitle')}>
          <Table aria-label="executions" size="sm">
            <TableHead>
              <TableRow>
                <TableHeader>{t('exec.status')}</TableHeader>
                <TableHeader>{t('exec.workflow')}</TableHeader>
                <TableHeader>{t('exec.id')}</TableHeader>
                <TableHeader>{t('exec.started')}</TableHeader>
                <TableHeader>{t('exec.duration')}</TableHeader>
                <TableHeader>{t('exec.nodes')}</TableHeader>
                <TableHeader>{t('exec.details')}</TableHeader>
              </TableRow>
            </TableHead>
            <TableBody>
              {executions.map((execution) => (
                <TableRow key={execution.execution_id}>
                  <TableCell>
                    <Tag type={execution.status === 'success' ? 'green' : 'red'}>
                      {execution.status}
                    </Tag>
                  </TableCell>
                  <TableCell>{execution.workflow_name}</TableCell>
                  <TableCell>
                    <code dir="ltr">{execution.execution_id}</code>
                  </TableCell>
                  <TableCell>{new Date(execution.started_at).toLocaleString()}</TableCell>
                  <TableCell>{execution.duration_ms} ms</TableCell>
                  <TableCell>{execution.node_order.join(' → ')}</TableCell>
                  <TableCell>
                    <Button
                      kind="ghost"
                      size="sm"
                      renderIcon={View}
                      onClick={() => openDetails(execution.execution_id)}
                    >
                      {t('exec.view')}
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      ) : null}

      {selected ? (
        <Tile className="panel detail-panel">
          <div className="detail-panel__head">
            <h2 className="panel__title">
              {selected.workflow_name} · <code dir="ltr">{selected.execution_id}</code>
            </h2>
            <Button kind="ghost" size="sm" onClick={() => setSelected(null)}>
              {t('exec.close')}
            </Button>
          </div>

          <dl className="detail-grid">
            <dt>{t('exec.status')}</dt>
            <dd>
              <Tag type={selected.status === 'success' ? 'green' : 'red'}>{selected.status}</Tag>
            </dd>
            <dt>{t('exec.started')}</dt>
            <dd>{new Date(selected.started_at).toLocaleString()}</dd>
            <dt>{t('exec.duration')}</dt>
            <dd>{selected.duration_ms} ms</dd>
            <dt>{t('exec.nodes')}</dt>
            <dd>{selected.node_order.join(' → ')}</dd>
          </dl>

          {selected.error ? (
            <InlineNotification kind="error" lowContrast title={t('exec.error')} subtitle={selected.error} hideCloseButton />
          ) : null}

          <h3 className="panel__title">{t('exec.steps')}</h3>
          <Table size="sm" aria-label="steps">
            <TableHead>
              <TableRow>
                <TableHeader>#</TableHeader>
                <TableHeader>Node</TableHeader>
                <TableHeader>ms</TableHeader>
                <TableHeader>State update</TableHeader>
              </TableRow>
            </TableHead>
            <TableBody>
              {selected.steps.map((step) => (
                <TableRow key={step.index}>
                  <TableCell>{step.index}</TableCell>
                  <TableCell>{step.node}</TableCell>
                  <TableCell>{step.elapsed_ms}</TableCell>
                  <TableCell>
                    <code dir="ltr">{JSON.stringify(step.update)}</code>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          <NodeTrace nodes={selected.node_order} />
          <JsonViewer label={t('exec.finalState')} value={selected.final_state} />
        </Tile>
      ) : null}
    </section>
  )
}
