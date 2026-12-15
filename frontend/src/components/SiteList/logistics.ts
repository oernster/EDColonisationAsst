/**
 * Wording and ordering for the carrier-against-need panel.
 *
 * Kept apart from the component so every rule in REQUIREMENTS.md features 2
 * and 6 is tested against fixed values. The arithmetic itself (need, stock,
 * shortfall) arrives done from the backend; nothing here recomputes it.
 * Nothing here normalises a commodity name, since the rows are already keyed.
 */

import type {
  CarrierReading,
  CommodityLogistics,
  DeliveryRate,
  ShipCapacity,
} from '../../types/logistics';
import { formatCountdown, formatDepartureClock } from '../FleetCarriers/carrierTransit';

const MINUTES_PER_HOUR = 60;
/** FR-034: one contribution gives no interval to divide by. */
const MIN_CONTRIBUTIONS_FOR_RATE = 2;

/** One line of the suggested buy orders (FR-010, FR-011). */
export interface SuggestedOrder {
  commodity: string;
  shortfall: number;
  /** Tonnes already on an open buy order; null when there is none. */
  ordered: number | null;
  /** Shortfall not yet covered by an open order. */
  notYetOrdered: number;
}

/** Commodities the carrier is short of, largest shortfall first (FR-010). */
export const suggestedOrders = (rows: CommodityLogistics[]): SuggestedOrder[] =>
  rows
    .filter((row) => (row.shortfall ?? 0) > 0)
    .map((row) => {
      const shortfall = row.shortfall ?? 0;
      return {
        commodity: row.commodity_name_localised,
        shortfall,
        ordered: row.open_buy_order,
        notYetOrdered: Math.max(0, shortfall - (row.open_buy_order ?? 0)),
      };
    })
    .sort((a, b) => b.shortfall - a.shortfall || a.commodity.localeCompare(b.commodity));

export const tonnes = (value: number): string => `${value.toLocaleString()} t`;

/** One commodity as a line of plain text (FR-060). */
export const shoppingLine = (row: CommodityLogistics): string => {
  const need = `${row.commodity_name_localised}: need ${tonnes(row.system_need)}`;
  if (row.carrier_stock === null || row.shortfall === null) {
    return `${need}, carrier unknown`;
  }
  return `${need}, carrier ${tonnes(row.carrier_stock)}, short ${tonnes(row.shortfall)}`;
};

export const shoppingText = (rows: CommodityLogistics[]): string =>
  rows.map(shoppingLine).join('\n');

const CSV_HEADER = ['Commodity', 'Need (t)', 'On carrier (t)', 'Shortfall (t)'];

/** A CSV field, quoted only when it has to be. */
const csvField = (value: string): string =>
  /[",\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value;

const csvNumber = (value: number | null): string => (value === null ? '' : String(value));

/** The same four columns as the text, as CSV with a header row (FR-061). */
export const shoppingCsv = (rows: CommodityLogistics[]): string =>
  [
    CSV_HEADER.join(','),
    ...rows.map((row) =>
      [
        csvField(row.commodity_name_localised),
        csvNumber(row.system_need),
        csvNumber(row.carrier_stock),
        csvNumber(row.shortfall),
      ].join(','),
    ),
  ].join('\n');

/** Hours of play, in the units a commander reads them in (FR-033, FR-035). */
export const formatPlayHours = (hours: number): string => {
  const totalMinutes = Math.round(hours * MINUTES_PER_HOUR);
  if (totalMinutes < MINUTES_PER_HOUR) {
    return `${totalMinutes} min of play`;
  }
  const wholeHours = Math.floor(totalMinutes / MINUTES_PER_HOUR);
  const minutes = totalMinutes % MINUTES_PER_HOUR;
  const hourPart = `${wholeHours} ${wholeHours === 1 ? 'hour' : 'hours'}`;
  return minutes ? `${hourPart} ${minutes} min of play` : `${hourPart} of play`;
};

/** What is known about the carrier's hold, in one sentence (FR-006, FR-007, FR-009). */
export const carrierStatus = (carrier: CarrierReading | null, now: Date): string => {
  if (!carrier) {
    return 'No fleet carrier has been seen in your recent journals, so carrier stock is unknown.';
  }
  if (!carrier.hold_read_at) {
    return (
      `${carrier.name}'s hold has never been read. Dock at ${carrier.name} and open ` +
      'its commodity market so EDCA can read it.'
    );
  }
  const readAt = new Date(carrier.hold_read_at);
  const age = formatCountdown(now.getTime() - readAt.getTime());
  return (
    `${carrier.name}: hold read at ${formatDepartureClock(readAt)} (${age} ago), ` +
    'plus your trades since.'
  );
};

const shipLabel = (ship: ShipCapacity): string => ship.ship_name || ship.ship || 'your ship';

/** Trips left for the system need in the current ship (FR-021 to FR-024). */
export const tripsLine = (ship: ShipCapacity | null, trips: number | null): string => {
  if (!ship) {
    return "Your ship's cargo capacity is not yet known.";
  }
  if (ship.cargo_capacity === 0 || trips === null) {
    return `${shipLabel(ship)} carries no cargo.`;
  }
  const noun = trips === 1 ? 'trip' : 'trips';
  return `${trips.toLocaleString()} ${noun} left in ${shipLabel(ship)} (${tonnes(ship.cargo_capacity)} a trip).`;
};

/** This session's delivery rate and projected finish (FR-033 to FR-035). */
export const rateLine = (rate: DeliveryRate): string => {
  if (rate.contributions < MIN_CONTRIBUTIONS_FOR_RATE || rate.tonnes_per_hour === null) {
    return 'Not yet enough delivery history this session to project a finish.';
  }
  const perHour = `${Math.round(rate.tonnes_per_hour).toLocaleString()} t/h this session`;
  if (rate.projected_hours === null) {
    return `${perHour}.`;
  }
  return `${perHour}; about ${formatPlayHours(rate.projected_hours)} to finish.`;
};
