/**
 * Which alerts a change in the journal data raises (REQUIREMENTS.md feature 5).
 *
 * Pure: the previous and next system snapshots in, the alerts out. Nothing is
 * raised for a state that already held when the page loaded (FR-054). That is
 * why neither a first snapshot nor a switch to another system raises anything.
 */

import type { SystemColonisationData } from '../types/colonisation';
import type { CarrierTransit } from '../types/fleetCarriers';

export type AlertKind = 'commodity' | 'site' | 'departure';

export interface ColonisationAlert {
  /** Stable for one occurrence, so the same alert is never raised twice. */
  id: string;
  kind: AlertKind;
  message: string;
  /** A departure's jump, so its banner can count down (FR-052). */
  transit?: CarrierTransit;
}

/** Commodities finished and sites completed between two snapshots. */
export const systemAlerts = (
  previous: SystemColonisationData | null,
  next: SystemColonisationData | null,
): ColonisationAlert[] => {
  if (!previous || !next || previous.system_name !== next.system_name) {
    return [];
  }
  const before = new Map(previous.construction_sites.map((s) => [s.market_id, s]));
  const alerts: ColonisationAlert[] = [];

  for (const site of next.construction_sites) {
    const old = before.get(site.market_id);
    if (!old) {
      continue;
    }
    if (!old.is_complete && site.is_complete) {
      // The site completing says everything the last commodity would have.
      alerts.push({
        id: `site:${site.market_id}`,
        kind: 'site',
        message: `${site.station_name} is complete`,
      });
      continue;
    }
    const oldRemaining = new Map(old.commodities.map((c) => [c.name, c.remaining_amount]));
    for (const commodity of site.commodities) {
      if ((oldRemaining.get(commodity.name) ?? 0) > 0 && commodity.remaining_amount === 0) {
        alerts.push({
          id: `commodity:${site.market_id}:${commodity.name}`,
          kind: 'commodity',
          message: `${commodity.name_localised} delivered in full to ${site.station_name}`,
        });
      }
    }
  }
  return alerts;
};

/** The departure moment of a booked jump; null when there is none to count to. */
export const departureOf = (transit: CarrierTransit | null | undefined): Date | null => {
  if (!transit || transit.state !== 'in_transit' || !transit.departure_time) {
    return null;
  }
  const departure = new Date(transit.departure_time);
  return Number.isNaN(departure.getTime()) ? null : departure;
};

/** Whether a booked jump has come within the lead time and not yet left (FR-052). */
export const departureDue = (departure: Date, now: Date, leadMs: number): boolean => {
  const remaining = departure.getTime() - now.getTime();
  return remaining > 0 && remaining <= leadMs;
};
