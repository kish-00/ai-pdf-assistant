import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { uploadDocument, validatePdfFile } from './api.js'

const PDF_HEADER = new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d]) // "%PDF-"

function createFile(name, bytes, type = 'application/pdf') {
  return new File([bytes], name, { type })
}

describe('validatePdfFile', () => {
  it('accepts a PDF filename and %PDF- header', async () => {
    await expect(
      validatePdfFile(createFile('document.pdf', PDF_HEADER))
    ).resolves.toBe(true)
  })

  it('rejects a non-PDF extension', async () => {
    await expect(
      validatePdfFile(createFile('notes.txt', PDF_HEADER, 'text/plain'))
    ).rejects.toThrow('Not a valid PDF')
  })

  it('rejects a PDF extension with non-PDF content', async () => {
    await expect(
      validatePdfFile(createFile('disguised.pdf', new Uint8Array([0x50, 0x4b, 0x03, 0x04])))
    ).rejects.toThrow('Not a valid PDF')
  })

  it('rejects a file shorter than the PDF header', async () => {
    await expect(
      validatePdfFile(createFile('tiny.pdf', new Uint8Array([0x25, 0x50, 0x44])))
    ).rejects.toThrow('Not a valid PDF')
  })
})

describe('uploadDocument', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('does not send an invalid PDF to the network', async () => {
    await expect(
      uploadDocument(createFile('disguised.pdf', new Uint8Array([0x50, 0x4b, 0x03, 0x04])))
    ).rejects.toThrow('Not a valid PDF')

    expect(fetch).not.toHaveBeenCalled()
  })

  it('does not send a non-PDF filename to the network', async () => {
    await expect(
      uploadDocument(createFile('notes.txt', PDF_HEADER, 'text/plain'))
    ).rejects.toThrow('Not a valid PDF')

    expect(fetch).not.toHaveBeenCalled()
  })

  it('sends a valid PDF and returns the parsed response', async () => {
    fetch.mockResolvedValue({
      ok: true,
      json: async () => ({ doc_id: 'doc-1', status: 'indexed' }),
    })

    await expect(uploadDocument(createFile('document.pdf', PDF_HEADER))).resolves.toEqual({
      doc_id: 'doc-1',
      status: 'indexed',
    })

    expect(fetch).toHaveBeenCalledTimes(1)
  })

  it('surfaces backend error detail from FastAPI responses', async () => {
    fetch.mockResolvedValue({
      ok: false,
      status: 400,
      statusText: 'Bad Request',
      json: async () => ({ detail: 'Only PDF files are accepted' }),
    })

    await expect(
      uploadDocument(createFile('document.pdf', PDF_HEADER))
    ).rejects.toThrow('Only PDF files are accepted')
  })
})