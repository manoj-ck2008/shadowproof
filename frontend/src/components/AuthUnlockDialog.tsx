import React, { useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { KeyRound, X } from 'lucide-react';
import { createAuthSession } from '../api';
import { useAppStore } from '../store';

export const AuthUnlockDialog: React.FC = () => {
  const { authPromptOpen, setAuthPromptOpen, loadHealth } = useAppStore();
  const [apiKey, setApiKey] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!authPromptOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiKey.trim()) {
      setError('Enter the server API key to continue.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const ok = await createAuthSession(apiKey.trim());
      if (!ok) {
        setError('API key was rejected by the server.');
        return;
      }
      setApiKey('');
      setAuthPromptOpen(false);
      await loadHealth();
    } catch {
      setError('Unable to reach authentication endpoint.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog.Root open={authPromptOpen} onOpenChange={setAuthPromptOpen}>
      <Dialog.Portal>
        <Dialog.Overlay
          className="fixed inset-0 z-50"
          style={{ backgroundColor: 'rgba(3, 7, 18, 0.72)' }}
        />
        <Dialog.Content
          className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-xl border p-5 shadow-2xl"
          style={{
            backgroundColor: 'var(--bg-card)',
            borderColor: 'var(--border-strong)',
            color: 'var(--text-primary)',
          }}
        >
          <div className="flex items-start justify-between gap-3">
            <div>
              <Dialog.Title className="flex items-center gap-2 text-base font-bold">
                <KeyRound size={17} style={{ color: 'var(--accent)' }} />
                Server authentication required
              </Dialog.Title>
              <Dialog.Description className="mt-1 text-xs" style={{ color: 'var(--text-muted)' }}>
                This instance requires an API key. It is exchanged for an HttpOnly session cookie so
                streams, images, and PDF downloads stay authorized.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close authentication dialog"
                className="rounded p-1 hover:opacity-75"
                style={{ color: 'var(--text-muted)' }}
              >
                <X size={16} />
              </button>
            </Dialog.Close>
          </div>

          <form onSubmit={handleSubmit} className="mt-4 space-y-3">
            <label className="block text-xs">
              <span className="mb-1 block font-semibold">API key</span>
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="Enter SHADOWPROOF_API_KEY"
                autoComplete="current-password"
                className="w-full font-mono text-xs"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                required
              />
            </label>

            {error && (
              <div
                className="rounded border px-2.5 py-1.5 text-xs"
                style={{
                  backgroundColor: 'var(--status-fail-bg)',
                  borderColor: 'var(--status-fail-border)',
                  color: 'var(--status-fail)',
                }}
              >
                {error}
              </div>
            )}

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setAuthPromptOpen(false)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button type="submit" disabled={busy} className="btn-primary text-xs">
                {busy ? 'Unlocking…' : 'Unlock session'}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
