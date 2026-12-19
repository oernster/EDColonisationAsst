/**
 * Characterisation tests for the system view.
 *
 * SiteList.tsx was one 598-line file holding two pure derivations and four
 * components. What these assert is that every surface that moved still behaves
 * the same: the aggregation arithmetic, the completed-station rule, the three
 * empty states, which sites each view mode shows and what a site card says.
 *
 * The arithmetic is tested directly rather than through a render, which is the
 * point of having pulled it out into siteAggregation.ts.
 *
 * One test in App.test.tsx already covered the per-site progress label. It is
 * left where it is and still passes; this file does not duplicate it.
 */

import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { SiteList } from './SiteList'
import {
  aggregateCommodities,
  displayedProgress,
  isStationCompleted,
  visibleCommodities,
} from './siteAggregation'
import { api } from '../../services/api'
import { useColonisationStore } from '../../stores/colonisationStore'
import {
  Commodity,
  CommodityStatus,
  ConstructionSite,
  SystemColonisationData,
} from '../../types/colonisation'

const commodity = (overrides: Partial<Commodity> = {}): Commodity => ({
  name: 'steel',
  name_localised: 'Steel',
  required_amount: 100,
  provided_amount: 40,
  payment: 1000,
  remaining_amount: 60,
  progress_percentage: 40,
  status: CommodityStatus.IN_PROGRESS,
  ...overrides,
})

const site = (overrides: Partial<ConstructionSite> = {}): ConstructionSite => ({
  market_id: 1,
  station_name: 'Alpha Depot',
  station_type: 'Orbital Construction Site',
  system_name: 'Sol',
  system_address: 10,
  construction_progress: 40,
  construction_complete: false,
  construction_failed: false,
  commodities: [commodity()],
  last_updated: '2026-01-01T00:00:00.000Z',
  is_complete: false,
  total_commodities_needed: 1,
  commodities_progress_percentage: 40,
  last_source: 'journal',
  ...overrides,
})

/** A site that satisfies every clause of the completed rule. */
const completedSite = (overrides: Partial<ConstructionSite> = {}): ConstructionSite =>
  site({
    market_id: 2,
    station_name: 'Beta Depot',
    construction_complete: true,
    is_complete: true,
    commodities: [
      commodity({
        provided_amount: 100,
        remaining_amount: 0,
        progress_percentage: 100,
        status: CommodityStatus.COMPLETED,
      }),
    ],
    ...overrides,
  })

const systemWith = (sites: ConstructionSite[]): SystemColonisationData => ({
  system_name: 'Sol',
  construction_sites: sites,
  total_sites: sites.length,
  completed_sites: sites.filter((s) => s.construction_complete).length,
  in_progress_sites: sites.filter((s) => !s.construction_complete).length,
  completion_percentage: 50,
})

const setSystem = (systemData: SystemColonisationData | null) => {
  useColonisationStore.setState({
    currentSystem: systemData ? systemData.system_name : null,
    systemData,
    loading: false,
    error: null,
  })
}

