import React, { useState } from 'react';
import { ArrowLeft, Camera, Download, MapPin, Play, ShieldCheck } from 'lucide-react';
import { createCase, uploadEvidence } from '../api';
import { useAppStore } from '../store';

function localOffsetIso(): string {
  const now = new Date();
  const offMin = -now.getTimezoneOffset();
  const sign = offMin >= 0 ? '+' : '-';
  const abs = Math.abs(offMin);
  const hh = String(Math.floor(abs / 60)).padStart(2, '0');
  const mm = String(abs % 60).padStart(2, '0');
  const pad2 = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}T${pad2(
    now.getHours()
  )}:${pad2(now.getMinutes())}:${pad2(now.getSeconds())}${sign}${hh}:${mm}`;
}

async function sha256Hex(buf: ArrayBuffer): Promise<string> {
  const hash = await crypto.subtle.digest('SHA-256', buf);
  return Array.from(new Uint8Array(hash))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

async function signManifestEcdsa(payloadJson: string): Promise<{ signatureB64: string; pubJwk: JsonWebKey }> {
  const kp = await crypto.subtle.generateKey(
    { name: 'ECDSA', namedCurve: 'P-256' },
    true,
    ['sign', 'verify']
  );
  const encoded = new TextEncoder().encode(payloadJson);
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, kp.privateKey, encoded);
  const signatureB64 = btoa(String.fromCharCode(...new Uint8Array(sig)));
  const pubJwk = await crypto.subtle.exportKey('jwk', kp.publicKey);
  return { signatureB64, pubJwk };
}

export const CapturePwaScreen: React.FC = () => {
  const { startAnalysis, loadQueue, exitCapture } = useAppStore();

  const [photo, setPhoto] = useState<File | null>(null);
  const [coords, setCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [geoMsg, setGeoMsg] = useState<string>('Location not sampled yet');
  const [recycler, setRecycler] = useState('Field Site Inspection');
  const [manifest, setManifest] = useState<Record<string, any> | null>(null);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const sampleLocation = () => {
    if (!navigator.geolocation) {
      setGeoMsg('Geolocation API unavailable in this browser');
      return;
    }
    setGeoMsg('Sampling device GPS…');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCoords({ lat: pos.coords.latitude, lon: pos.coords.longitude });
        setGeoMsg(
          `Locked: ${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)} (±${Math.round(
            pos.coords.accuracy
          )}m)`
        );
      },
      (err) => setGeoMsg(`GPS unavailable: ${err.message}`),
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const handlePhotoSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setPhoto(file);
    const buf = await file.arrayBuffer();
    const digest = await sha256Hex(buf);
    const claim = {
      schema: 'shadowproof.capture.v1',
      filename: file.name,
      sha256: digest,
      captured_local: localOffsetIso(),
      coords,
      recycler,
    };
    const canonical = JSON.stringify(claim);
    const { signatureB64, pubJwk } = await signManifestEcdsa(canonical);
    setManifest({ claim, signature_b64: signatureB64, algorithm: 'ECDSA-P256-SHA256', public_jwk: pubJwk });
  };

  const downloadManifest = () => {
    if (!manifest) return;
    const blob = new Blob([JSON.stringify(manifest, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `capture_${Date.now()}.shadowproof-claim.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const submitCaptureToAudit = async () => {
    if (!photo) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      const created = await createCase({
        name: `Field Capture (${photo.name})`,
        recycler,
        plant_lat: coords?.lat ?? 0,
        plant_lon: coords?.lon ?? 0,
        capacity_t_per_month: 0,
        claimed_monthly_t: 0,
        claimed_bundle_t: 0,
        period: new Date().toISOString().slice(0, 7),
        profile_id: 'generic_field_audit',
      });
      await uploadEvidence(created.id, [photo], ['photo'], ['yard']);
      await loadQueue();
      startAnalysis(created.id);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to submit capture to audit pipeline');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex items-center">
        <button type="button" onClick={exitCapture} className="btn-secondary text-xs">
          <ArrowLeft size={14} /> Back
        </button>
      </div>

      <section className="card space-y-4 p-6">
        <div className="flex items-center gap-2.5">
          <Camera size={20} style={{ color: 'var(--accent)' }} />
          <div>
            <h1 className="text-lg font-bold" style={{ color: 'var(--text-primary)' }}>
              Cryptographic Field Capture Workbench
            </h1>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              Captures site photography offline, attaches local wall-clock &amp; GPS coordinates, computes
              WebCrypto SHA-256 digest, and signs an ECDSA P-256 claim envelope.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block text-xs">
            <span className="mb-1 block font-semibold">Facility / Site Label</span>
            <input
              type="text"
              value={recycler}
              onChange={(e) => setRecycler(e.target.value)}
              className="h-9 w-full rounded border px-2.5 py-1.5"
              style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
            />
          </label>
          <div className="flex flex-col text-xs">
            <span className="mb-1 block font-semibold">Device GPS</span>
            <button type="button" onClick={sampleLocation} className="btn-secondary h-9 justify-center">
              <MapPin size={14} /> Lock Device GPS
            </button>
            <div className="mt-1 font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
              {geoMsg}
            </div>
          </div>
        </div>

        <label
          className="flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed p-6 text-center transition-colors hover:brightness-110"
          style={{ borderColor: 'var(--accent)', backgroundColor: 'var(--bg-inset)' }}
        >
          <Camera size={24} style={{ color: 'var(--accent)' }} />
          <span className="mt-2 text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
            Take or Select Field Photo
          </span>
          <span className="mt-1 text-[11px]" style={{ color: 'var(--text-muted)' }}>
            Computes WebCrypto SHA-256 &amp; ECDSA P-256 manifest locally
          </span>
          <input
            type="file"
            accept="image/*"
            capture="environment"
            onChange={handlePhotoSelect}
            className="hidden"
          />
        </label>

        {errorMsg && (
          <div
            className="rounded-lg border px-3 py-2 text-xs"
            style={{
              backgroundColor: 'var(--status-fail-bg)',
              borderColor: 'var(--status-fail-border)',
              color: 'var(--status-fail)',
            }}
          >
            {errorMsg}
          </div>
        )}

        {manifest && (
          <div className="space-y-3 rounded-lg border p-4" style={{ borderColor: 'var(--status-pass-border)', backgroundColor: 'var(--bg-inset)' }}>
            <div className="flex items-center gap-2 text-xs font-bold" style={{ color: 'var(--status-pass)' }}>
              <ShieldCheck size={16} /> Capture Signed Locally
            </div>
            <pre className="max-h-48 overflow-auto font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
              {JSON.stringify(manifest, null, 2)}
            </pre>
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={downloadManifest} className="btn-secondary text-xs">
                <Download size={14} /> Export Signed Claim JSON
              </button>
              <button type="button" onClick={submitCaptureToAudit} disabled={busy} className="btn-primary text-xs">
                <Play size={14} /> {busy ? 'Uploading…' : 'Send to Audit Pipeline'}
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
};
