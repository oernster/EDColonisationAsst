import { create } from 'zustand';
import type { SystemLogistics } from '../types/logistics';

/**
 * The logistics answer for the selected system, shared by the shopping list
 * panel and the alerts. One fetcher writes it (useSystemLogistics, mounted
 * once in App); everything else only reads.
 */
interface LogisticsStore {
  logistics: SystemLogistics | null;
  error: string | null;
  setLogistics: (logistics: SystemLogistics | null) => void;
  setError: (error: string | null) => void;
}

export const useLogisticsStore = create<LogisticsStore>((set) => ({
  logistics: null,
  error: null,
  setLogistics: (logistics) => set({ logistics, error: null }),
  setError: (error) => set({ error }),
}));
