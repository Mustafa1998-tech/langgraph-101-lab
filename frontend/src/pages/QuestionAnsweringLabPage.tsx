/** C. Question Answering Lab: chat with the local model through the LangGraph workflow. */

import { useEffect, useState, type FormEvent } from 'react'
import {
  Button,
  Column,
  Grid,
  InlineLoading,
  InlineNotification,
  Tag,
  TextArea,
  Tile,
} from '@carbon/react'
import { Send } from '@carbon/icons-react'
import { executeWorkflow, getOllamaStatus } from '../api/workflows'
import { toApiError } from '../api/client'
import type { ExecutionRecord, OllamaStatus } from '../api/types'
import { NodeTrace, PageHeading } from '../components/Feedback'
import { useLanguage } from '../i18n/LanguageContext'

interface ChatMessage {
  role: 'user' | 'assistant'
  text: string
  record?: ExecutionRecord
}

export function QuestionAnsweringLabPage() {
  const { t } = useLanguage()
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [ollama, setOllama] = useState<OllamaStatus | null>(null)

  useEffect(() => {
    let cancelled = false
    getOllamaStatus()
      .then((status) => {
        if (!cancelled) setOllama(status)
      })
      .catch(() => {
        if (!cancelled) setOllama(null)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    const trimmed = question.trim()
    if (!trimmed || loading) return

    setMessages((current) => [...current, { role: 'user', text: trimmed }])
    setQuestion('')
    setLoading(true)
    setError(null)

    try {
      const record = await executeWorkflow('question_answering', { question: trimmed })
      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          text: String(record.final_state.answer ?? ''),
          record,
        },
      ])
    } catch (cause) {
      setError(toApiError(cause).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <PageHeading title={t('qa.title')} subtitle={t('qa.subtitle')} />

      <Grid condensed>
        <Column sm={4} md={4} lg={12}>
          {ollama ? (
            <div className="model-status">
              <Tag type={ollama.model_installed ? 'green' : 'red'}>
                {t('qa.modelStatus')}: {ollama.model || '—'}
              </Tag>
              <span className="meta-line">{ollama.detail}</span>
            </div>
          ) : (
            <Tag type="gray">{t('qa.modelStatus')}: {t('common.unreachable')}</Tag>
          )}

          <div className="chat-log" data-testid="chat-log">
            {messages.length === 0 ? (
              <Tile className="empty-tile">{t('qa.empty')}</Tile>
            ) : (
              messages.map((message, index) => (
                <Tile
                  key={`${message.role}-${index}`}
                  className={`chat-message chat-message--${message.role}`}
                >
                  <div className="chat-message__author">
                    {message.role === 'user' ? t('qa.you') : t('qa.assistant')}
                  </div>
                  <p className="chat-message__text">{message.text}</p>

                  {message.record ? (
                    <div className="chat-message__meta">
                      <Tag type={message.record.final_state.used_llm ? 'blue' : 'cool-gray'}>
                        {t('qa.mode')}:{' '}
                        {message.record.final_state.used_llm ? t('qa.llm') : t('qa.deterministic')}
                      </Tag>
                      <Tag type="cool-gray">
                        {t('qa.attempts')}: {String(message.record.final_state.attempts ?? 1)}
                      </Tag>
                      {Array.isArray(message.record.final_state.sources) ? (
                        <span className="meta-line">
                          {t('qa.sources')}: {message.record.final_state.sources.length}
                        </span>
                      ) : null}
                      {message.record.final_state.llm_error ? (
                        <InlineNotification
                          kind="warning"
                          lowContrast
                          title={t('qa.llmError')}
                          subtitle={String(message.record.final_state.llm_error)}
                          hideCloseButton
                        />
                      ) : null}
                      <details className="steps-details">
                        <summary>{t('qa.steps')}</summary>
                        <NodeTrace nodes={message.record.node_order} />
                      </details>
                    </div>
                  ) : null}
                </Tile>
              ))
            )}
            {loading ? <InlineLoading description={t('common.running')} /> : null}
          </div>

          {error ? (
            <InlineNotification
              kind="error"
              lowContrast
              title={t('common.error')}
              subtitle={error}
              onClose={() => setError(null)}
            />
          ) : null}

          <form onSubmit={onSubmit} className="chat-form">
            <TextArea
              id="qa-question"
              labelText={t('qa.placeholder')}
              placeholder={t('qa.placeholder')}
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              rows={2}
            />
            <Button type="submit" renderIcon={Send} disabled={loading || !question.trim()}>
              {t('qa.send')}
            </Button>
          </form>
        </Column>
      </Grid>
    </section>
  )
}
