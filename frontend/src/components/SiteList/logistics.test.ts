/**
 * The panel's wording and ordering rules, each against the values its
 * requirement in REQUIREMENTS.md names.
 */

import { describe, expect, it } from 'vitest'

import type { CommodityLogistics, DeliveryRate } from '../../types/logistics'
import {
  carrierStatus,
  formatPlayHours,
  rateLine,
  shoppingCsv,
  shoppingLine,
  suggestedOrders,
  tripsLine,
} from './logistics'

const row = (overrides: Partial<CommodityLogistics> = {}): CommodityLogistics => ({
  commodity_name: 'steel',
  commodity_name_localised: 'Steel',
  system_need: 4000,
  carrier_stock: 2500,
  shortfall: 1500,
  surplus: null,
  open_buy_order: null,
  ...overrides,
})

const rate = (overrides: Partial<DeliveryRate> = {}): DeliveryRate => ({
  session_started_at: '2026-05-31T18:50:00Z',
  contributions: 3,
  tonnes: 2100,
  tonnes_per_hour: 2100,
  projected_hours: 2,
  ...overrides,
})

describe('suggested orders', () => {
  it('FR-010 lists shortfalls largest first and leaves out the rest', () => {
    const orders = suggestedOrders([
      row({ shortfall: 1500 }),
      row({ commodity_name: 'titanium', commodity_name_localised: 'Titanium', shortfall: 0 }),
      row({ commodity_name: 'cmm', commodity_name_localised: 'CMM Composite', shortfall: 4200 }),
    ])

    expect(orders.map((o) => [o.commodity, o.shortfall])).toEqual([
      ['CMM Composite', 4200],
      ['Steel', 1500],
    ])
  })

  it('FR-011 nets an open order against the shortfall', () => {
    const [steel] = suggestedOrders([row({ shortfall: 1500, open_buy_order: 1000 })])

    expect(steel.ordered).toBe(1000)
    expect(steel.notYetOrdered).toBe(500)
  })

  it('leaves out an unknown shortfall rather than reading it as zero to buy', () => {
    expect(suggestedOrders([row({ carrier_stock: null, shortfall: null })])).toEqual([])
  })
})

describe('export', () => {
  it('FR-060 writes the line the requirement names', () => {
    expect(shoppingLine(row())).toBe('Steel: need 4,000 t, carrier 2,500 t, short 1,500 t')
  })

  it('says the carrier is unknown rather than writing zero', () => {
    expect(shoppingLine(row({ carrier_stock: null, shortfall: null }))).toBe(
      'Steel: need 4,000 t, carrier unknown',
    )
  })

  it('FR-061 writes a header row and the same four columns', () => {
    const csv = shoppingCsv([
      row(),
      row({ commodity_name_localised: 'Food, "canned"', carrier_stock: null, shortfall: null }),
    ])

    expect(csv.split('\n')).toEqual([
      'Commodity,Need (t),On carrier (t),Shortfall (t)',
      'Steel,4000,2500,1500',
      '"Food, ""canned""",4000,,',
    ])
  })
})

describe('carrier status', () => {
  const now = new Date('2026-05-31T21:10:00Z')

  it('FR-007 says no carrier has been seen', () => {
    expect(carrierStatus(null, now)).toMatch(/No fleet carrier has been seen/)
  })

  it('FR-009 tells the commander to open the carrier market', () => {
    const text = carrierStatus(
      { name: 'Test Carrier', callsign: 'ABC-123', hold_read_at: null, transit: null },
      now,
    )

    expect(text).toMatch(/Dock at Test Carrier and open its commodity market/)
  })

  it('FR-006 states the age of the reading', () => {
    const text = carrierStatus(
      {
        name: 'Test Carrier',
        callsign: 'ABC-123',
        hold_read_at: '2026-05-31T20:00:00Z',
        transit: null,
      },
      now,
    )

    expect(text).toMatch(/\(1h 10m ago\)/)
  })
})

describe('trips line', () => {
  const ship = { ship: 'cutter', ship_name: 'Indomitable Leviathan', cargo_capacity: 1216 }

  it('FR-021 and FR-024 give the count and name the ship', () => {
    expect(tripsLine(ship, 14)).toBe('14 trips left in Indomitable Leviathan (1,216 t a trip).')
  })

  it('FR-022 says the ship carries no cargo', () => {
    expect(tripsLine({ ...ship, cargo_capacity: 0 }, null)).toBe(
      'Indomitable Leviathan carries no cargo.',
    )
  })

  it('FR-023 says the capacity is not yet known', () => {
    expect(tripsLine(null, null)).toBe("Your ship's cargo capacity is not yet known.")
  })

  it('falls back to the ship type when the ship has no name', () => {
    expect(tripsLine({ ...ship, ship_name: null }, 1)).toBe(
      '1 trip left in cutter (1,216 t a trip).',
    )
  })
})

describe('rate line', () => {
  it('FR-033 and FR-035 project the finish in hours of play', () => {
    expect(rateLine(rate())).toBe('2,100 t/h this session; about 2 hours of play to finish.')
  })

  it('FR-034 says there is not yet enough history', () => {
    expect(rateLine(rate({ contributions: 1, tonnes_per_hour: null, projected_hours: null }))).toBe(
      'Not yet enough delivery history this session to project a finish.',
    )
  })

  it('formats part hours and short projections', () => {
    expect(formatPlayHours(1.5)).toBe('1 hour 30 min of play')
    expect(formatPlayHours(0.25)).toBe('15 min of play')
  })
})
