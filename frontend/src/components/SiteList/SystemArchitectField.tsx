import { KeyboardEvent, useState } from 'react';
import { Box, Button, Chip, IconButton, TextField, Typography } from '@mui/material';
import { Edit } from '@mui/icons-material';

import { useSystemArchitect } from '../../hooks/useSystemArchitect';
import { useColonisationStore } from '../../stores/colonisationStore';

/** Commander names compared the way the commander reads them. */
const sameCommander = (a: string | null | undefined, b: string | null | undefined) => {
  if (!a || !b) return false;
  return a.trim().toLocaleLowerCase() === b.trim().toLocaleLowerCase();
};

/**
 * The architect line under the system name.
 *
 * The journal names no system architect. In a multi-commander setup the one
 * hauling is often not the one who claimed the system, so the name is typed
 * in once per system and kept by the backend. When nothing is recorded
 * and the app knows who is playing, one click records that commander.
 */
export const SystemArchitectField = ({ systemName }: { systemName: string }) => {
  const { architect, loaded, error, saving, save } = useSystemArchitect(systemName);
  const commander = useColonisationStore((state) => state.currentSystemInfo?.commander_name);
  const [draft, setDraft] = useState<string | null>(null);
  const editing = draft !== null;

  const commit = async () => {
    if (draft === null) return;
    if (await save(draft.trim() || null)) {
      setDraft(null);
    }
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      void commit();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      setDraft(null);
    }
  };

  return (
    <Box sx={{ mt: 0.5 }}>
      {editing ? (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <TextField
            size="small"
            label="Architect"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
            autoFocus
            disabled={saving}
            placeholder="Commander name; empty clears it"
          />
          <Button size="small" variant="contained" onClick={() => void commit()} disabled={saving}>
            Save
          </Button>
          <Button size="small" onClick={() => setDraft(null)} disabled={saving}>
            Cancel
          </Button>
        </Box>
      ) : (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Typography variant="body2" color="text.secondary">
            Architect:
          </Typography>
          {loaded && (
            <Typography variant="body2" color={architect ? 'text.primary' : 'text.secondary'}>
              {architect ?? 'Not recorded'}
            </Typography>
          )}
          {architect && sameCommander(architect, commander) && (
            <Chip label="you" size="small" color="primary" variant="outlined" />
          )}
          <IconButton
            size="small"
            aria-label="Edit architect"
            onClick={() => setDraft(architect ?? '')}
          >
            <Edit fontSize="inherit" />
          </IconButton>
          {loaded && !architect && commander && (
            <Button size="small" onClick={() => void save(commander)} disabled={saving}>
              I'm the architect
            </Button>
          )}
        </Box>
      )}
      {error && (
        <Typography variant="body2" color="error" sx={{ mt: 0.5 }}>
          {error}
        </Typography>
      )}
    </Box>
  );
};
