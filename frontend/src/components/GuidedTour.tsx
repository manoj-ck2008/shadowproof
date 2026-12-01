import React, { useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { ChevronLeft, ChevronRight, Compass, X } from 'lucide-react';
import { useAppStore } from '../store';

const TOUR_STEPS = [
  {
    title: '1. Physical Reality Precedes Paperwork',
    body: 'SHADOWPROOF never treats certificates or EXIF text in isolation. Every check compares two independently sourced facts, such as solar geometry vs camera clock, or net weight slips vs monthly electricity consumption.',
  },
  {
    title: '2. Strict Separation of Observation & Judgment',
    body: 'AI vision models and OCR engines are fallible sensors, never judges. They emit structured observations (shadow direction, weighbridge figures). Pure deterministic Python equations evaluate physical compatibility.',
  },
  {
    title: '3. Radical Epistemic Humility',
    body: 'Missing telemetry or unclear lighting produces an honest "info" status rather than silently coercing to "pass". Heuristic readings cap at "warn". No automated score ever serves as sole adjudication.',
  },
  {
    title: '4. Interactive Forensic Instruments',
    body: 'Click any Evidence photo to inspect full EXIF, Error Level Analysis heatmaps, SHA-256 & dihedral hashes, or log an Auditor Override. Use the 3-point Shadow Caliper and Mirror Studio directly inside finding cards.',
  },
  {
    title: '5. Offline, Portable & Cryptographically Signed',
    body: 'Every dossier hashes through RFC 8785 Canonical JSON (JCS) and signs with the operator Ed25519 key. Download a self-contained .spbundle.zip archive verifiable offline years later.',
  },
];

export const GuidedTour: React.FC = () => {
  const { tourOpen, setTourOpen } = useAppStore();
  const [stepIdx, setStepIdx] = useState(0);

  const current = TOUR_STEPS[stepIdx];

  return (
    <Dialog.Root open={tourOpen} onOpenChange={setTourOpen}>
      <Dialog.Portal>
        <Dialog.Overlay
          className="fixed inset-0 z-50"
          style={{ backgroundColor: 'rgba(3, 7, 18, 0.72)' }}
        />
        <Dialog.Content
          className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl border p-6 shadow-2xl"
          style={{
            backgroundColor: 'var(--bg-card)',
            borderColor: 'var(--border-strong)',
            color: 'var(--text-primary)',
          }}
        >
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-center gap-2">
              <Compass size={18} style={{ color: 'var(--accent)' }} />
              <Dialog.Title className="text-base font-bold">
                SHADOWPROOF Methodology Tour
              </Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close guided tour"
                className="rounded p-1 hover:opacity-75"
                style={{ color: 'var(--text-muted)' }}
              >
                <X size={16} />
              </button>
            </Dialog.Close>
          </div>

          <Dialog.Description className="mt-4 text-xs font-mono" style={{ color: 'var(--accent)' }}>
            Step {stepIdx + 1} of {TOUR_STEPS.length}
          </Dialog.Description>

          <h3 className="mt-1 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            {current.title}
          </h3>
          <p className="mt-2 text-sm leading-relaxed" style={{ color: 'var(--text-muted)' }}>
            {current.body}
          </p>

          <div className="mt-6 flex items-center justify-between">
            <button
              type="button"
              onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
              disabled={stepIdx === 0}
              className="btn-secondary text-xs disabled:opacity-40"
            >
              <ChevronLeft size={14} /> Previous
            </button>

            {stepIdx < TOUR_STEPS.length - 1 ? (
              <button
                type="button"
                onClick={() => setStepIdx((i) => Math.min(TOUR_STEPS.length - 1, i + 1))}
                className="btn-primary text-xs"
              >
                Next <ChevronRight size={14} />
              </button>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setStepIdx(0);
                  setTourOpen(false);
                }}
                className="btn-primary text-xs"
              >
                Finish Tour
              </button>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
