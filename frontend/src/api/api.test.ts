/** Unit tests for the API layer helpers (SSE parser and error normalisation). */

import { describe, expect, it } from 'vitest'
import { ApiError, toApiError } from './client'
import { parseSseEvents } from './workflows'

describe('parseSseEvents', () => {
  it('parses complete frames and keeps the partial tail', () => {
    const buffer =
      'event: node\ndata: {"node":"a"}\n\n' +
      'event: node\ndata: {"node":"b"}\n\n' +
      'event: fi'
    const { events, rest } = parseSseEvents(buffer)
    expect(events).toEqual([
      { event: 'node', data: { node: 'a' } },
      { event: 'node', data: { node: 'b' } },
    ])
    expect(rest).toBe('event: fi')
  })

  it('ignores malformed JSON frames instead of failing', () => {
    const { events } = parseSseEvents('event: node\ndata: {oops}\n\n')
    expect(events).toEqual([])
  })

  it('joins multi-line data fields', () => {
    const { events } = parseSseEvents('event: final\ndata: {"a": 1,\ndata: "b": 2}\n\n')
    expect(events).toEqual([{ event: 'final', data: { a: 1, b: 2 } }])
  })
})

describe('toApiError', () => {
  it('returns ApiError instances unchanged', () => {
    const original = new ApiError('already normalised')
    expect(toApiError(original)).toBe(original)
  })

  it('wraps plain errors', () => {
    const normalised = toApiError(new Error('boom'))
    expect(normalised.message).toBe('boom')
  })

  it('never throws on unknown values', () => {
    expect(toApiError('some string').message).toBe('Unknown error')
  })
})
