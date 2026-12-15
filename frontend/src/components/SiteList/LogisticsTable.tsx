import {
  Box,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import type { CommodityLogistics } from '../../types/logistics';
import { suggestedOrders, tonnes } from './logistics';

/** What an unknown carrier figure reads as; never a zero (FR-005, FR-008). */
const UNKNOWN = 'unknown';

const figure = (value: number | null): string => (value === null ? UNKNOWN : tonnes(value));

/** Each needed commodity against the carrier (FR-002, FR-004). */
export const LogisticsTable = ({ rows }: { rows: CommodityLogistics[] }) => {
  if (rows.length === 0) {
    return (
      <Typography variant="body2" color="text.secondary">
        Nothing is left to deliver in this system.
      </Typography>
    );
  }
  return (
    <Table size="small" aria-label="carrier against need">
      <TableHead>
        <TableRow>
          <TableCell>Commodity</TableCell>
          <TableCell align="right">Still needed</TableCell>
          <TableCell align="right">On carrier</TableCell>
          <TableCell align="right">Short</TableCell>
          <TableCell align="right">Surplus</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.commodity_name}>
            <TableCell>{row.commodity_name_localised}</TableCell>
            <TableCell align="right">{tonnes(row.system_need)}</TableCell>
            <TableCell align="right">{figure(row.carrier_stock)}</TableCell>
            <TableCell align="right">{figure(row.shortfall)}</TableCell>
            <TableCell align="right">{row.surplus ? tonnes(row.surplus) : ''}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
};

/**
 * What to buy for the carrier, largest shortfall first (FR-010 to FR-013).
 *
 * Only shown with a hold reading: with stock unknown there is no shortfall,
 * and "the carrier holds everything" would then be a claim nobody measured.
 */
export const SuggestedOrders = ({ rows }: { rows: CommodityLogistics[] }) => {
  const orders = suggestedOrders(rows);
  return (
    <Box sx={{ mt: 2 }}>
      <Typography variant="subtitle1" fontWeight="medium">
        Suggested carrier buy orders
      </Typography>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
        Suggestions only: orders are placed in game.
      </Typography>
      {orders.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          The carrier holds everything this system needs.
        </Typography>
      ) : (
        orders.map((order) => (
          <Typography key={order.commodity} variant="body2" sx={{ mb: 0.5 }}>
            <strong>{order.commodity}</strong>: {tonnes(order.shortfall)}
            {order.ordered !== null && (
              <Box component="span" sx={{ color: 'text.secondary' }}>
                {' '}
                (order open: {tonnes(order.ordered)}; {tonnes(order.notYetOrdered)} not yet
                ordered)
              </Box>
            )}
          </Typography>
        ))
      )}
    </Box>
  );
};
