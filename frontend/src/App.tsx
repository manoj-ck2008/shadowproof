import React, { useEffect } from 'react';
import { AuthUnlockDialog } from './components/AuthUnlockDialog';
import { Footer } from './components/Footer';
import { GuidedTour } from './components/GuidedTour';
import { Header } from './components/Header';
import { QueueSidebar } from './components/QueueSidebar';
import { EvidenceInspectorDrawer } from './components/instruments/EvidenceInspectorDrawer';
import { useAppStore } from './store';
import { CapturePwaScreen } from './screens/CapturePwaScreen';
import { CasePickerScreen } from './screens/CasePickerScreen';
import { ReportScreen } from './screens/ReportScreen';
import { ResultsScreen } from './screens/ResultsScreen';

export const App: React.FC = () => {
  const { screen, loadHealth } = useAppStore();

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  return (
    <div
      className="flex min-h-screen flex-col"
      style={{ backgroundColor: 'var(--bg-app)', color: 'var(--text-primary)' }}
    >
      <Header />

      <div className="flex flex-1 flex-col lg:flex-row">
        {screen !== 'capture' && <QueueSidebar />}

        <main className="min-w-0 flex-1 px-4 py-6 sm:px-6">
          {screen === 'picker' && <CasePickerScreen />}
          {screen === 'results' && <ResultsScreen />}
          {screen === 'report' && <ReportScreen />}
          {screen === 'capture' && <CapturePwaScreen />}
        </main>
      </div>

      <Footer />
      <EvidenceInspectorDrawer />
      <GuidedTour />
      <AuthUnlockDialog />
    </div>
  );
};

export default App;
