import { create } from 'zustand';
import {
  AppConfig,
  Case,
  CaseListItem,
  CaseReport,
  CheckResult,
  Evidence,
  HealthStatus,
} from './types';
import {
  apiFetch,
  fetchCaseReport,
  fetchCasesList,
  fetchConfig,
  fetchHealth,
  loadDemoCase,
  setAuthRequiredHandler,
} from './api';

export type Screen = 'picker' | 'results' | 'report' | 'capture';
export type InspectorTab = 'summary' | 'exif' | 'c2pa' | 'ela' | 'override' | 'hashes';

let activeEventSource: EventSource | null = null;

function closeActiveStream() {
  if (activeEventSource) {
    activeEventSource.close();
    activeEventSource = null;
  }
}

function initialScreenFromLocation(): Screen {
  if (typeof window === 'undefined') return 'picker';
  const path = window.location.pathname || '';
  const hash = window.location.hash || '';
  if (path.endsWith('/capture') || hash.includes('capture')) {
    return 'capture';
  }
  return 'picker';
}

interface AppState {
  screen: Screen;
  previousScreen: Screen;
  authPromptOpen: boolean;
  health: HealthStatus | null;
  config: AppConfig | null;
  casesQueue: CaseListItem[];
  activeCaseId: string | null;
  activeCase: Case | null;
  evidence: Evidence[];
  results: CheckResult[];
  report: CaseReport | null;
  compareReport: CaseReport | null;
  compareMode: boolean;
  streamState: 'idle' | 'analyzing' | 'done' | 'error';
  errorMessage: string | null;

  inspectedEvidenceId: string | null;
  inspectorTab: InspectorTab;
  tourOpen: boolean;
  activePillarFilter: string | null;

  setScreen: (screen: Screen) => void;
  setAuthPromptOpen: (open: boolean) => void;
  exitCapture: () => void;
  loadHealth: () => Promise<void>;
  loadQueue: () => Promise<void>;
  setActiveCaseId: (caseId: string) => void;
  openExistingCase: (caseId: string) => Promise<void>;
  startAnalysis: (caseId: string) => void;
  startCompareAB: () => Promise<void>;
  clearCompare: () => void;
  applyReportUpdate: (report: CaseReport) => void;
  openInspector: (evidenceId: string, tab?: InspectorTab) => void;
  closeInspector: () => void;
  setInspectorTab: (tab: InspectorTab) => void;
  setTourOpen: (open: boolean) => void;
  setActivePillarFilter: (pillar: string | null) => void;
  resetToPicker: () => void;
}

export const useAppStore = create<AppState>((set, get) => ({
  screen: initialScreenFromLocation(),
  previousScreen: 'picker',
  authPromptOpen: false,
  health: null,
  config: null,
  casesQueue: [],
  activeCaseId: null,
  activeCase: null,
  evidence: [],
  results: [],
  report: null,
  compareReport: null,
  compareMode: false,
  streamState: 'idle',
  errorMessage: null,

  inspectedEvidenceId: null,
  inspectorTab: 'summary',
  tourOpen: false,
  activePillarFilter: null,

  setScreen: (screen) =>
    set((state) => ({
      previousScreen: state.screen === 'capture' ? state.previousScreen : state.screen,
      screen,
    })),

  setAuthPromptOpen: (open) => set({ authPromptOpen: open }),

  exitCapture: () =>
    set((state) => ({
      screen: state.previousScreen === 'capture' ? 'picker' : state.previousScreen,
    })),

  loadHealth: async () => {
    try {
      const [h, cfg, queue] = await Promise.all([
        fetchHealth(),
        fetchConfig().catch(() => null),
        fetchCasesList().catch(() => []),
      ]);
      set({ health: h, config: cfg, casesQueue: queue });
    } catch {
      // Ignore initial startup fetch error
    }
  },

  loadQueue: async () => {
    try {
      const queue = await fetchCasesList();
      set({ casesQueue: queue });
    } catch {
      // Ignore transient queue error
    }
  },

  setActiveCaseId: (caseId) => set({ activeCaseId: caseId }),

  openExistingCase: async (caseId: string) => {
    closeActiveStream();
    try {
      const reportData = await fetchCaseReport(caseId);
      set({
        screen: 'results',
        activeCaseId: caseId,
        activeCase: reportData.case,
        evidence: reportData.evidence,
        results: reportData.results,
        report: reportData,
        streamState: 'done',
        errorMessage: null,
        compareMode: false,
        compareReport: null,
        inspectedEvidenceId: null,
      });
    } catch {
      get().startAnalysis(caseId);
    }
  },

  applyReportUpdate: (reportData: CaseReport) => {
    set({
      report: reportData,
      activeCase: reportData.case,
      evidence: reportData.evidence,
      results: reportData.results,
      streamState: 'done',
    });
    void get().loadQueue();
  },

  openInspector: (evidenceId, tab = 'summary') =>
    set({ inspectedEvidenceId: evidenceId, inspectorTab: tab }),

  closeInspector: () => set({ inspectedEvidenceId: null }),

  setInspectorTab: (tab) => set({ inspectorTab: tab }),

  setTourOpen: (open) => set({ tourOpen: open }),

  setActivePillarFilter: (pillar) => set({ activePillarFilter: pillar }),

  clearCompare: () => set({ compareMode: false, compareReport: null }),

  startCompareAB: async () => {
    closeActiveStream();
    set({
      screen: 'results',
      streamState: 'analyzing',
      compareMode: true,
      compareReport: null,
      errorMessage: null,
    });
    try {
      const [idA, idB] = await Promise.all([loadDemoCase('caseA'), loadDemoCase('caseB')]);
      const [resA, resB] = await Promise.all([
        apiFetch(`/api/cases/${idA}/analyze`, { method: 'POST' }),
        apiFetch(`/api/cases/${idB}/analyze`, { method: 'POST' }),
      ]);
      if (!resA.ok || !resB.ok) throw new Error('Compare analysis failed');
      const [repA, repB]: [CaseReport, CaseReport] = await Promise.all([
        resA.json(),
        resB.json(),
      ]);
      set({
        activeCaseId: repA.case.id,
        activeCase: repA.case,
        evidence: repA.evidence,
        results: repA.results,
        report: repA,
        compareReport: repB,
        compareMode: true,
        streamState: 'done',
      });
      void get().loadQueue();
    } catch (err: any) {
      set({
        streamState: 'error',
        errorMessage: err?.message || 'Comparison failed',
        compareMode: false,
      });
    }
  },

  resetToPicker: () => {
    closeActiveStream();
    set({
      screen: 'picker',
      activeCaseId: null,
      activeCase: null,
      evidence: [],
      results: [],
      report: null,
      compareReport: null,
      compareMode: false,
      streamState: 'idle',
      errorMessage: null,
      inspectedEvidenceId: null,
      activePillarFilter: null,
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
      compareReport: null,
      compareMode: false,
      errorMessage: null,
      inspectedEvidenceId: null,
      activePillarFilter: null,
    });

    const eventSource = new EventSource(`/api/cases/${caseId}/analyze/stream`, { withCredentials: true });
    activeEventSource = eventSource;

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
        void get().loadQueue();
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
        const parsed = JSON.parse((e as MessageEvent).data);
        if (parsed.message) errMsg = parsed.message;
      } catch {}

      if (get().streamState !== 'done') {
        set({ streamState: 'error', errorMessage: errMsg });
      }
      closeActiveStream();
    });
  },
}));

setAuthRequiredHandler(() => {
  useAppStore.getState().setAuthPromptOpen(true);
});
