import React from 'react';

interface BitDiffMatrixProps {
  bitDiffHex?: string | null;
  distance?: number;
  dhashDistance?: number | null;
  transform?: string;
  orbInliers?: number | null;
}

function hexTo64Bits(hexStr: string): number[] {
  const clean = hexStr.replace(/^0x/i, '').padStart(16, '0').slice(-16);
  const bits: number[] = [];
  for (let i = 0; i < clean.length; i++) {
    const val = parseInt(clean[i], 16) || 0;
    for (let b = 3; b >= 0; b--) {
      bits.push((val >> b) & 1);
    }
  }
  return bits;
}

export const BitDiffMatrix: React.FC<BitDiffMatrixProps> = ({
  bitDiffHex,
  distance,
  dhashDistance,
  transform,
  orbInliers,
}) => {
  if (!bitDiffHex) return null;

  const bits = hexTo64Bits(bitDiffHex);
  const diffCount = bits.filter((b) => b === 1).length;

  return (
    <div
      className="rounded-lg border p-3"
      style={{
        backgroundColor: 'var(--bg-inset)',
        borderColor: 'var(--border-subtle)',
      }}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
          64-Bit pHash XOR Matrix
        </span>
        <span className="font-mono text-[11px]" style={{ color: 'var(--text-primary)' }}>
          {distance ?? diffCount}/64 diff bits
        </span>
      </div>

      <div
        className="mx-auto grid w-36 grid-cols-8 gap-1 rounded border p-1.5"
        style={{
          backgroundColor: 'var(--bg-card)',
          borderColor: 'var(--border-subtle)',
        }}
        role="img"
        aria-label={`64-bit hash XOR matrix with ${distance ?? diffCount} differing bits`}
      >
        {bits.map((bit, i) => (
          <div
            key={i}
            className="h-3 w-3 rounded-[2px]"
            style={{
              backgroundColor: bit === 1 ? 'var(--status-fail)' : 'var(--bg-card-subtle)',
              opacity: bit === 1 ? 0.95 : 0.7,
            }}
            title={`Bit ${i}: ${bit === 1 ? 'differs' : 'matches'}`}
          />
        ))}
      </div>

      <div className="mt-2.5 space-y-1 font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
        <div>Transform: {transform || 'identical'}</div>
        {dhashDistance != null && <div>dHash dist: {dhashDistance} bits</div>}
        {orbInliers != null && <div>ORB RANSAC inliers: {orbInliers}</div>}
      </div>
    </div>
  );
};
