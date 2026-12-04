import { useEffect, useRef, useState } from 'react'
import { highlightedItems } from './pdfHighlight'

type Props = {
  url: string
  page: number
  excerpt: string
  title: string
}

type Stato = 'loading' | 'found' | 'not-found' | 'error'

/**
 * Una pagina di PDF disegnata con pdf.js (Apache 2.0), con il passaggio citato
 * evidenziato in giallo (voce C-06). pdf.js si carica solo quando serve, cosi'
 * chi non apre un PDF non scarica la libreria.
 */
export default function PdfPageView({ url, page, excerpt, title }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const overlayRef = useRef<HTMLDivElement>(null)
  const [stato, setStato] = useState<Stato>('loading')

  useEffect(() => {
    let cancelled = false
    let cleanup = () => {}
    setStato('loading')
    ;(async () => {
      try {
        const pdfjs = await import('pdfjs-dist')
        const worker = await import('pdfjs-dist/build/pdf.worker.min.mjs?url')
        pdfjs.GlobalWorkerOptions.workerSrc = worker.default
        const task = pdfjs.getDocument({ url })
        cleanup = () => void task.destroy()
        const doc = await task.promise
        const pdfPage = await doc.getPage(Math.min(Math.max(page, 1), doc.numPages))
        const canvas = canvasRef.current
        const overlay = overlayRef.current
        if (cancelled || !canvas || !overlay) return

        const width = (canvas.parentElement?.parentElement?.clientWidth || 816) - 16
        const base = pdfPage.getViewport({ scale: 1 })
        const viewport = pdfPage.getViewport({ scale: width / base.width })
        const ratio = window.devicePixelRatio || 1
        canvas.width = Math.floor(viewport.width * ratio)
        canvas.height = Math.floor(viewport.height * ratio)
        canvas.style.width = `${viewport.width}px`
        canvas.style.height = `${viewport.height}px`
        overlay.style.width = `${viewport.width}px`
        overlay.style.height = `${viewport.height}px`
        await pdfPage.render({
          canvas,
          viewport,
          transform: ratio !== 1 ? [ratio, 0, 0, ratio, 0, 0] : undefined,
        }).promise

        const content = await pdfPage.getTextContent()
        const items = content.items.filter((item) => 'str' in item) as {
          str: string
          transform: number[]
          width: number
          height: number
        }[]
        const marked = highlightedItems(items.map((item) => item.str), excerpt)
        overlay.replaceChildren()
        let first: HTMLElement | null = null
        marked.forEach((index) => {
          const item = items[index]
          const [x, y] = viewport.convertToViewportPoint(item.transform[4], item.transform[5])
          const height = Math.hypot(item.transform[2], item.transform[3]) * viewport.scale
          const box = document.createElement('div')
          box.className = 'absolute rounded-xs bg-yellow-300/45 mix-blend-multiply'
          box.style.left = `${x}px`
          box.style.top = `${y - height}px`
          box.style.width = `${item.width * viewport.scale}px`
          box.style.height = `${height * 1.15}px`
          overlay.appendChild(box)
          if (!first || box.offsetTop < first.offsetTop) first = box
        })
        if (cancelled) return
        setStato(marked.size > 0 ? 'found' : 'not-found')
        ;(first as HTMLElement | null)?.scrollIntoView?.({ block: 'center' })
      } catch {
        if (!cancelled) setStato('error')
      }
    })()
    return () => {
      cancelled = true
      cleanup()
    }
  }, [url, page, excerpt])

  return (
    <div className="flex-1 overflow-auto bg-slate-900" aria-busy={stato === 'loading'}>
      <p role="status" className="px-2.5 py-1 text-[11px] text-slate-400">
        {stato === 'loading' && 'Apro la pagina…'}
        {stato === 'found' && 'Il passaggio citato è evidenziato in giallo.'}
        {stato === 'not-found' && 'Passaggio non trovato nel testo della pagina (per esempio una scansione): ecco la pagina intera.'}
        {stato === 'error' && 'Impossibile mostrare la pagina qui: usa “Schermo intero”.'}
      </p>
      <div className="relative mx-auto w-fit">
        <canvas ref={canvasRef} role="img" aria-label={title} className="block bg-white" />
        <div ref={overlayRef} className="pointer-events-none absolute inset-0" aria-hidden="true" />
      </div>
    </div>
  )
}
