/** B. Authentication Lab: run the real graph and inspect result / nodes / state. */

import { useState, type FormEvent } from 'react'
import {
  Button,
  Column,
  Grid,
  InlineLoading,
  InlineNotification,
  PasswordInput,
  Tab,
  TabList,
  TabPanel,
  TabPanels,
  Tabs,
  Tag,
  TextInput,
} from '@carbon/react'
import { Login } from '@carbon/icons-react'
import { executeWorkflow } from '../api/workflows'
import { toApiError } from '../api/client'
import type { ExecutionRecord } from '../api/types'
import { JsonViewer, NodeTrace, PageHeading } from '../components/Feedback'
import { useLanguage } from '../i18n/LanguageContext'

export function AuthenticationLabPage() {
  const { t } = useLanguage()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [record, setRecord] = useState<ExecutionRecord | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const authenticated = record?.final_state.authenticated === true

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError(null)
    setRecord(null)
    try {
      const execution = await executeWorkflow('authentication', { username, password })
      setRecord(execution)
    } catch (cause) {
      setError(toApiError(cause).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <PageHeading title={t('auth.title')} subtitle={t('auth.subtitle')} />

      <Grid condensed>
        <Column sm={4} md={4} lg={6}>
          <form onSubmit={onSubmit} className="lab-form">
            <TextInput
              id="auth-username"
              labelText={t('auth.username')}
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
            />
            <PasswordInput
              id="auth-password"
              labelText={t('auth.password')}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
            />
            <Button type="submit" renderIcon={Login} disabled={loading}>
              {loading ? t('common.running') : t('auth.submit')}
            </Button>
            {loading ? <InlineLoading description={t('common.loading')} /> : null}
          </form>

          <InlineNotification
            kind="info"
            lowContrast
            title={t('auth.demoNote')}
            hideCloseButton
          />
        </Column>

        <Column sm={4} md={4} lg={10}>
          {error ? (
            <InlineNotification
              kind="error"
              lowContrast
              title={t('common.error')}
              subtitle={error}
              onClose={() => setError(null)}
            />
          ) : null}

          {record ? (
            <Tabs>
              <TabList aria-label="authentication result">
                <Tab>{t('auth.result')}</Tab>
                <Tab>{t('auth.nodes')}</Tab>
                <Tab>{t('auth.stateBefore')} / {t('auth.stateAfter')}</Tab>
              </TabList>
              <TabPanels>
                <TabPanel>
                  <InlineNotification
                    kind={authenticated ? 'success' : 'error'}
                    lowContrast
                    title={String(record.final_state.message ?? '')}
                    subtitle={`${t('auth.outcome')}: ${String(record.final_state.status ?? '')} · ${record.duration_ms} ms`}
                    hideCloseButton
                  />
                  <p className="meta-line" dir="ltr">
                    {t('viz.executionId')}: {record.execution_id}
                  </p>
                </TabPanel>
                <TabPanel>
                  <NodeTrace nodes={record.node_order} />
                </TabPanel>
                <TabPanel>
                  <JsonViewer label={t('auth.stateBefore')} value={record.input} />
                  <JsonViewer label={t('auth.stateAfter')} value={record.final_state} />
                  <Tag type="cool-gray">{t('exec.started')}: {new Date(record.started_at).toLocaleString()}</Tag>
                </TabPanel>
              </TabPanels>
            </Tabs>
          ) : null}
        </Column>
      </Grid>
    </section>
  )
}