describe('siteAggregation', () => {
  it('sums a commodity across every site that wants it', () => {
    const [aggregate] = aggregateCommodities([
      site({ market_id: 1, station_name: 'Alpha Depot' }),
      site({ market_id: 2, station_name: 'Beta Depot' }),
    ])

    expect(aggregate.total_required).toBe(200)
    expect(aggregate.total_provided).toBe(80)
    expect(aggregate.total_remaining).toBe(120)
    expect(aggregate.progress_percentage).toBe(40)
    expect(aggregate.average_payment).toBe(1000)
  })

  it('lists only the sites that still want some of it', () => {
    const [aggregate] = aggregateCommodities([
      site({ market_id: 1, station_name: 'Still Wants It' }),
      site({
        market_id: 2,
        station_name: 'Already Fed',
        commodities: [commodity({ provided_amount: 100, remaining_amount: 0 })],
      }),
    ])

    expect(aggregate.sites_requiring).toEqual(['Still Wants It'])
  })

  it('orders the list alphabetically by the name the commander reads', () => {
    const aggregates = aggregateCommodities([
      site({
        commodities: [
          commodity({ name: 'zz', name_localised: 'Titanium', remaining_amount: 900 }),
          commodity({ name: 'aa', name_localised: 'Steel', remaining_amount: 1 }),
          commodity({ name: 'mm', name_localised: 'aluminium', remaining_amount: 50 }),
        ],
      }),
    ])

    expect(aggregates.map((a) => a.commodity_name_localised)).toEqual([
      'aluminium',
      'Steel',
      'Titanium',
    ])
  })

  it('keeps a row where it is when a delivery lands (GitHub issue, .github#1)', () => {
    const before = [
      commodity({ name: 'steel', name_localised: 'Steel', required_amount: 900, provided_amount: 0, remaining_amount: 900 }),
      commodity({ name: 'titanium', name_localised: 'Titanium', required_amount: 100, provided_amount: 0, remaining_amount: 100 }),
    ]
    // Steel falls from the most outstanding to the least after a delivery.
    const after = [
      commodity({ name: 'steel', name_localised: 'Steel', required_amount: 900, provided_amount: 890, remaining_amount: 10 }),
      before[1],
    ]

    const order = (commodities: Commodity[]) =>
      aggregateCommodities([site({ commodities })]).map((a) => a.commodity_name)

    expect(order(after)).toEqual(order(before))
  })

  it('calls a commodity with nothing required fully complete', () => {
    const [aggregate] = aggregateCommodities([
      site({
        commodities: [commodity({ required_amount: 0, provided_amount: 0 })],
      }),
    ])

    expect(aggregate.progress_percentage).toBe(100)
    expect(aggregate.total_remaining).toBe(0)
  })

  it('requires all three clauses before a station counts as completed', () => {
    expect(isStationCompleted(completedSite())).toBe(true)
    expect(isStationCompleted(completedSite({ is_complete: false }))).toBe(false)
    expect(isStationCompleted(completedSite({ construction_complete: false }))).toBe(false)
    // Flagged complete, yet a commodity is still outstanding.
    expect(isStationCompleted(completedSite({ commodities: [commodity()] }))).toBe(false)
  })

  it('hides delivered commodities only when asked to', () => {
    const delivered = commodity({
      name: 'steel',
      remaining_amount: 0,
      status: CommodityStatus.COMPLETED,
    })
    const outstanding = commodity({ name: 'titanium' })
    // Remaining zero alone counts as delivered, as it does for a station.
    const zeroed = commodity({ name: 'copper', remaining_amount: 0 })

    expect(visibleCommodities([delivered, outstanding, zeroed], 'all')).toEqual([
      delivered,
      outstanding,
      zeroed,
    ])
    expect(visibleCommodities([delivered, outstanding, zeroed], 'incomplete')).toEqual([
      outstanding,
    ])
  })

  it('clamps the displayed progress and reports a complete site as 100', () => {
    expect(displayedProgress(true, 40)).toBe(100)
    expect(displayedProgress(false, null)).toBeNull()
    expect(displayedProgress(false, 140)).toBe(100)
    expect(displayedProgress(false, -5)).toBe(0)
  })
})

