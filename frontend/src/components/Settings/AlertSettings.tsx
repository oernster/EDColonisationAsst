import { useState } from 'react';
import {
  Box,
  Checkbox,
  FormControlLabel,
  MenuItem,
  TextField,
  Typography,
} from '@mui/material';

import {
  type AlertPreferences,
  DEPARTURE_LEAD_CHOICES,
  readAlertPreferences,
  writeAlertPreferences,
} from '../../utils/alertPreferences';
import type { AlertKind } from '../../utils/colonisationAlerts';

const KIND_LABELS: Record<AlertKind, string> = {
  commodity: 'A commodity is delivered in full to a site',
  site: 'A construction site completes',
  departure: 'My carrier is about to jump',
};

/**
 * Which alerts show, the departure lead time and the optional tone (FR-055).
 * Saved in this browser as soon as it changes, like keep-awake.
 */
export const AlertSettings = () => {
  const [preferences, setPreferences] = useState(readAlertPreferences);

  const update = (next: AlertPreferences) => {
    setPreferences(next);
    writeAlertPreferences(next);
  };

  return (
    <Box>
      <Typography variant="h6" gutterBottom sx={{ mt: 2 }}>
        Alerts
      </Typography>
      {(Object.keys(KIND_LABELS) as AlertKind[]).map((kind) => (
        <FormControlLabel
          key={kind}
          sx={{ display: 'flex' }}
          control={
            <Checkbox
              checked={preferences.enabled[kind]}
              onChange={(e) =>
                update({
                  ...preferences,
                  enabled: { ...preferences.enabled, [kind]: e.target.checked },
                })
              }
            />
          }
          label={<Typography variant="body2">{KIND_LABELS[kind]}</Typography>}
        />
      ))}
      <TextField
        select
        size="small"
        label="Warn before a carrier jump"
        value={preferences.departureLeadMinutes}
        onChange={(e) => update({ ...preferences, departureLeadMinutes: Number(e.target.value) })}
        sx={{ mt: 1, minWidth: 240 }}
      >
        {DEPARTURE_LEAD_CHOICES.map((minutes) => (
          <MenuItem key={minutes} value={minutes}>
            {minutes} {minutes === 1 ? 'minute' : 'minutes'}
          </MenuItem>
        ))}
      </TextField>
      <FormControlLabel
        sx={{ display: 'flex', mt: 1 }}
        control={
          <Checkbox
            checked={preferences.sound}
            onChange={(e) => update({ ...preferences, sound: e.target.checked })}
          />
        }
        label={<Typography variant="body2">Play a tone with each alert</Typography>}
      />
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
        Alerts show for changes while EDCA is open, never for what was already true when the
        page loaded. A browser may hold the tone until the page has been tapped once.
      </Typography>
    </Box>
  );
};
