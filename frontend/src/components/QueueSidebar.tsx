import React, { useMemo, useRef, useState } from 'react';
import {
  ArrowLeftRight,
  ChevronDown,
  ChevronUp,
  FolderUp,
  Layers,
  Plus,
  RefreshCw,
  Search,
} from 'lucide-react';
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
  const [mobileOpen, setMobileOpen] = useState(false);
  const [query, setQuery] = useState('');

  const filteredQueue = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return casesQueue;
    return casesQueue.filter(
      (item) =>
        item.case.name.toLowerCase().includes(q) ||
        item.case.recycler.toLowerCase().includes(q) ||
        item.case.id.toLowerCase().includes(q)
    );
  }, [casesQueue, query]);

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
      setMobileOpen(false);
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

  const formatShortId = (id: string) => (id.length > 14 ? id.slice(-6) : id);
  const formatShortDate = (iso?: string) => {
    if (!iso) return '';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  };

  return (
    <aside
      className="no-print flex w-full flex-col border-b lg:sticky lg:top-14 lg:h-[calc(100vh-3.5rem)] lg:w-72 lg:shrink-0 lg:border-b-0 lg:border-r"
      style={{
        backgroundColor: 'var(--bg-header)',
        borderColor: 'var(--border-subtle)',
      }}
      aria-label="Case queue and quick actions"
    >
      {/* Mobile collapsible toggle bar */}
      <button
        type="button"
        onClick={() => setMobileOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-2.5 text-left lg:hidden"
        aria-expanded={mobileOpen}
      >
        <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
          <Layers size={13} /> Case Queue ({casesQueue.length})
        </span>
        {mobileOpen ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
      </button>

      <div className={`${mobileOpen ? 'flex' : 'hidden'} flex-col lg:flex lg:min-h-0 lg:flex-1`}>
        <div className="flex flex-col gap-2 border-b p-3" style={{ borderColor: 'var(--border-subtle)' }}>
          <div className="hidden items-center justify-between lg:flex">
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
              onClick={() => {
                resetToPicker();
                setMobileOpen(false);
              }}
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
            onClick={() => {
              void startCompareAB();
              setMobileOpen(false);
            }}
            className="btn-secondary w-full justify-center text-xs"
            style={{ padding: '6px 10px' }}
          >
            <ArrowLeftRight size={13} /> Compare A vs B
          </button>

          <div className="relative">
            <Search
              size={12}
              className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2"
              style={{ color: 'var(--text-dim)' }}
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter cases…"
              aria-label="Filter cases in queue"
              className="w-full py-1.5 pl-7 pr-2 text-xs"
              style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-subtle)' }}
            />
          </div>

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

        <div className="flex max-h-64 flex-col gap-1.5 overflow-y-auto p-2.5 lg:max-h-none lg:flex-1">
          {filteredQueue.length === 0 ? (
            <div className="p-3 text-center text-xs" style={{ color: 'var(--text-muted)' }}>
              {casesQueue.length === 0
                ? 'No evaluated cases yet. Load a calibration bundle or import a zip archive.'
                : 'No cases match your filter.'}
            </div>
          ) : (
            filteredQueue.map((item) => {
              const isSelected = item.case.id === activeCaseId;
              return (
                <button
                  key={item.case.id}
                  type="button"
                  onClick={() => {
                    void openExistingCase(item.case.id);
                    setMobileOpen(false);
                  }}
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
                    <span className={bandClass(item.band)} style={{ fontSize: '10px', padding: '1px 5px' }}>
                      {item.band || 'PENDING'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2 text-[11px]" style={{ color: 'var(--text-muted)' }}>
                    <span className="min-w-0 truncate">{item.case.recycler}</span>
                    <span className="shrink-0 whitespace-nowrap font-mono">
                      {item.band
                        ? `${item.material_inconsistencies ?? 0}F · ${item.warnings ?? 0}W`
                        : 'Pending'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2 font-mono text-[10px]" style={{ color: 'var(--text-dim)' }}>
                    <span>#{formatShortId(item.case.id)}</span>
                    <span>{formatShortDate(item.case.created_at)}</span>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>
    </aside>
  );
};
