import { Alert, Box, Divider, Paper, Typography } from '@mui/material';

import { useNow } from '../../hooks/useNow';
import { useLogisticsStore } from '../../stores/logisticsStore';
import { LogisticsTable, SuggestedOrders } from './LogisticsTable';
import { ShoppingExport } from './ShoppingExport';
import { carrierStatus, rateLine, tripsLine } from './logistics';

/** How often the hold's age is redrawn; it is shown to the minute. */
const AGE_TICK_MS = 30_000;

/**
 * The carrier against the system's need, what to buy, trips left and the
 * session's rate (REQUIREMENTS.md features 1 to 4 and 6).
 *
 * Reads the logistics store only; useSystemLogistics in App keeps it current.
 */
export const LogisticsPanel = () => {
  const { logistics, error } = useLogisticsStore();
  const now = useNow(AGE_TICK_MS);

  if (error) {
    return (
      <Alert severity="warning" sx={{ mt: 2 }}>
        {error}
      </Alert>
    );
  }
  if (!logistics) {
    return null;
  }

  const holdKnown = Boolean(logistics.carrier?.hold_read_at);

  return (
    <Paper sx={{ p: 2, mt: 2 }}>
      <Typography variant="h6" gutterBottom>
        Carrier and deliveries
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
        {carrierStatus(logistics.carrier, now)}
      </Typography>
      <LogisticsTable rows={logistics.commodities} />
      {holdKnown && <SuggestedOrders rows={logistics.commodities} />}
      <ShoppingExport systemName={logistics.system_name} rows={logistics.commodities} />
      <Divider sx={{ my: 2 }} />
      <Box>
        <Typography variant="body2">{tripsLine(logistics.ship, logistics.trips_left)}</Typography>
        <Typography variant="body2">{rateLine(logistics.rate)}</Typography>
      </Box>
    </Paper>
  );
};