describe('SiteList', () => {
  beforeEach(() => {
    setSystem(systemWith([site()]))
    // The summary asks for the recorded architect; no backend runs here.
    vi.spyOn(api, 'getSystemArchitect').mockImplementation(async (name) => ({
      system_name: name,
      architect: null,
    }))
  })

  it('says there are no sites at all when the system is empty', () => {
    setSystem(systemWith([]))
    render(<SiteList viewMode="system" />)

    expect(screen.getByText('No construction sites found in this system')).toBeTruthy()
  })

  it('says there are no in-progress stations when every site is finished', () => {
    setSystem(systemWith([completedSite()]))
    render(<SiteList viewMode="stations" />)

    expect(screen.getByText('No in-progress stations found in this system')).toBeTruthy()
  })

  it('says there are no completed stations when none are finished', () => {
    render(<SiteList viewMode="completed_stations" />)

    expect(screen.getByText('No completed stations found in this system')).toBeTruthy()
  })

  it('shows the summary and the shopping list in the system view', () => {
    render(<SiteList viewMode="system" />)

    expect(screen.getByText('Sol')).toBeTruthy()
    expect(screen.getByText('Total Sites')).toBeTruthy()
    expect(screen.getByText('System Shopping List')).toBeTruthy()
    expect(screen.getByText('Steel')).toBeTruthy()
    expect(screen.getByText(/Need 60 more/)).toBeTruthy()
    expect(screen.getByText('Needed at:')).toBeTruthy()
  })

  it('explains an empty shopping list rather than showing nothing', () => {
    setSystem(systemWith([completedSite()]))
    render(<SiteList viewMode="system" />)

    expect(screen.getByText(/No commodity requirements are currently available/)).toBeTruthy()
  })

  it('shows only the unfinished sites in the stations view', () => {
    setSystem(systemWith([site(), completedSite()]))
    render(<SiteList viewMode="stations" />)

    const tabs = screen.getAllByRole('tab')
    expect(tabs.map((tab) => tab.textContent)).toEqual(['Alpha Depot'])
    expect(screen.getByTestId('site-progress-label-1').textContent).toContain('40.0%')
  })

  it('shows only the finished sites in the completed view', () => {
    setSystem(systemWith([site(), completedSite()]))
    render(<SiteList viewMode="completed_stations" />)

    const tabs = screen.getAllByRole('tab')
    expect(tabs.map((tab) => tab.textContent)).toEqual(['Beta Depot'])
    expect(screen.getByText(/All commodities delivered/)).toBeTruthy()
    expect(screen.getByText('COMPLETE')).toBeTruthy()
  })

  it('hides delivered commodities on a station when Incomplete is chosen', () => {
    const delivered = commodity({
      name: 'steel',
      name_localised: 'Steel',
      provided_amount: 100,
      remaining_amount: 0,
      status: CommodityStatus.COMPLETED,
    })
    const outstanding = commodity({ name: 'titanium', name_localised: 'Titanium' })
    setSystem(
      systemWith([
        site({ market_id: 1, station_name: 'Alpha Depot', commodities: [delivered, outstanding] }),
        site({ market_id: 3, station_name: 'Gamma Depot', commodities: [delivered, outstanding] }),
      ]),
    )
    render(<SiteList viewMode="stations" />)

    // All is the default, so nothing changes for anyone who never touches it.
    expect(screen.getByText(/Steel/)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Incomplete' }))
    expect(screen.queryByText(/Steel/)).toBeNull()
    expect(screen.getByText('Titanium')).toBeTruthy()

    // The choice holds when the commander moves to the next station.
    fireEvent.click(screen.getByRole('tab', { name: 'Gamma Depot' }))
    expect(screen.queryByText(/Steel/)).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'All' }))
    expect(screen.getByText(/Steel/)).toBeTruthy()
  })

  it('says so when Incomplete leaves a station with nothing to show', () => {
    setSystem(
      systemWith([
        site({
          commodities: [
            commodity({ remaining_amount: 0, status: CommodityStatus.COMPLETED }),
          ],
        }),
      ]),
    )
    render(<SiteList viewMode="stations" />)

    fireEvent.click(screen.getByRole('button', { name: 'Incomplete' }))
    expect(screen.getByText('Every commodity here has been delivered.')).toBeTruthy()
  })

  it('offers no commodity filter on a completed station', () => {
    setSystem(systemWith([completedSite()]))
    render(<SiteList viewMode="completed_stations" />)

    expect(screen.queryByRole('button', { name: 'Incomplete' })).toBeNull()
  })

  it('awaits requirements rather than showing zero when a site has none', () => {
    setSystem(systemWith([site({ commodities: [] })]))
    render(<SiteList viewMode="stations" />)

    expect(screen.getByText('Awaiting requirements')).toBeTruthy()
    expect(screen.queryByTestId('site-progress-label-1')).toBeNull()
  })
})
