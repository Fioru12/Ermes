import { describe, it, expect } from 'vitest'
import { highlightedItems, words } from '../pdfHighlight'

describe('evidenziazione del passaggio nel PDF (C-06)', () => {
  const page = [
    'Regolamento interno',
    'Art. 4 - Orari. Gli uffici sono aperti dal lunedì',
    'al venerdì dalle 8 alle 17. Il sabato gli uffici',
    'restano chiusi, salvo comunica-',
    'zione del direttore.',
    'Art. 5 - Ferie. Le ferie si chiedono con dieci giorni di anticipo.',
  ]

  it('ignores case, accents, punctuation and end-of-line hyphenation', () => {
    expect(words('Comunica-\nzione: LUNEDÌ!')).toEqual(['comunicazione', 'lunedi'])
  })

  it('marks exactly the lines the cited passage spans', () => {
    const excerpt = 'Gli uffici sono aperti dal lunedì al venerdì dalle 8 alle 17. Il sabato gli uffici restano chiusi'
    expect([...highlightedItems(page, excerpt)].sort()).toEqual([1, 2, 3])
  })

  it('still finds a passage whose beginning was cut or changed', () => {
    const excerpt = '…Ferie. Le ferie si chiedono con dieci giorni di anticipo.'
    expect([...highlightedItems(page, excerpt)]).toEqual([5])
  })

  it('marks nothing rather than the wrong place when the text is not on the page', () => {
    expect(highlightedItems(page, 'Il parcheggio aziendale è riservato ai dipendenti').size).toBe(0)
    expect(highlightedItems([], 'Gli uffici sono aperti').size).toBe(0)
  })
})
