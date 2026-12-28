import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ChoosePassword from '../ChoosePassword'

describe('ChoosePassword', () => {
  const onDone = vi.fn()
  beforeEach(() => { vi.stubGlobal('fetch', vi.fn()); onDone.mockReset() })

  it('saves the password only when the two copies match', async () => {
    vi.mocked(fetch).mockResolvedValue({ ok: true, json: async () => ({ username: 'maria' }) } as Response)
    render(<ChoosePassword token="codice" onDone={onDone} />)
    fireEvent.change(await screen.findByLabelText('Nuova password'), { target: { value: 'Personale!2026' } })
    fireEvent.change(screen.getByLabelText('Ripeti la password'), { target: { value: 'altra' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salva la password' }))
    expect(screen.getByRole('alert')).toHaveTextContent('diverse')
    expect(fetch).toHaveBeenCalledTimes(1)

    fireEvent.change(screen.getByLabelText('Ripeti la password'), { target: { value: 'Personale!2026' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salva la password' }))
    await waitFor(() => expect(onDone).toHaveBeenCalledWith('maria'))
  })

  it('explains that the link is no longer valid', async () => {
    vi.mocked(fetch).mockResolvedValue({ ok: false, json: async () => ({ detail: 'Questo link non vale più' }) } as Response)
    render(<ChoosePassword token="codice" onDone={onDone} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('non vale più')
    expect(screen.queryByLabelText('Nuova password')).not.toBeInTheDocument()
  })
})
