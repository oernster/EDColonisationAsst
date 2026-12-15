/**
 * The commander's alert settings, kept in the browser like keep-awake (FR-055).
 *
 * One stored JSON object rather than five keys, so a reader never sees half
 * an update. Anything missing or malformed falls back to the defaults below
 * field by field; a stored value of the wrong type is never trusted.
 */

import type { AlertKind } from './colonisationAlerts';

const STORAGE_KEY = 'edcaAlertPreferences';
export const ALERT_PREFERENCES_CHANGED_EVENT = 'edcaAlertPreferencesChanged';

const MS_PER_MINUTE = 60_000;

export interface AlertPreferences {
  enabled: Record<AlertKind, boolean>;
  /** FR-053: off unless the commander turns it on. */
  sound: boolean;
  departureLeadMinutes: number;
}

export const DEFAULT_ALERT_PREFERENCES: AlertPreferences = {
  enabled: { commodity: true, site: true, departure: true },
  sound: false,
  departureLeadMinutes: 5,
};

/** The lead times Settings offers, in minutes. */
export const DEPARTURE_LEAD_CHOICES = [1, 2, 5, 10, 15] as const;

const flag = (value: unknown, fallback: boolean): boolean =>
  typeof value === 'boolean' ? value : fallback;

export const leadTimeMs = (preferences: AlertPreferences): number =>
  preferences.departureLeadMinutes * MS_PER_MINUTE;

/** The stored settings, each field checked on its own. */
export const parseAlertPreferences = (raw: string | null): AlertPreferences => {
  const defaults = DEFAULT_ALERT_PREFERENCES;
  let stored: Record<string, unknown> = {};
  try {
    const parsed: unknown = raw ? JSON.parse(raw) : {};
    if (parsed && typeof parsed === 'object') {
      stored = parsed as Record<string, unknown>;
    }
  } catch {
    // Malformed: every field takes its default.
  }
  const enabled = (stored.enabled ?? {}) as Record<string, unknown>;
  const lead = stored.departureLeadMinutes;
  return {
    enabled: {
      commodity: flag(enabled.commodity, defaults.enabled.commodity),
      site: flag(enabled.site, defaults.enabled.site),
      departure: flag(enabled.departure, defaults.enabled.departure),
    },
    sound: flag(stored.sound, defaults.sound),
    departureLeadMinutes:
      typeof lead === 'number' && Number.isFinite(lead) && lead > 0
        ? lead
        : defaults.departureLeadMinutes,
  };
};

export const readAlertPreferences = (): AlertPreferences => {
  try {
    return parseAlertPreferences(window.localStorage.getItem(STORAGE_KEY));
  } catch {
    return DEFAULT_ALERT_PREFERENCES;
  }
};

export const writeAlertPreferences = (preferences: AlertPreferences): void => {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(preferences));
  } catch {
    // Storage refused (private mode); the setting lasts this page only.
  }
  window.dispatchEvent(new Event(ALERT_PREFERENCES_CHANGED_EVENT));
};
