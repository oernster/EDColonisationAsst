/**
 * Which alerts a change raises (REQUIREMENTS.md feature 5) and the settings
 * that steer them.
 */

import { describe, expect, it } from 'vitest'

import {
  CommodityStatus,
  type ConstructionSite,
  type SystemColonisationData,
} from '../types/colonisation'
import {
  DEFAULT_ALERT_PREFERENCES,
  leadTimeMs,
  parseAlertPreferences,
} from './alertPreferences'
import { departureDue, departureOf, systemAlerts } from './colonisationAlerts'

const site = (remaining: number, complete = false): ConstructionSite => ({
  market_id: 7,
  station_name: 'Alpha Depot',
  station_type: 'Orbital Construction Site',
  system_name: 'Sol',
  system_address: 10,
  construction_progress: 0,
  construction_complete: complete,
  construction_failed: false,
  commodities: [
    {
      name: 'steel',
      name_localised: 'Steel',
      required_amount: 100,
      provided_amount: 100 - remaining,
      payment: 0,
      remaining_amount: remaining,
      progress_percentage: 0,
      status: CommodityStatus.IN_PROGRESS,
    },
  ],
  last_updated: '2026-01-01T00:00:00Z',
  is_complete: complete,
  total_commodities_needed: 1,
  commodities_progress_percentage: 0,
})

const system = (s: ConstructionSite, name = 'Sol'): SystemColonisationData => ({
  system_name: name,
  construction_sites: [s],
  total_sites: 1,
  completed_sites: 0,
  in_progress_sites: 1,
  completion_percentage: 0,
})

describe('system alerts', () => {
  it('FR-054 raises nothing for the first snapshot', () => {
    expect(systemAlerts(null, system(site(0, true)))).toEqual([])
  })

  it('FR-050 names the commodity and the site', () => {
    const [alert] = systemAlerts(system(site(10)), system(site(0)))

    expect(alert.kind).toBe('commodity')
    expect(alert.message).toBe('Steel delivered in full to Alpha Depot')
  })

  it('FR-051 names the site, once, in place of its last commodity', () => {
    const alerts = systemAlerts(system(site(10)), system(site(0, true)))

    expect(alerts.map((a) => [a.kind, a.message])).toEqual([['site', 'Alpha Depot is complete']])
  })

  it('raises nothing on a switch to another system', () => {
    expect(systemAlerts(system(site(10)), system(site(0, true), 'Achenar'))).toEqual([])
  })

  it('raises nothing when nothing changed', () => {
    expect(systemAlerts(system(site(0)), system(site(0)))).toEqual([])
  })
})

describe('departure', () => {
  const transit = {
    state: 'in_transit' as const,
    destination_system: 'Achenar',
    departure_time: '2026-05-31T21:15:00Z',
  }
  const lead = leadTimeMs(DEFAULT_ALERT_PREFERENCES)

  it('FR-052 is due at 21:10 for a 21:15 jump and not before', () => {
    const departure = departureOf(transit)!

    expect(departureDue(departure, new Date('2026-05-31T21:09:59Z'), lead)).toBe(false)
    expect(departureDue(departure, new Date('2026-05-31T21:10:00Z'), lead)).toBe(true)
    expect(departureDue(departure, new Date('2026-05-31T21:15:00Z'), lead)).toBe(false)
  })

  it('has no departure for a parked carrier or an unreadable time', () => {
    expect(departureOf({ state: 'parked' })).toBeNull()
    expect(departureOf({ ...transit, departure_time: 'not a time' })).toBeNull()
    expect(departureOf(null)).toBeNull()
  })
})

describe('alert preferences', () => {
  it('FR-053 and the glossary: sound off, five minutes, all kinds on', () => {
    expect(parseAlertPreferences(null)).toEqual(DEFAULT_ALERT_PREFERENCES)
    expect(DEFAULT_ALERT_PREFERENCES.sound).toBe(false)
    expect(DEFAULT_ALERT_PREFERENCES.departureLeadMinutes).toBe(5)
  })

  it('keeps each stored field it can trust and defaults the rest', () => {
    const parsed = parseAlertPreferences(
      JSON.stringify({ enabled: { site: false, commodity: 'yes' }, departureLeadMinutes: -1 }),
    )

    expect(parsed.enabled).toEqual({ commodity: true, site: false, departure: true })
    expect(parsed.departureLeadMinutes).toBe(5)
  })

  it('reads malformed storage as the defaults', () => {
    expect(parseAlertPreferences('{not json')).toEqual(DEFAULT_ALERT_PREFERENCES)
  })
})
