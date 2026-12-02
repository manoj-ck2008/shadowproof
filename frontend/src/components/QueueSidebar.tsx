import React, { useRef, useState } from 'react';
import { ArrowLeftRight, FolderUp, Layers, Plus, RefreshCw } from 'lucide-react';
import { importCaseZip } from '../api';
import { useAppStore } from '../store';

export const QueueSidebar: React.FC = () => {
  const {
    casesQueue,
    activeCaseId,
    config,
    openExistingCase,
    resetToPicker,
    startAnalysis,
    startCompareAB,
    loadQueue,
  } = useAppStore();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState<string | null>(null);

  const handleZipChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    setImportError(null);
    try {
      const defaultProfile = config?.profiles?.[0]?.profile_id || 'ewaste_cpcb_in';
      const res = await importCaseZip(file, defaultProfile);
      await loadQueue();
      startAnalysis(res.case_id);
    } catch (err: any) {
      setImportError(err?.message || 'ZIP import failed');
    } finally {
      setImporting(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const bandClass = (band?: string | null) => {
    if (band === 'HIGH') return 'badge badge-fail';
    if (band === 'REVIEW') return 'badge badge-warn';
    if (band === 'LOW') return 'badge badge-pass';
    return 'badge badge-info';
  };

  return (
    <aside
      className="no-print flex w-full flex-col border-b lg:w-72 lg:shrink-0 lg:border-b-0 lg:border-r"
      style={{
        backgroundColor: 'var(--bg-header)',
        borderColor: 'var(--border-subtle)',
      }}
      aria-label="Case queue and quick actions"
    >
      <div className="flex flex-col gap-2 border-b p-3" style={{ borderColor: 'var(--border-subtle)' }}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
            <Layers size={13} /> Case Queue ({casesQueue.length})
          </div>
          <button
            type="button"
            onClick={() => void loadQueue()}
            className="btn-secondary"
            style={{ padding: '4px 6px' }}
            title="Refresh queue"
            aria-label="Refresh case queue"
          >
            <RefreshCw size={12} />
          </button>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={resetToPicker}
            className="btn-secondary justify-center text-xs"
            style={{ padding: '6px 8px' }}
          >
            <Plus size={13} /> New Audit
          </button>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={importing}
            className="btn-secondary justify-center text-xs"
            style={{ padding: '6px 8px' }}
          >
            <FolderUp size={13} /> {importing ? 'Importing…' : 'Import .zip'}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".zip,application/zip"
            className="hidden"
            onChange={handleZipChange}
            aria-label="Import case ZIP archive"
          />
        </div>

        <button
          type="button"
          onClick={() => void startCompareAB()}
          className="btn-primary w-full justify-center text-xs"
          style={{ padding: '7px 10px' }}
        >
          <ArrowLeftRight size={13} /> Compare Case A vs Case B
        </button>

        {importError && (
          <div
            className="rounded border px-2 py-1 text-[11px]"
            style={{
              backgroundColor: 'var(--status-fail-bg)',
              borderColor: 'var(--status-fail-border)',
              color: 'var(--status-fail)',
            }}
          >
            {importError}
          </div>
        )}
      </div>

      <div className="flex max-h-56 flex-col gap-1.5 overflow-y-auto p-2.5 lg:max-h-[calc(100vh-220px)]">
        {casesQueue.length === 0 ? (
          <div className="p-3 text-center text-xs" style={{ color: 'var(--text-muted)' }}>
            No evaluated cases yet. Load Case A, Case B, or import a bundle to begin.
          </div>
        ) : (
          casesQueue.map((item) => {
            const isSelected = item.case.id === activeCaseId;
            return (
              <button
                key={item.case.id}
                type="button"
                onClick={() => void openExistingCase(item.case.id)}
                className="flex flex-col gap-1 rounded-lg border p-2.5 text-left transition-colors"
                style={{
                  backgroundColor: isSelected ? 'var(--bg-card-subtle)' : 'var(--bg-card)',
                  borderColor: isSelected ? 'var(--accent)' : 'var(--border-subtle)',
                }}
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="truncate text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                    {item.case.name}
                  </span>
                  <span className={bandClass(item.band)} style={{ fontSize: '10px', padding: '1px 6px' }}>
                    {item.band || 'PENDING'}
                  </span>
                </div>
                <div className="flex items-center justify-between text-[11px]" style={{ color: 'var(--text-muted)' }}>
                  <span className="truncate">{item.case.recycler}</span>
                  <span className="font-mono">
                    {item.band
                      ? `${item.material_inconsistencies ?? 0}F · ${item.warnings ?? 0}W`
                      : 'Unanalyzed'}
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
};
