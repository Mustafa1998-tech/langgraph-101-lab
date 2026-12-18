/** Authentication lab: submits the form, renders the graph result and errors. */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AuthenticationLabPage } from '../pages/AuthenticationLabPage'
import { renderWithProviders } from './utils'
import { executeWorkflow } from '../api/workflows'
import { ApiError } from '../api/client'
import { authRejectedRecord, authSuccessRecord } from './fixtures'

vi.mock('../api/workflows', () => ({
  executeWorkflow: vi.fn(),
}))

const mockedExecute = vi.mocked(executeWorkflow)

beforeEach(() => {
  vi.resetAllMocks()
})

async function fillAndSubmit() {
  const user = userEvent.setup()
  renderWithProviders(<AuthenticationLabPage />)
  await user.type(screen.getByLabelText('اسم المستخدم'), 'alice')
  await user.type(screen.getByLabelText('كلمة المرور'), 'lab-pass-alice')
  await user.click(screen.getByRole('button', { name: 'تسجيل الدخول عبر الرسم البياني' }))
  return user
}

describe('AuthenticationLabPage', () => {
  it('renders the success message and never shows the password', async () => {
    mockedExecute.mockResolvedValue(authSuccessRecord)

    await fillAndSubmit()

    expect(
      await screen.findByText('مرحباً Alice، تم تسجيل الدخول بنجاح.'),
    ).toBeInTheDocument()
    expect(mockedExecute).toHaveBeenCalledWith('authentication', {
      username: 'alice',
      password: 'lab-pass-alice',
    })
    expect(document.body.textContent).not.toContain('lab-pass-alice')
  })

  it('shows the executed nodes in the second tab', async () => {
    mockedExecute.mockResolvedValue(authSuccessRecord)

    const user = await fillAndSubmit()
    await user.click(await screen.findByRole('tab', { name: 'العقد المنفَّذة' }))

    expect(await screen.findByText(/check_credentials/)).toBeInTheDocument()
  })

  it('renders the rejection message for bad credentials', async () => {
    mockedExecute.mockResolvedValue(authRejectedRecord)

    await fillAndSubmit()

    expect(
      await screen.findByText('اسم المستخدم أو كلمة المرور غير صحيحة.'),
    ).toBeInTheDocument()
  })

  it('renders API errors', async () => {
    mockedExecute.mockRejectedValue(new ApiError('Cannot reach the backend'))

    await fillAndSubmit()

    expect(await screen.findByText('Cannot reach the backend')).toBeInTheDocument()
  })
})
