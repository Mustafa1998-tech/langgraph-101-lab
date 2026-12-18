/** Learning page: the bilingual concept accordion renders. */

import { describe, expect, it } from 'vitest'
import { screen } from '@testing-library/react'
import { LearningPage } from '../pages/LearningPage'
import { renderWithProviders } from './utils'

describe('LearningPage', () => {
  it('renders the bilingual concept sections', () => {
    renderWithProviders(<LearningPage />)
    expect(screen.getByText(/ما هو LangGraph؟/)).toBeInTheDocument()
    expect(screen.getByText(/الحافة الشرطية والتوجيه/)).toBeInTheDocument()
    expect(screen.getByText(/الدورة وشرط الإنهاء/)).toBeInTheDocument()
  })
})
