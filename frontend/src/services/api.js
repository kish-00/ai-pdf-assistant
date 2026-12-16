const API_BASE = import.meta.env.VITE_API_URL || '/api'

// Increase timeout for HF API calls (can be slow)
const TIMEOUT_MS = 120000 // 2 minutes

const PDF_MAGIC_BYTES = [0x25, 0x50, 0x44, 0x46, 0x2d] // "%PDF-"

function isPdfFilename(filename) {
  return typeof filename === 'string' && filename.toLowerCase().endsWith('.pdf')
}

function readHeaderBytes(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(new Uint8Array(reader.result))
    reader.onerror = () => reject(reader.error || new Error('Could not read PDF header'))
    reader.readAsArrayBuffer(file.slice(0, PDF_MAGIC_BYTES.length))
  })
}

async function startsWithPdfMagicBytes(file) {
  const header = await readHeaderBytes(file)
  return PDF_MAGIC_BYTES.every((byte, index) => header[index] === byte)
}

export async function validatePdfFile(file) {
  if (!file || !isPdfFilename(file.name)) {
    throw new Error('Not a valid PDF')
  }

  try {
    if (!(await startsWithPdfMagicBytes(file))) {
      throw new Error('Not a valid PDF')
    }
  } catch (err) {
    if (err.message === 'Not a valid PDF') {
      throw err
    }
    throw new Error('Not a valid PDF')
  }

  return true
}

async function handleResponse(response) {
  if (!response.ok) {
    const error = new Error(`API error: ${response.status} ${response.statusText}`)
    error.status = response.status

    try {
      const payload = await response.json()
      if (typeof payload?.detail === 'string' && payload.detail) {
        error.message = payload.detail
      }
    } catch {
      // Preserve the status-based message when the response is not JSON.
    }

    throw error
  }
  return response.json()
}

export async function uploadDocument(file) {
  await validatePdfFile(file)

  const formData = new FormData()
  formData.append('file', file)

  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), TIMEOUT_MS)

  try {
    const response = await fetch(`${API_BASE}/pdf/upload`, {
      method: 'POST',
      body: formData,
      signal: controller.signal,
    })
    clearTimeout(timeout)
    return handleResponse(response)
  } catch (err) {
    clearTimeout(timeout)
    if (err.name === 'AbortError') {
      throw new Error('Upload timed out. Please try again with a smaller file.')
    }
    throw err
  }
}

export async function askQuestion(docId, question) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), TIMEOUT_MS)

  try {
    const response = await fetch(`${API_BASE}/chat/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc_id: docId, question }),
      signal: controller.signal,
    })
    clearTimeout(timeout)
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Query failed' }))
      throw new Error(error.detail || 'Query failed')
    }
    return response.json()
  } catch (err) {
    clearTimeout(timeout)
    if (err.name === 'AbortError') {
      throw new Error('Request timed out. The AI is taking too long. Please try a simpler question.')
    }
    throw err
  }
}

export async function summarizeDocument(docId) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), TIMEOUT_MS)

  try {
    const response = await fetch(`${API_BASE}/chat/summarize/${docId}`, {
      method: 'POST',
      signal: controller.signal,
    })
    clearTimeout(timeout)
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Summarization failed' }))
      throw new Error(error.detail || 'Summarization failed')
    }
    return response.json()
  } catch (err) {
    clearTimeout(timeout)
    if (err.name === 'AbortError') {
      throw new Error('Summary generation timed out. Please try again.')
    }
    throw err
  }
}

export async function getDocuments() {
  const response = await fetch(`${API_BASE}/pdf/documents`)
  return handleResponse(response)
}

export async function deleteDocument(docId) {
  const response = await fetch(`${API_BASE}/pdf/${docId}`, {
    method: 'DELETE',
  })
  if (!response.ok) throw new Error('Failed to delete document')
  return response.json()
}

export async function healthCheck() {
  const response = await fetch(`${API_BASE}/health`)
  return response.json()
}
