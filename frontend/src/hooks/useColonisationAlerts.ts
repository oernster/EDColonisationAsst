/**
 * The alert banners currently showing (REQUIREMENTS.md feature 5).
 *
 * Site and commodity alerts come from comparing each system snapshot with the
 * one before it, so the first snapshot raises nothing (FR-054). A departure is
 * raised once, when its booked jump comes within the lead time; a jump that was
 * already that close when it was first seen is treated as already known.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { useColonisationStore } from '../stores/colonisationStore';
import { useLogisticsStore } from '../stores/logisticsStore';
import type { SystemColonisationData } from '../types/colonisation';
import {
  ALERT_PREFERENCES_CHANGED_EVENT,
  leadTimeMs,
  readAlertPreferences,
} from '../utils/alertPreferences';
import { playAlertTone } from '../utils/alertSound';
import {
  type ColonisationAlert,
  departureDue,
  departureOf,
  systemAlerts,
} from '../utils/colonisationAlerts';
import { useNow } from './useNow';

const DEPARTURE_TICK_MS = 1000;

export function useAlertPreferences() {
  const [preferences, setPreferences] = useState(readAlertPreferences);
  useEffect(() => {
    const reread = () => setPreferences(readAlertPreferences());
    window.addEventListener(ALERT_PREFERENCES_CHANGED_EVENT, reread);
    window.addEventListener('storage', reread);
    return () => {
      window.removeEventListener(ALERT_PREFERENCES_CHANGED_EVENT, reread);
      window.removeEventListener('storage', reread);
    };
  }, []);
  return preferences;
}

export function useColonisationAlerts() {
  const preferences = useAlertPreferences();
  const { systemData } = useColonisationStore();
  const { logistics } = useLogisticsStore();
  const [alerts, setAlerts] = useState<ColonisationAlert[]>([]);
  const previous = useRef<SystemColonisationData | null>(null);
  const departuresSeen = useRef(new Set<string>());

  const raise = useCallback(
    (raised: ColonisationAlert[]) => {
      const wanted = raised.filter((alert) => preferences.enabled[alert.kind]);
      if (wanted.length === 0) {
        return;
      }
      setAlerts((showing) => {
        const ids = new Set(showing.map((alert) => alert.id));
        return [...showing, ...wanted.filter((alert) => !ids.has(alert.id))];
      });
      if (preferences.sound) {
        playAlertTone();
      }
    },
    [preferences],
  );

  useEffect(() => {
    raise(systemAlerts(previous.current, systemData));
    previous.current = systemData;
  }, [systemData, raise]);

  const carrier = logistics?.carrier ?? null;
  const transit = carrier?.transit ?? null;
  const departureMs = departureOf(transit)?.getTime() ?? null;
  const now = useNow(DEPARTURE_TICK_MS, departureMs !== null);

  useEffect(() => {
    if (departureMs === null || !transit || !carrier) {
      return;
    }
    const departure = new Date(departureMs);
    const id = `departure:${departure.toISOString()}`;
    const due = departureDue(departure, now, leadTimeMs(preferences));
    if (!departuresSeen.current.has(id)) {
      departuresSeen.current.add(id);
      if (due) {
        return;
      }
    }
    if (due && !departuresSeen.current.has(`${id}:raised`)) {
      departuresSeen.current.add(`${id}:raised`);
      raise([
        {
          id,
          kind: 'departure',
          message: `${carrier.name} is about to jump`,
          transit,
        },
      ]);
    }
  }, [departureMs, transit, carrier, now, preferences, raise]);

  const dismiss = useCallback((id: string) => {
    setAlerts((showing) => showing.filter((alert) => alert.id !== id));
  }, []);

  return { alerts, dismiss };
}
