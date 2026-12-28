import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { ThemeProvider } from '../../../hooks/useTheme'
import DocumentsTab from '../DocumentsTab'

function renderWithTheme(ui: React.ReactNode) {
  return render(<ThemeProvider>{ui}</ThemeProvider>)
}

describe('DocumentsTab', () => {
  const showNotif = vi.fn()

  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
    showNotif.mockReset()
  })

  it('shows an empty-library state', async () => {
    vi.mocked(fetch).mockResolvedValue({ ok: true, json: async () => ({ items: [] }) } as Response)

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    await waitFor(() => expect(screen.getByText('Crea la prima biblioteca per iniziare.')).toBeInTheDocument())
    expect(screen.getByText('Inizia con una biblioteca')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Crea la prima biblioteca' })).toBeInTheDocument()
  })

  it('shows documents for the selected library', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ items: [{ id: 'library-1', name: 'Procedure HR', description: '', visibility: 'private', document_count: 1 }] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ items: [{ id: 'document-1', filename: 'ferie.md', size_bytes: 1200, version: 1, status: 'queued' }] }) } as Response)

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    await waitFor(() => expect(screen.getByText('ferie.md')).toBeInTheDocument())
    expect(screen.getAllByText('Procedure HR')).toHaveLength(2)
  })

  it('lets the owner manage collaborators without exposing controls to readers', async () => {
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const url = String(input)
      if (init?.method === 'PUT' && url.endsWith('/members')) return { ok: true, json: async () => ({ username: 'maria', role: 'editor' }) } as Response
      if (url === '/api/libraries') return { ok: true, json: async () => ({ items: [{ id: 'library-1', name: 'Procedure HR', description: '', visibility: 'private', document_count: 1 }] }) } as Response
      if (url.endsWith('/documents')) return { ok: true, json: async () => ({ items: [{ id: 'document-1', filename: 'ferie.md', size_bytes: 1200, version: 1, status: 'ready' }] }) } as Response
      if (url.endsWith('/members')) return { ok: true, json: async () => ({ items: [{ username: 'owner', role: 'owner' }, { username: 'maria', role: 'viewer' }] }) } as Response
      return { ok: false, json: async () => ({}) } as Response
    })

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    const collaborators = await screen.findByRole('button', { name: /Collaboratori/ })
    fireEvent.click(collaborators)
    expect(screen.getByText('Accesso alla biblioteca')).toBeInTheDocument()
    expect(screen.getByText('owner')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Nome utente collaboratore'), { target: { value: 'maria' } })
    fireEvent.change(screen.getByLabelText('Ruolo collaboratore'), { target: { value: 'editor' } })
    fireEvent.click(screen.getByRole('button', { name: 'Aggiungi' }))

    await waitFor(() => expect(fetch).toHaveBeenCalledWith('/api/libraries/library-1/members', expect.objectContaining({ method: 'PUT' })))
  })

  it('shows whether a document search used local hybrid retrieval', async () => {
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/libraries') {
        return { ok: true, json: async () => ({ items: [{ id: 'library-1', name: 'Procedure HR', description: '', visibility: 'private', document_count: 1 }] }) } as Response
      }
      if (url === '/api/libraries/library-1/documents') {
        return { ok: true, json: async () => ({ items: [{ id: 'document-1', filename: 'ferie.md', size_bytes: 1200, version: 1, status: 'ready' }] }) } as Response
      }
      if (url.includes('/search')) {
        return {
          ok: true,
          json: async () => ({
            items: [{ document_id: 'document-1', filename: 'ferie.md', excerpt: 'Cinque giorni.', citation: { version: 1, locator: 'Sezione: Ferie' } }],
            retrieval_profile: { mode: 'hybrid_local', semantic_used: true, semantic_indexed_chunks: 4 },
          }),
        } as Response
      }
      return { ok: true, json: async () => ({ items: [] }) } as Response
    })

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    const input = await screen.findByPlaceholderText('Cerca nei documenti della biblioteca')
    fireEvent.change(input, { target: { value: 'ferie' } })
    fireEvent.click(screen.getByRole('button', { name: 'Cerca' }))

    expect(await screen.findByText('Ricerca per significato e per parole')).toBeInTheDocument()
  })

  it('keeps write controls hidden for a viewer library role', async () => {
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/libraries') {
        return { ok: true, json: async () => ({ items: [{ id: 'library-1', name: 'Procedure HR', description: '', visibility: 'private', document_count: 1, access_role: 'viewer' }] }) } as Response
      }
      if (url === '/api/libraries/library-1/documents') {
        return { ok: true, json: async () => ({ items: [{ id: 'document-1', filename: 'ferie.md', size_bytes: 1200, version: 1, status: 'ready' }] }) } as Response
      }
      return { ok: true, json: async () => ({ items: [] }) } as Response
    })

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    await screen.findByText('Sola lettura')
    expect(screen.queryByText('Carica documento')).not.toBeInTheDocument()
    expect(screen.queryByText('Rielabora')).not.toBeInTheDocument()
  })

  it('compares an older version with the current one, section by section', async () => {
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/libraries') return { ok: true, json: async () => ({ items: [{ id: 'library-1', name: 'Qualita', description: '', visibility: 'private', document_count: 1, access_role: 'owner' }] }) } as Response
      if (url === '/api/libraries/library-1/documents') return { ok: true, json: async () => ({ items: [{ id: 'document-1', filename: 'pq07.md', size_bytes: 1200, version: 2, status: 'ready' }] }) } as Response
      if (url.endsWith('/versions')) return { ok: true, json: async () => ({ items: [{ version: 2, size_bytes: 1200, created_at: '2026-10-28T10:00:00Z' }, { version: 1, size_bytes: 1100, created_at: '2026-10-01T10:00:00Z' }] }) } as Response
      if (url.includes('/versions/compare?from=1&to=2')) return { ok: true, json: async () => ({ changes: [{ locator: 'Sezione: Registrazione', kind: 'changed', before: ['Entro un giorno.'], after: ['Entro due giorni.'] }] }) } as Response
      return { ok: true, json: async () => ({ items: [] }) } as Response
    })

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    await screen.findByText('pq07.md')
    for (const button of screen.getAllByRole('button')) {
      if (button.getAttribute('aria-haspopup') || /azioni|altre/i.test(button.getAttribute('aria-label') ?? '')) fireEvent.click(button)
    }
    fireEvent.click(await screen.findByRole('button', { name: 'Versioni' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Confronta con la corrente' }))

    expect(await screen.findByText('Dalla versione 1 alla 2')).toBeInTheDocument()
    expect(screen.getByText(/Entro un giorno\./)).toBeInTheDocument()
    expect(screen.getByText(/Entro due giorni\./)).toBeInTheDocument()
  })

  it('takes a document out of the answers and says so on its card', async () => {
    let excluded = 0
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const url = String(input)
      if (url === '/api/libraries') return { ok: true, json: async () => ({ items: [{ id: 'library-1', name: 'Qualita', description: '', visibility: 'private', document_count: 1, access_role: 'owner' }] }) } as Response
      if (url === '/api/libraries/library-1/documents/document-1/excluded') {
        excluded = JSON.parse(String(init?.body)).excluded ? 1 : 0
        return { ok: true, json: async () => ({ id: 'document-1', excluded: true }) } as Response
      }
      if (url === '/api/libraries/library-1/documents') return { ok: true, json: async () => ({ items: [{ id: 'document-1', filename: 'vecchia.md', size_bytes: 1200, version: 1, status: 'ready', excluded }] }) } as Response
      return { ok: true, json: async () => ({ items: [] }) } as Response
    })

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)
    fireEvent.click(await screen.findByText('Non usare nelle risposte'))

    expect(await screen.findByText('Non usato nelle risposte')).toBeInTheDocument()
    expect(screen.getByText('Usa di nuovo nelle risposte')).toBeInTheDocument()
  })

  it('flags documents whose review is overdue', async () => {
    const passed = new Date()
    passed.setDate(passed.getDate() - 5)
    const iso = `${passed.getFullYear()}-${String(passed.getMonth() + 1).padStart(2, '0')}-${String(passed.getDate()).padStart(2, '0')}`
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/libraries') return { ok: true, json: async () => ({ items: [{ id: 'library-1', name: 'Qualita', description: '', visibility: 'private', document_count: 1 }] }) } as Response
      if (url === '/api/libraries/library-1/documents') return { ok: true, json: async () => ({ items: [{ id: 'document-1', filename: 'dvr.md', size_bytes: 1200, version: 1, status: 'ready', review_due: iso }] }) } as Response
      return { ok: true, json: async () => ({ items: [] }) } as Response
    })

    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    expect(await screen.findByText('Revisione scaduta da 5 gg')).toBeInTheDocument()
  })

  it('saves what to suggest when the library has no answer', async () => {
    const library = { id: 'library-1', name: 'Procedure HR', description: '', visibility: 'private', document_count: 0, access_role: 'owner' }
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const url = String(input)
      if (init?.method === 'PUT') return { ok: true, json: async () => ({ id: 'library-1', no_answer_hint: 'Scrivi a HR' }) } as Response
      if (url === '/api/libraries') return { ok: true, json: async () => ({ items: [library] }) } as Response
      return { ok: true, json: async () => ({ items: [] }) } as Response
    })
    renderWithTheme(<DocumentsTab showNotif={showNotif} />)

    fireEvent.change(await screen.findByLabelText(/Ermes dice che non ha trovato/), { target: { value: 'Scrivi a HR' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salva', hidden: true }))

    await waitFor(() => expect(showNotif).toHaveBeenCalledWith('Messaggio salvato'))
    expect(fetch).toHaveBeenCalledWith('/api/libraries/library-1/no-answer-hint', expect.objectContaining({ method: 'PUT', body: JSON.stringify({ hint: 'Scrivi a HR' }) }))
  })
})
