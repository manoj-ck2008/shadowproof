import { create } from 'zustand';
import { AppConfig, Case, CaseReport, CheckResult, Evidence, HealthStatus } from './types';
import { fetchConfig, fetchHealth } from './api';

export type Screen = 'picker' | 'results' | 'report';

let activeEventSource: EventSource | null = null;

function closeActiveStream() {
  if (activeEventSource) {
    activeEventSource.close();
    activeEventSource = null;
  }
}

interface AppState {
  screen: Screen;
  health: HealthStatus | null;
  config: AppConfig | null;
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
  config: null,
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
      const [h, cfg] = await Promise.all([
        fetchHealth(),
        fetchConfig().catch(() => null),
      ]);
      set({ health: h, config: cfg });
    } catch {
      // Ignore initial health check error
    }
  },

  setActiveCaseId: (caseId) => set({ activeCaseId: caseId }),

  resetToPicker: () => {
    closeActiveStream();
    set({
      screen: 'picker',
      activeCaseId: null,
      activeCase: null,
      evidence: [],
      results: [],
      report: null,
      streamState: 'idle',
      errorMessage: null,
    });
  },

  startAnalysis: (caseId: string) => {
    closeActiveStream();
    set({
      screen: 'results',
      activeCaseId: caseId,
      streamState: 'analyzing',
      results: [],
      report: null,
      errorMessage: null,
    });

    const eventSource = new EventSource(`/api/cases/${caseId}/analyze/stream`);
    activeEventSource = eventSource;

    eventSource.addEventListener('start', () => {
      // Stream started
    });

    eventSource.addEventListener('check', (e) => {
      if (activeEventSource !== eventSource) return;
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
      if (activeEventSource !== eventSource) return;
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
        closeActiveStream();
      }
    });

    eventSource.addEventListener('error', (e) => {
      if (activeEventSource !== eventSource) return;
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
      closeActiveStream();
    });
  },
}));
