import React, { useEffect } from 'react';
import { useAppStore } from './store';
import { Header } from './components/Header';
import { Footer } from './components/Footer';
import { CasePickerScreen } from './screens/CasePickerScreen';
import { ResultsScreen } from './screens/ResultsScreen';
import { ReportScreen } from './screens/ReportScreen';

export const App: React.FC = () => {
  const { screen, loadHealth } = useAppStore();

  useEffect(() => {
    loadHealth();
  }, [loadHealth]);

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Header />
      <main style={{ flex: 1 }}>
        {screen === 'picker' && <CasePickerScreen />}
        {screen === 'results' && <ResultsScreen />}
        {screen === 'report' && <ReportScreen />}
      </main>
      <Footer />
    </div>
  );
};

export default App;
