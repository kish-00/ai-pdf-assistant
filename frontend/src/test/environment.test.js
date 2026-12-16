import { describe, expect, it } from 'vitest'

describe('frontend test harness', () => {
  it('provides a DOM environment and Testing Library matchers', () => {
    document.body.innerHTML = '<p>ready</p>'

    expect(document.querySelector('p')).toBeInTheDocument()
  })
})