import React, { useEffect, useState } from 'react';
import { Moon, Sun } from 'lucide-react';

export type ThemeMode = 'dark' | 'light';

export const ThemeToggle: React.FC = () => {
  const [theme, setTheme] = useState<ThemeMode>(() => {
    try {
      const saved = localStorage.getItem('shadowproof_theme');
      if (saved === 'light' || saved === 'dark') return saved;
    } catch {}
    return 'dark';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('shadowproof_theme', theme);
    } catch {}
  }, [theme]);

  const toggle = () => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
      title={theme === 'dark' ? 'Switch to Archival Dossier (Light)' : 'Switch to Forensic Lab (Dark)'}
      className="btn-secondary no-print"
      style={{ padding: '6px 10px' }}
    >
      {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
      <span style={{ fontSize: '12px' }}>{theme === 'dark' ? 'Dossier' : 'Lab'}</span>
    </button>
  );
};
