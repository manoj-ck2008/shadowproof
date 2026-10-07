import { create } from 'zustand';
import { Case, CaseReport, CheckResult, Evidence, HealthStatus } from './types';
import { fetchHealth } from './api';

export type Screen = 'picker' | 'results' | 'report';

interface AppState {
  screen: Screen;
  health: HealthStatus | null;
  activeCaseId: string | null;
  activeCase: Case | null;
  evidence: Evidence[];
  results: CheckResult[];
  report: CaseReport | null;
  streamState: 'idle' | 'analyzing' | 'done' | 'error';
  errorMessage: string | null;

  // Actions
  setScreen: (screen: Screen) => void;
  loadHealth: () => Promise<void>;
  setActiveCaseId: (caseId: string) => void;
  startAnalysis: (caseId: string) => void;
  resetToPicker: () => void;
}

export const useAppStore = create<AppState>((set, get) => ({
  screen: 'picker',
  health: null,
  activeCaseId: null,
  activeCase: null,
  evidence: [],
  results: [],
  report: null,
  streamState: 'idle',
  errorMessage: null,

  setScreen: (screen) => set({ screen }),

  loadHealth: async () => {
    try {
      const h = await fetchHealth();
      set({ health: h });
    } catch {
      // Ignore initial health check error
    }
  },

  setActiveCaseId: (caseId) => set({ activeCaseId: caseId }),

  resetToPicker: () =>
    set({
      screen: 'picker',
      activeCaseId: null,
      activeCase: null,
      evidence: [],
      results: [],
      report: null,
      streamState: 'idle',
      errorMessage: null,
    }),

  startAnalysis: (caseId: string) => {
    set({
      screen: 'results',
      activeCaseId: caseId,
      streamState: 'analyzing',
      results: [],
      report: null,
      errorMessage: null,
    });

    const eventSource = new EventSource(`/api/cases/${caseId}/analyze/stream`);

    eventSource.addEventListener('start', () => {
      // Stream started
    });

    eventSource.addEventListener('check', (e) => {
      try {
        const payload = JSON.parse(e.data);
        const incomingResults: CheckResult[] = payload.results || [];
        set((state) => ({
          results: [...state.results, ...incomingResults],
        }));
      } catch (err) {
        console.error('Failed to parse check event', err);
      }
    });

    eventSource.addEventListener('summary', () => {
      // Summary received
    });

    eventSource.addEventListener('done', (e) => {
      try {
        const reportData: CaseReport = JSON.parse(e.data);
        set({
          report: reportData,
          activeCase: reportData.case,
          evidence: reportData.evidence,
          results: reportData.results,
          streamState: 'done',
        });
      } catch (err) {
        console.error('Failed to parse done event', err);
      } finally {
        eventSource.close();
      }
    });

    eventSource.addEventListener('error', (e) => {
      let errMsg = 'Connection closed or analysis error occurred';
      try {
        // SSE error event data if provided
        const parsed = JSON.parse((e as MessageEvent).data);
        if (parsed.message) errMsg = parsed.message;
      } catch {}

      // If already done, ignore close error
      if (get().streamState !== 'done') {
        set({ streamState: 'error', errorMessage: errMsg });
      }
      eventSource.close();
    });
  },
}));
