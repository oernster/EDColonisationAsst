/**
 * The architect line under the system name: reading, marking, editing.
 *
 * The journal names no architect, so this is typed in per system and kept by
 * the backend. The API client is replaced with an in-memory record; the store
 * is the real one, since the "(you)" marker reads the commander from it.
 */

import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { api } from '../../services/api'
import { useColonisationStore } from '../../stores/colonisationStore'
import { SystemArchitectField } from './SystemArchitectField'

const SYSTEM = 'Sol'
let recorded: Record<string, string | null>

const setCommander = (name: string | null) => {
  useColonisationStore.setState({
    currentSystemInfo: { current_system: SYSTEM, commander_name: name },
  })
}

describe('SystemArchitectField', () => {
  beforeEach(() => {
    recorded = {}
    vi.restoreAllMocks()
    vi.spyOn(api, 'getSystemArchitect').mockImplementation(async (name) => ({
      system_name: name,
      architect: recorded[name] ?? null,
    }))
    vi.spyOn(api, 'setSystemArchitect').mockImplementation(async (name, architect) => {
      const trimmed = architect?.trim() || null
      recorded[name] = trimmed
      return { system_name: name, architect: trimmed }
    })
    setCommander('Erratic Spawn')
  })

  it('says when no architect has been recorded', async () => {
    render(<SystemArchitectField systemName={SYSTEM} />)

    expect(await screen.findByText('Not recorded')).toBeTruthy()
  })

  it('marks the architect as you when it is the current commander', async () => {
    recorded[SYSTEM] = 'erratic spawn'
    render(<SystemArchitectField systemName={SYSTEM} />)

    expect(await screen.findByText('erratic spawn')).toBeTruthy()
    expect(screen.getByText('you')).toBeTruthy()
  })

  it('does not mark someone else as you', async () => {
    recorded[SYSTEM] = 'MidnightWraith'
    render(<SystemArchitectField systemName={SYSTEM} />)

    expect(await screen.findByText('MidnightWraith')).toBeTruthy()
    expect(screen.queryByText('you')).toBeNull()
  })

  it('records the current commander in one click', async () => {
    render(<SystemArchitectField systemName={SYSTEM} />)

    fireEvent.click(await screen.findByRole('button', { name: "I'm the architect" }))

    expect(await screen.findByText('Erratic Spawn')).toBeTruthy()
    expect(api.setSystemArchitect).toHaveBeenCalledWith(SYSTEM, 'Erratic Spawn')
    expect(screen.getByText('you')).toBeTruthy()
  })

  it('offers no one-click mark when the commander is unknown', async () => {
    setCommander(null)
    render(<SystemArchitectField systemName={SYSTEM} />)

    await screen.findByText('Not recorded')
    expect(screen.queryByRole('button', { name: "I'm the architect" })).toBeNull()
  })

  it('saves a typed name with Enter', async () => {
    render(<SystemArchitectField systemName={SYSTEM} />)

    fireEvent.click(await screen.findByRole('button', { name: 'Edit architect' }))
    const input = screen.getByLabelText('Architect')
    fireEvent.change(input, { target: { value: 'MidnightWraith' } })
    fireEvent.keyDown(input, { key: 'Enter' })

    expect(await screen.findByText('MidnightWraith')).toBeTruthy()
    expect(api.setSystemArchitect).toHaveBeenCalledWith(SYSTEM, 'MidnightWraith')
  })

  it('clears the architect when the name is emptied', async () => {
    recorded[SYSTEM] = 'MidnightWraith'
    render(<SystemArchitectField systemName={SYSTEM} />)

    fireEvent.click(await screen.findByRole('button', { name: 'Edit architect' }))
    fireEvent.change(screen.getByLabelText('Architect'), { target: { value: '' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('Not recorded')).toBeTruthy()
    expect(api.setSystemArchitect).toHaveBeenCalledWith(SYSTEM, null)
  })

  it('leaves the record alone when editing is cancelled with Escape', async () => {
    recorded[SYSTEM] = 'MidnightWraith'
    render(<SystemArchitectField systemName={SYSTEM} />)

    fireEvent.click(await screen.findByRole('button', { name: 'Edit architect' }))
    const input = screen.getByLabelText('Architect')
    fireEvent.change(input, { target: { value: 'Someone Else' } })
    fireEvent.keyDown(input, { key: 'Escape' })

    expect(await screen.findByText('MidnightWraith')).toBeTruthy()
    expect(api.setSystemArchitect).not.toHaveBeenCalled()
  })

  it('shows why a save failed and keeps the typed name', async () => {
    vi.mocked(api.setSystemArchitect).mockRejectedValue({
      response: { status: 500, data: { detail: 'The architect could not be saved to X' } },
    })
    render(<SystemArchitectField systemName={SYSTEM} />)

    fireEvent.click(await screen.findByRole('button', { name: 'Edit architect' }))
    fireEvent.change(screen.getByLabelText('Architect'), { target: { value: 'A' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('The architect could not be saved to X')).toBeTruthy()
    expect((screen.getByLabelText('Architect') as HTMLInputElement).value).toBe('A')
  })

  it('refetches when the backend reports a change', async () => {
    render(<SystemArchitectField systemName={SYSTEM} />)
    await screen.findByText('Not recorded')

    recorded[SYSTEM] = 'Set Elsewhere'
    act(() => {
      window.dispatchEvent(new Event('edcaBackendChanged'))
    })

    await waitFor(() => expect(screen.getByText('Set Elsewhere')).toBeTruthy())
  })
})
