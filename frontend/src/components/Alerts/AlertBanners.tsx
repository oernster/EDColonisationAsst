import { Alert, Stack } from '@mui/material';

import { useColonisationAlerts } from '../../hooks/useColonisationAlerts';
import { useNow } from '../../hooks/useNow';
import type { ColonisationAlert } from '../../utils/colonisationAlerts';
import { transitLabel } from '../FleetCarriers/carrierTransit';

const COUNTDOWN_TICK_MS = 1000;

/** A departure counts down live; every other alert says what happened. */
const bannerText = (alert: ColonisationAlert, now: Date): string => {
  const countdown = alert.transit ? transitLabel(alert.transit, now) : null;
  return countdown ? `${alert.message}: ${countdown}` : alert.message;
};

/**
 * The alert banners (REQUIREMENTS.md feature 5), each closed by the commander.
 * Renders nothing while no alert is showing.
 */
export const AlertBanners = () => {
  const { alerts, dismiss } = useColonisationAlerts();
  const counting = alerts.some((alert) => alert.transit);
  const now = useNow(COUNTDOWN_TICK_MS, counting);

  if (alerts.length === 0) {
    return null;
  }
  return (
    <Stack spacing={1} sx={{ mb: 2 }} aria-live="polite">
      {alerts.map((alert) => (
        <Alert
          key={alert.id}
          severity={alert.kind === 'departure' ? 'warning' : 'success'}
          onClose={() => dismiss(alert.id)}
        >
          {bannerText(alert, now)}
        </Alert>
      ))}
    </Stack>
  );
};
