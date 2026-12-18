/** Question-answering lab: send a question, show the answer, handle errors. */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QuestionAnsweringLabPage } from '../pages/QuestionAnsweringLabPage'
import { renderWithProviders } from './utils'
import { executeWorkflow, getOllamaStatus } from '../api/workflows'
import { healthFixture, qaRecord } from './fixtures'

vi.mock('../api/workflows', () => ({
  executeWorkflow: vi.fn(),
  getOllamaStatus: vi.fn(),
}))

const mockedExecute = vi.mocked(executeWorkflow)
const mockedOllama = vi.mocked(getOllamaStatus)

beforeEach(() => {
  vi.resetAllMocks()
  mockedOllama.mockResolvedValue(healthFixture.ollama)
})

async function ask(question: string) {
  const user = userEvent.setup()
  renderWithProviders(<QuestionAnsweringLabPage />)
  await user.type(screen.getByLabelText('اسأل عن LangGraph…'), question)
  await user.click(screen.getByRole('button', { name: /إرسال/ }))
}

describe('QuestionAnsweringLabPage', () => {
  it('shows the model status and the empty state', async () => {
    renderWithProviders(<QuestionAnsweringLabPage />)
    expect((await screen.findAllByText(/qwen2.5:1.5b/)).length).toBeGreaterThan(0)
    expect(screen.getByText('ابدأ المحادثة بسؤال عن LangGraph.')).toBeInTheDocument()
  })

  it('sends the question and renders the answer with workflow metadata', async () => {
    mockedExecute.mockResolvedValue(qaRecord)

    await ask('What is state?')

    expect(await screen.findByText(/الحالة هي الذاكرة المشتركة/)).toBeInTheDocument()
    expect(screen.getByText(/بديل حتمي بدون نموذج/)).toBeInTheDocument()
    expect(mockedExecute).toHaveBeenCalledWith('question_answering', {
      question: 'What is state?',
    })
  })

  it('renders an API error and keeps the conversation usable', async () => {
    mockedExecute.mockRejectedValue(new Error('Ollama down'))

    await ask('What is state?')

    expect(await screen.findByText('Ollama down')).toBeInTheDocument()
    expect(screen.getByLabelText('اسأل عن LangGraph…')).toBeEnabled()
  })
})
