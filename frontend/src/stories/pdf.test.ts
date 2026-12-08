import { expect, test } from 'vitest'
import { isPdf, toBase64 } from './pdf'

test('a PDF is told by its type or by its name, in any case', () => {
  expect(isPdf(new File([''], 'CONTEXTO.PDF'))).toBe(true)
  expect(isPdf(new File([''], 'contexto', { type: 'application/pdf' }))).toBe(true)
  expect(isPdf(new File([''], 'vision.md', { type: 'text/markdown' }))).toBe(false)
})

test('the file is read as base64 without the data URL prefix', async () => {
  expect(await toBase64(new File(['%PDF-1.4 hola'], 'a.pdf'))).toBe(btoa('%PDF-1.4 hola'))
})
