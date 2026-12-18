/** A. Dashboard: backend / Ollama / model / workflows / last execution. */

import { useEffect, useState } from 'react'
import {
  Button,
  Column,
  Grid,
  InlineLoading,
  Tag,
  Tile,
} from '@carbon/react'
import { Link } from 'react-router-dom'
import { getExecutions, getHealth, getWorkflows } from '../api/workflows'
import type { ExecutionRecord, HealthResponse, WorkflowSummary } from '../api/types'
import { toApiError } from '../api/client'
import { ErrorNotification, PageHeading, StatusTag } from '../components/Feedback'
import { useLanguage } from '../i18n/LanguageContext'

export function DashboardPage() {
  const { t } = useLanguage()
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [workflows, setWorkflows] = useState<WorkflowSummary[]>([])
  const [executions, setExecutions] = useState<ExecutionRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    Promise.all([getHealth(), getWorkflows(), getExecutions()])
      .then(([healthData, workflowData, executionData]) => {
        if (cancelled) return
        setHealth(healthData)
        setWorkflows(workflowData)
        setExecutions(executionData)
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

  const lastExecution = executions[0]

  return (
    <section>
      <PageHeading title={t('dashboard.title')} subtitle={t('dashboard.subtitle')} />

      {loading ? <InlineLoading description={t('common.loading')} /> : null}

      {error ? (
        <ErrorNotification
          title={t('common.error')}
          detail={error}
          onRetry={() => setReloadKey((key) => key + 1)}
          retryLabel={t('common.retry')}
        />
      ) : null}

      {!loading && !error ? (
        <Grid condensed className="card-grid">
          <Column sm={4} md={4} lg={8}>
            <Tile className="status-tile">
              <h2 className="status-tile__title">{t('dashboard.backend')}</h2>
              <StatusTag
                ok={Boolean(health)}
                labelOk={health?.app ?? t('common.reachable')}
                labelFail={t('common.unreachable')}
              />
            </Tile>
          </Column>

          <Column sm={4} md={4} lg={8}>
            <Tile className="status-tile">
              <h2 className="status-tile__title">{t('dashboard.ollama')}</h2>
              <div className="status-tile__row">
                <StatusTag
                  ok={Boolean(health?.ollama.reachable)}
                  labelOk={t('common.reachable')}
                  labelFail={t('common.unreachable')}
                />
                <Tag type={health?.ollama.model_installed ? 'green' : 'red'}>
                  {health?.ollama.model_installed ? t('common.ready') : t('common.notReady')}
                </Tag>
              </div>
              <p className="status-tile__detail">{health?.ollama.detail}</p>
              {health?.ollama.installed_models.length ? (
                <div className="status-tile__detail">
                  {t('dashboard.installedModels')}:{' '}
                  {health.ollama.installed_models.map((name) => (
                    <Tag key={name} type="cool-gray">
                      {name}
                    </Tag>
                  ))}
                </div>
              ) : null}
            </Tile>
          </Column>

          <Column sm={4} md={4} lg={8}>
            <Tile className="status-tile">
              <h2 className="status-tile__title">{t('dashboard.model')}</h2>
              <p className="status-tile__value" dir="ltr">
                {health?.ollama.model || '—'}
              </p>
            </Tile>
          </Column>

          <Column sm={4} md={4} lg={8}>
            <Tile className="status-tile">
              <h2 className="status-tile__title">{t('dashboard.workflows')}</h2>
              <p className="status-tile__value">{workflows.length}</p>
              <ul className="plain-list">
                {workflows.map((workflow) => (
                  <li key={workflow.id}>{workflow.name}</li>
                ))}
              </ul>
            </Tile>
          </Column>

          <Column sm={4} md={4} lg={8}>
            <Tile className="status-tile">
              <h2 className="status-tile__title">{t('dashboard.lastExecution')}</h2>
              {lastExecution ? (
                <>
                  <Tag type={lastExecution.status === 'success' ? 'green' : 'red'}>
                    {lastExecution.status}
                  </Tag>
                  <p className="status-tile__detail">
                    {lastExecution.workflow_name} · {lastExecution.duration_ms} ms
                  </p>
                  <p className="status-tile__detail" dir="ltr">
                    {lastExecution.execution_id}
                  </p>
                </>
              ) : (
                <p className="status-tile__detail">{t('dashboard.noExecutions')}</p>
              )}
            </Tile>
          </Column>

          <Column sm={4} md={4} lg={8}>
            <Tile className="status-tile">
              <h2 className="status-tile__title">{t('nav.learning')}</h2>
              <p className="status-tile__detail">{t('learning.intro')}</p>
              <Button as={Link} to="/learning" kind="tertiary" size="sm">
                {t('dashboard.open')}
              </Button>
            </Tile>
          </Column>
        </Grid>
      ) : null}

      <div className="quick-links">
        <Button as={Link} to="/authentication" kind="primary">
          {t('auth.title')}
        </Button>
        <Button as={Link} to="/questions" kind="tertiary">
          {t('qa.title')}
        </Button>
        <Button as={Link} to="/visualizer" kind="tertiary">
          {t('viz.title')}
        </Button>
        <Button as={Link} to="/executions" kind="tertiary">
          {t('exec.title')}
        </Button>
      </div>
    </section>
  )
}
