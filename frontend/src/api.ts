export interface AnalysisResponse {
  image_id: string | null
  predicted_class: string
  confidence: number
  shelf_life_days: number
  advice: string
}

export type ApiErrorKind = 'unsupported_type' | 'analysis_failed' | 'unreachable'

export class ApiError extends Error {
  kind: ApiErrorKind
  status?: number

  constructor(kind: ApiErrorKind, message: string, status?: number) {
    super(message)
    this.kind = kind
    this.status = status
  }
}

// Empty means same origin (Vercel, or the Vite dev proxy). Set VITE_API_BASE_URL
// when the API is hosted on a different domain.
const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

// Vercel rejects request bodies over 4.5 MB, so larger photos are re-encoded
// in the browser first. The model sees 128x128 pixels, so nothing is lost.
const MAX_UPLOAD_BYTES = 4 * 1024 * 1024
const MAX_DIMENSION = 1600

async function shrinkIfNeeded(file: File): Promise<File> {
  if (file.size <= MAX_UPLOAD_BYTES) return file

  const bitmap = await createImageBitmap(file)
  const scale = Math.min(1, MAX_DIMENSION / Math.max(bitmap.width, bitmap.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(bitmap.width * scale)
  canvas.height = Math.round(bitmap.height * scale)
  canvas.getContext('2d')?.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close()

  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, 'image/jpeg', 0.9),
  )
  if (!blob) return file
  return new File([blob], file.name.replace(/\.[^.]+$/, '') + '.jpg', {
    type: 'image/jpeg',
  })
}

async function readErrorDetail(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: string }
    return body.detail ?? `HTTP ${response.status}`
  } catch {
    return `HTTP ${response.status}`
  }
}

export async function predictImage(file: File): Promise<AnalysisResponse> {
  let upload = file
  try {
    upload = await shrinkIfNeeded(file)
  } catch {
    // Browser couldn't decode it; send the original and let the API decide.
  }

  const form = new FormData()
  form.append('image', upload)

  let response: Response
  try {
    response = await fetch(`${API_BASE}/api/predict`, { method: 'POST', body: form })
  } catch {
    throw new ApiError('unreachable', 'Could not reach the grading service')
  }

  if (!response.ok) {
    if (response.status === 415) {
      throw new ApiError('unsupported_type', 'Unsupported file type', 415)
    }
    if (response.status === 413) {
      throw new ApiError('analysis_failed', 'Image is too large to upload', 413)
    }
    if (response.status === 422) {
      throw new ApiError('analysis_failed', "Couldn't analyze this image", 422)
    }
    throw new ApiError('unreachable', await readErrorDetail(response), response.status)
  }

  return (await response.json()) as AnalysisResponse
}
