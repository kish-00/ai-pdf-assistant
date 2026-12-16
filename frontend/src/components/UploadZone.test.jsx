import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'

import { UploadZone } from './UploadZone.jsx'

const PDF_HEADER = new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d]) // "%PDF-"

function createFile(name, bytes, type = 'application/pdf') {
  return new File([bytes], name, { type })
}

function fileInput(container) {
  return container.querySelector('input[type="file"]')
}

describe('UploadZone', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows Not a valid PDF when a PDF-named file has the wrong content', async () => {
    const onUploadComplete = vi.fn()
    const { container } = render(<UploadZone onUploadComplete={onUploadComplete} />)

    fireEvent.change(fileInput(container), {
      target: {
        files: [createFile('disguised.pdf', new Uint8Array([0x50, 0x4b, 0x03, 0x04]))],
      },
    })

    expect(await screen.findByText('Not a valid PDF')).toBeInTheDocument()
    expect(onUploadComplete).not.toHaveBeenCalled()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('shows Not a valid PDF when dropzone rejects a non-PDF file', async () => {
    const onUploadComplete = vi.fn()
    const { container } = render(<UploadZone onUploadComplete={onUploadComplete} />)

    fireEvent.change(fileInput(container), {
      target: {
        files: [createFile('notes.txt', PDF_HEADER, 'text/plain')],
      },
    })

    expect(await screen.findByText('Not a valid PDF')).toBeInTheDocument()
    expect(onUploadComplete).not.toHaveBeenCalled()
    expect(fetch).not.toHaveBeenCalled()
  })
})