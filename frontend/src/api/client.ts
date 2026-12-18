/**
 * Single axios instance for the FastAPI backend.
 * Base URL comes from VITE_API_BASE_URL (see .env.example).
 */

import axios from 'axios'

export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120_000,
})

export class ApiError extends Error {
  status?: number
  detail?: unknown

  constructor(message: string, status?: number, detail?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

/** Turn FastAPI validation details into one readable line. */
function detailToMessage(detail: unknown): string | null {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) =>
        item && typeof item === 'object' && 'msg' in item
          ? `${(item as { msg: unknown }).msg}`
          : null,
      )
      .filter((part): part is string => Boolean(part))
    return parts.length ? parts.join('; ') : null
  }
  return null
}

/** Normalise any axios/fetch failure into an ApiError the UI can render. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error

  if (axios.isAxiosError(error)) {
    const status = error.response?.status
    const detail = error.response?.data
    const serverMessage =
      detail && typeof detail === 'object' && 'detail' in detail
        ? detailToMessage((detail as { detail: unknown }).detail)
        : null
    if (serverMessage) return new ApiError(serverMessage, status, detail)
    if (status) return new ApiError(`HTTP ${status}`, status, detail)
    return new ApiError(
      'Cannot reach the backend. Is FastAPI running on ' + API_BASE_URL + '?',
    )
  }

  if (error instanceof Error) return new ApiError(error.message)
  return new ApiError('Unknown error')
}
