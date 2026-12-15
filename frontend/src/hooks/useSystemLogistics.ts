/**
 * Keeps the logistics answer for the selected system current.
 *
 * Fetches when the system changes and again whenever the backend reports new
 * journal data (the `edcaBackendChanged` event useLiveUpdates fires), which is
 * how the carrier panel stays current too. A reply for a system that is no
 * longer selected is dropped, so a slow request cannot overwrite a fast one.
 */

import { useEffect, useRef } from 'react';

import { api } from '../services/api';
import { useLogisticsStore } from '../stores/logisticsStore';
import { apiErrorDetail, apiErrorText } from '../utils/apiError';

const BACKEND_CHANGED_EVENT = 'edcaBackendChanged';

export function useSystemLogistics(currentSystem: string | null): void {
  const { setLogistics, setError } = useLogisticsStore();
  const selectedRef = useRef<string | null>(currentSystem);

  useEffect(() => {
    selectedRef.current = currentSystem;
    if (!currentSystem) {
      setLogistics(null);
      return;
    }

    const refresh = async () => {
      const asked = currentSystem;
      try {
        const answer = await api.getSystemLogistics(asked);
        if (selectedRef.current === asked) {
          setLogistics(answer);
        }
      } catch (error) {
        if (selectedRef.current === asked) {
          setError(
            apiErrorDetail(error) ||
              apiErrorText(error) ||
              'Could not read the carrier and delivery figures.',
          );
        }
      }
    };

    void refresh();
    const onChanged = () => {
      void refresh();
    };
    window.addEventListener(BACKEND_CHANGED_EVENT, onChanged);
    return () => window.removeEventListener(BACKEND_CHANGED_EVENT, onChanged);
  }, [currentSystem, setLogistics, setError]);
}
