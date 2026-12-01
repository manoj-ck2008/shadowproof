import React, { useEffect, useState } from 'react';
import { useAppStore } from '../store';
import { fetchDemoCases, loadDemoCase, createCase, uploadEvidence } from '../api';
import { DemoCaseMeta } from '../types';
import { FileText, Camera } from 'lucide-react';

export const CasePickerScreen: React.FC = () => {
  const { startAnalysis } = useAppStore();
  const [demoCases, setDemoCases] = useState<DemoCaseMeta[]>([]);
  const [loadingKey, setLoadingKey] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'demo' | 'custom'>('demo');

  // Custom upload form states
  const [claimName, setClaimName] = useState('Custom EPR Claim Bundle');
  const [recycler, setRecycler] = useState('Universal Recovery Solutions');
  const [plantLat, setPlantLat] = useState('13.0287');
  const [plantLon, setPlantLon] = useState('77.5199');
  const [capacityMonthly, setCapacityMonthly] = useState('500.0');
  const [claimedMonthly, setClaimedMonthly] = useState('450.0');
  const [claimedBundle, setClaimedBundle] = useState('15.0');
  const [period, setPeriod] = useState('2026-09');
  const [photos, setPhotos] = useState<File[]>([]);
  const [slips, setSlips] = useState<File[]>([]);
  const [customUploading, setCustomUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    fetchDemoCases()
      .then((data) => setDemoCases(data))
      .catch((err) => console.error(err));
  }, []);

  const handleLoadDemo = async (key: string) => {
    setLoadingKey(key);
    setErrorMsg(null);
    try {
      const caseId = await loadDemoCase(key);
      startAnalysis(caseId);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to load demo case');
      setLoadingKey(null);
    }
  };

  const handleCustomSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (photos.length === 0 && slips.length === 0) {
      setErrorMsg('Please attach at least one photo or weighbridge slip.');
      return;
    }
    setCustomUploading(true);
    setErrorMsg(null);
    try {
      const created = await createCase({
        name: claimName,
        recycler: recycler,
        plant_lat: parseFloat(plantLat) || 13.0287,
        plant_lon: parseFloat(plantLon) || 77.5199,
        capacity_t_per_month: parseFloat(capacityMonthly) || 500.0,
        claimed_monthly_t: parseFloat(claimedMonthly) || 450.0,
        claimed_bundle_t: parseFloat(claimedBundle) || 15.0,
        period: period,
      });

      const allFiles = [...photos, ...slips];
      const kinds = [...photos.map(() => 'photo'), ...slips.map(() => 'slip')];
      await uploadEvidence(created.id, allFiles, kinds);

      startAnalysis(created.id);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to submit custom claim');
      setCustomUploading(false);
    }
  };

  return (
    <div style={{ maxWidth: '960px', margin: '40px auto', padding: '0 20px' }}>
      {/* Hero Headline */}
      <div style={{ textAlign: 'center', marginBottom: '40px' }}>
        <h1 style={{ fontSize: '32px', fontWeight: 700, marginBottom: '12px', color: '#ffffff' }}>
          Don't trust the certificate. Check the shadow.
        </h1>
        <p style={{ fontSize: '16px', color: 'var(--text-muted)', maxWidth: '680px', margin: '0 auto', lineHeight: 1.6 }}>
          Automated forensic cross-examination of e-waste EPR claims. Cross-checks photographic evidence, weighbridge slips, and reported tonnages against independent physical solar constraints, document arithmetic, and image reuse.
        </p>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '8px', borderBottom: '1px solid var(--border-subtle)', marginBottom: '32px' }}>
        <button
          onClick={() => setActiveTab('demo')}
          style={{
            padding: '12px 20px',
            fontWeight: 600,
            borderBottom: activeTab === 'demo' ? '2px solid #3b82f6' : '2px solid transparent',
            color: activeTab === 'demo' ? '#ffffff' : 'var(--text-muted)',
          }}
        >
          Pre-Loaded Audit Samples
        </button>
        <button
          onClick={() => setActiveTab('custom')}
          style={{
            padding: '12px 20px',
            fontWeight: 600,
            borderBottom: activeTab === 'custom' ? '2px solid #3b82f6' : '2px solid transparent',
            color: activeTab === 'custom' ? '#ffffff' : 'var(--text-muted)',
          }}
        >
          Upload Custom EPR Claim
        </button>
      </div>

      {errorMsg && (
        <div style={{
          backgroundColor: 'var(--status-fail-bg)',
          border: '1px solid var(--status-fail-border)',
          color: 'var(--status-fail)',
          padding: '12px 16px',
          borderRadius: 'var(--radius-md)',
          marginBottom: '24px',
          fontSize: '14px',
        }}>
          {errorMsg}
        </div>
      )}

      {/* Demo Cases Tab */}
      {activeTab === 'demo' && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px' }}>
          {demoCases.map((dc) => {
            const isCaseA = dc.key === 'caseA';
            const isLoading = loadingKey === dc.key;

            return (
              <div
                key={dc.key}
                style={{
                  backgroundColor: 'var(--bg-card)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '28px',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  boxShadow: 'var(--shadow-md)',
                }}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '12px' }}>
                    <span className="badge" style={{
                      backgroundColor: isCaseA ? 'rgba(239, 68, 68, 0.15)' : 'rgba(16, 185, 129, 0.15)',
                      color: isCaseA ? '#f87171' : '#34d399',
                    }}>
                      {isCaseA ? 'Audit Sample A' : 'Audit Sample B'}
                    </span>
                    <span style={{ fontSize: '12px', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
                      {dc.period || 'Period'}
                    </span>
                  </div>

                  <h3 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '8px', color: '#ffffff' }}>
                    {dc.name}
                  </h3>
                  <p style={{ fontSize: '14px', color: 'var(--text-muted)', marginBottom: '20px', lineHeight: 1.5 }}>
                    {dc.blurb}
                  </p>

                  <div style={{
                    backgroundColor: 'rgba(255, 255, 255, 0.03)',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-md)',
                    padding: '12px',
                    fontSize: '12px',
                    color: 'var(--text-muted)',
                    marginBottom: '24px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '4px',
                  }}>
                    <div><strong>Evidence Attached:</strong> {dc.photo_count ?? 0} site photos, {dc.slip_count ?? 0} weighbridge slips</div>
                    <div><strong>Declared Volume:</strong> {dc.declared_bundle_t != null ? `${dc.declared_bundle_t} tonnes bundle` : 'N/A'}</div>
                    <div><strong>Facility:</strong> {dc.recycler || 'Registered Facility'}</div>
                  </div>
                </div>

                <button
                  className="btn-primary"
                  disabled={isLoading}
                  onClick={() => handleLoadDemo(dc.key)}
                  style={{
                    width: '100%',
                    padding: '12px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '8px',
                    backgroundColor: isCaseA ? '#2563eb' : '#059669',
                  }}
                >
                  {isLoading ? 'Loading evidence...' : `Inspect ${dc.name}`}
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Custom Upload Tab */}
      {activeTab === 'custom' && (
        <form onSubmit={handleCustomSubmit} style={{
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-lg)',
          padding: '32px',
        }}>
          <h3 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '20px' }}>Claim Metadata</h3>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '24px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Claim Reference Name
              </label>
              <input
                type="text"
                value={claimName}
                onChange={(e) => setClaimName(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Recycler / Facility Name
              </label>
              <input
                type="text"
                value={recycler}
                onChange={(e) => setRecycler(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Plant Latitude
              </label>
              <input
                type="text"
                value={plantLat}
                onChange={(e) => setPlantLat(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Plant Longitude
              </label>
              <input
                type="text"
                value={plantLon}
                onChange={(e) => setPlantLon(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Authorised Capacity (t/month)
              </label>
              <input
                type="number"
                step="0.1"
                value={capacityMonthly}
                onChange={(e) => setCapacityMonthly(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Claimed Monthly Volume (t)
              </label>
              <input
                type="number"
                step="0.1"
                value={claimedMonthly}
                onChange={(e) => setClaimedMonthly(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Claimed Bundle Volume (t)
              </label>
              <input
                type="number"
                step="0.1"
                value={claimedBundle}
                onChange={(e) => setClaimedBundle(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '13px', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Claim Period (YYYY-MM)
              </label>
              <input
                type="text"
                value={period}
                onChange={(e) => setPeriod(e.target.value)}
                style={{ width: '100%' }}
                required
              />
            </div>
          </div>

          <h3 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '16px' }}>Evidence Attachments</h3>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', marginBottom: '32px' }}>
            <div style={{
              border: '2px dashed var(--border-subtle)',
              borderRadius: 'var(--radius-md)',
              padding: '20px',
              textAlign: 'center',
            }}>
              <Camera size={32} style={{ color: 'var(--text-dim)', marginBottom: '8px' }} />
              <div style={{ fontSize: '14px', fontWeight: 600, marginBottom: '4px' }}>Site & Vehicle Photos</div>
              <p style={{ fontSize: '12px', color: 'var(--text-dim)', marginBottom: '12px' }}>JPEG or PNG with original EXIF</p>
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png"
                onChange={(e) => e.target.files && setPhotos(Array.from(e.target.files))}
              />
              {photos.length > 0 && (
                <div style={{ marginTop: '8px', fontSize: '12px', color: '#60a5fa' }}>
                  {photos.length} photo(s) selected
                </div>
              )}
            </div>

            <div style={{
              border: '2px dashed var(--border-subtle)',
              borderRadius: 'var(--radius-md)',
              padding: '20px',
              textAlign: 'center',
            }}>
              <FileText size={32} style={{ color: 'var(--text-dim)', marginBottom: '8px' }} />
              <div style={{ fontSize: '14px', fontWeight: 600, marginBottom: '4px' }}>Weighbridge Slips</div>
              <p style={{ fontSize: '12px', color: 'var(--text-dim)', marginBottom: '12px' }}>Printed weight receipts</p>
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png"
                onChange={(e) => e.target.files && setSlips(Array.from(e.target.files))}
              />
              {slips.length > 0 && (
                <div style={{ marginTop: '8px', fontSize: '12px', color: '#60a5fa' }}>
                  {slips.length} slip(s) selected
                </div>
              )}
            </div>
          </div>

          <button
            type="submit"
            className="btn-primary"
            disabled={customUploading}
            style={{ width: '100%', padding: '14px', fontSize: '15px' }}
          >
            {customUploading ? 'Creating and uploading...' : 'Submit Evidence and Start Pre-Audit'}
          </button>
        </form>
      )}
    </div>
  );
};
