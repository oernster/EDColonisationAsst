/**
 * What the carrier panel puts on screen for each carrier state.
 */

import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'

import { useLogisticsStore } from '../../stores/logisticsStore'
import type { CommodityLogistics, SystemLogistics } from '../../types/logistics'
import { LogisticsPanel } from './LogisticsPanel'

const steel = (overrides: Partial<CommodityLogistics> = {}): CommodityLogistics => ({
  commodity_name: 'steel',
  commodity_name_localised: 'Steel',
  system_need: 4000,
  carrier_stock: 2500,
  shortfall: 1500,
  surplus: null,
  open_buy_order: null,
  ...overrides,
})

const logistics = (overrides: Partial<SystemLogistics> = {}): SystemLogistics => ({
  system_name: 'Sol',
  commodities: [steel()],
  total_system_need: 4000,
  carrier: {
    name: 'Test Carrier',
    callsign: 'ABC-123',
    hold_read_at: '2026-05-31T20:00:00Z',
    transit: null,
  },
  ship: null,
  trips_left: null,
  rate: {
    session_started_at: null,
    contributions: 0,
    tonnes: 0,
    tonnes_per_hour: null,
    projected_hours: null,
  },
  ...overrides,
})

const show = (answer: SystemLogistics) => {
  useLogisticsStore.setState({ logistics: answer, error: null })
  render(<LogisticsPanel />)
}

describe('LogisticsPanel', () => {
  beforeEach(() => {
    useLogisticsStore.setState({ logistics: null, error: null })
  })

  it('renders nothing before the first answer', () => {
    const { container } = render(<LogisticsPanel />)

    expect(container.textContent).toBe('')
  })

  it('FR-012 says orders are placed in game', () => {
    show(logistics())

    expect(screen.getByText(/orders are placed in game/)).toBeTruthy()
    expect(screen.getByText('Steel', { selector: 'strong' })).toBeTruthy()
  })

  it('FR-013 says the carrier holds everything when nothing is short', () => {
    show(logistics({ commodities: [steel({ carrier_stock: 4000, shortfall: 0 })] }))

    expect(screen.getByText(/carrier holds everything this system needs/)).toBeTruthy()
  })

  it('FR-009 sends the commander to the market and suggests nothing', () => {
    show(
      logistics({
        carrier: { name: 'Test Carrier', callsign: null, hold_read_at: null, transit: null },
        commodities: [steel({ carrier_stock: null, shortfall: null })],
      }),
    )

    expect(screen.getByText(/open its commodity market/)).toBeTruthy()
    expect(screen.queryByText(/Suggested carrier buy orders/)).toBeNull()
    expect(screen.getAllByText('unknown').length).toBeGreaterThan(0)
  })

  it('shows a fetch failure in place of the panel', () => {
    useLogisticsStore.setState({ logistics: null, error: 'Backend unreachable' })
    render(<LogisticsPanel />)

    expect(screen.getByText('Backend unreachable')).toBeTruthy()
  })
})
