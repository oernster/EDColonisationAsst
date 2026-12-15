/**
 * The colonisation logistics answer, as /api/system/logistics sends it.
 *
 * Mirrors backend/src/models/logistics.py field for field. A null is a value
 * the journal did not carry, never a zero: an unknown carrier stock is not an
 * empty hold and an unknown capacity is not a ship without a cargo rack.
 */

import type { CarrierTransit } from './fleetCarriers';

export interface CommodityLogistics {
  /** The one commodity key (REQUIREMENTS.md FR-001). */
  commodity_name: string;
  commodity_name_localised: string;
  system_need: number;
  carrier_stock: number | null;
  shortfall: number | null;
  surplus: number | null;
  /** Tonnes still outstanding on the carrier's own buy order. */
  open_buy_order: number | null;
}

export interface CarrierReading {
  name: string;
  callsign: string | null;
  /** When the hold was read from the carrier's market; null if never. */
  hold_read_at: string | null;
  transit: CarrierTransit | null;
}

export interface ShipCapacity {
  ship: string | null;
  ship_name: string | null;
  cargo_capacity: number;
}

export interface DeliveryRate {
  session_started_at: string | null;
  contributions: number;
  tonnes: number;
  tonnes_per_hour: number | null;
  projected_hours: number | null;
}

export interface SystemLogistics {
  system_name: string;
  commodities: CommodityLogistics[];
  total_system_need: number;
  carrier: CarrierReading | null;
  ship: ShipCapacity | null;
  trips_left: number | null;
  rate: DeliveryRate;
}
