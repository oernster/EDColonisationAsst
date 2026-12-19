/**
 * The architect recorded for one system, kept current, with a way to save it.
 *
 * Fetches when the system changes and again whenever the backend reports a
 * change (the `edcaBackendChanged` event useLiveUpdates fires), which is how a
 * save made in another window shows up here. A reply for a system no longer
 * shown is dropped, so a slow request cannot overwrite a fast one.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { api } from '../services/api';
import { apiErrorDetail, apiErrorText } from '../utils/apiError';

const BACKEND_CHANGED_EVENT = 'edcaBackendChanged';

export interface SystemArchitectState {
  architect: string | null;
  /** False until the first answer for this system arrives. */
  loaded: boolean;
  error: string | null;
  saving: boolean;
  /** Save `architect` (null or blank clears it); resolves true when saved. */
  save: (architect: string | null) => Promise<boolean>;
}

const explain = (error: unknown, fallback: string): string =>
  apiErrorDetail(error) || apiErrorText(error) || fallback;

export function useSystemArchitect(systemName: string): SystemArchitectState {
  const [architect, setArchitect] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const shownRef = useRef(systemName);

  useEffect(() => {
    shownRef.current = systemName;
    setArchitect(null);
    setLoaded(false);
    setError(null);

    const refresh = async () => {
      const asked = systemName;
      try {
        const answer = await api.getSystemArchitect(asked);
        if (shownRef.current === asked) {
          setArchitect(answer.architect);
          setLoaded(true);
        }
      } catch (caught) {
        if (shownRef.current === asked) {
          setError(explain(caught, 'Could not read the recorded architect.'));
        }
      }
    };

    void refresh();
    const onChanged = () => {
      void refresh();
    };
    window.addEventListener(BACKEND_CHANGED_EVENT, onChanged);
    return () => window.removeEventListener(BACKEND_CHANGED_EVENT, onChanged);
  }, [systemName]);

  const save = useCallback(
    async (next: string | null): Promise<boolean> => {
      const asked = systemName;
      setSaving(true);
      setError(null);
      try {
        const answer = await api.setSystemArchitect(asked, next);
        if (shownRef.current === asked) {
          setArchitect(answer.architect);
          setLoaded(true);
        }
        return true;
      } catch (caught) {
        if (shownRef.current === asked) {
          setError(explain(caught, 'The architect could not be saved.'));
        }
        return false;
      } finally {
        setSaving(false);
      }
    },
    [systemName],
  );

  return { architect, loaded, error, saving, save };
}
