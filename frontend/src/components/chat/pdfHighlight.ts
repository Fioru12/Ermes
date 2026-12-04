/**
 * Trova nel testo di una pagina PDF il passaggio citato (voce C-06 del catalogo).
 *
 * Idea da Kotaemon (Apache 2.0): non si salvano coordinate all'importazione, si
 * cerca il testo del passaggio nella pagina gia' aperta. Qui il confronto si fa
 * parola per parola, ignorando maiuscole, punteggiatura, a capo e sillabazione
 * a fine riga, perche' l'estratto salvato da Ermes e il testo del PDF non sono
 * mai identici carattere per carattere.
 */

/** Le parole confrontabili di un testo: minuscole, senza accenti né punteggiatura. */
export function words(text: string): string[] {
  return text
    .replace(/(\p{L})-\s*\n\s*(\p{L})/gu, '$1$2') // "infor-\nmazione" -> "informazione"
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean)
}

/** Per ogni parola della pagina, l'indice del pezzo di testo da cui viene. */
function pageWords(items: string[]): { word: string; item: number }[] {
  const out: { word: string; item: number }[] = []
  items.forEach((text, item) => {
    for (const word of words(text)) out.push({ word, item })
  })
  return out
}

function find(haystack: string[], needle: string[], from = 0): number {
  outer: for (let i = from; i + needle.length <= haystack.length; i++) {
    for (let j = 0; j < needle.length; j++) if (haystack[i + j] !== needle[j]) continue outer
    return i
  }
  return -1
}

/**
 * Gli indici dei pezzi di testo della pagina da evidenziare, oppure un insieme
 * vuoto se il passaggio non si trova: in quel caso si mostra la pagina senza
 * evidenziare niente, meglio che evidenziare il punto sbagliato.
 *
 * L'inizio si cerca con le prime parole dell'estratto (prima 8, poi meno, mai
 * sotto 4 per non agganciare frasi comuni), la fine con le ultime parole cercate
 * dopo l'inizio; se la fine non si trova si copre la lunghezza dell'estratto.
 */
export function highlightedItems(items: string[], excerpt: string): Set<number> {
  const page = pageWords(items)
  const haystack = page.map((p) => p.word)
  const target = words(excerpt)
  const result = new Set<number>()
  if (target.length === 0) return result

  for (let size = Math.min(8, target.length); size >= Math.min(4, target.length); size--) {
    const start = find(haystack, target.slice(0, size))
    if (start < 0) continue
    let end = Math.min(haystack.length, start + target.length) - 1
    const tail = target.slice(-Math.min(size, target.length))
    const tailAt = find(haystack, tail, start)
    if (tailAt >= 0 && tailAt - start <= target.length * 2) end = tailAt + tail.length - 1
    for (let i = start; i <= end; i++) result.add(page[i].item)
    return result
  }
  return result
}
