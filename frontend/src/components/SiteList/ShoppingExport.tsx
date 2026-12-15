import { useState } from 'react';
import { Box, Button, Typography } from '@mui/material';
import type { CommodityLogistics } from '../../types/logistics';
import { shoppingCsv, shoppingText } from './logistics';

const CSV_TYPE = 'text/csv;charset=utf-8';

/** A file name safe on every platform, from the system name. */
const csvFileName = (systemName: string): string =>
  `edca-${systemName.replace(/[^A-Za-z0-9-]+/g, '-')}-shopping-list.csv`;

const saveCsv = (systemName: string, rows: CommodityLogistics[]) => {
  const url = URL.createObjectURL(new Blob([shoppingCsv(rows)], { type: CSV_TYPE }));
  const link = document.createElement('a');
  link.href = url;
  link.download = csvFileName(systemName);
  link.click();
  URL.revokeObjectURL(url);
};

/**
 * Copy the list as text or save it as CSV (FR-060 to FR-062).
 *
 * The clipboard needs a secure context, which the usual plain-HTTP address on
 * a tablet is not; when it is refused, the page says so and points at Save CSV
 * rather than failing silently.
 */
export const ShoppingExport = ({
  systemName,
  rows,
}: {
  systemName: string;
  rows: CommodityLogistics[];
}) => {
  const [note, setNote] = useState<string | null>(null);

  const copy = async () => {
    try {
      if (!navigator.clipboard) {
        throw new Error('no clipboard');
      }
      await navigator.clipboard.writeText(shoppingText(rows));
      setNote('Copied.');
    } catch {
      setNote('This browser refused clipboard access here. Use Save CSV instead.');
    }
  };

  return (
    <Box sx={{ mt: 2, display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
      <Button size="small" variant="outlined" onClick={() => void copy()} disabled={!rows.length}>
        Copy
      </Button>
      <Button
        size="small"
        variant="outlined"
        onClick={() => saveCsv(systemName, rows)}
        disabled={!rows.length}
      >
        Save CSV
      </Button>
      {note && (
        <Typography variant="caption" color="text.secondary" role="status">
          {note}
        </Typography>
      )}
    </Box>
  );
};
