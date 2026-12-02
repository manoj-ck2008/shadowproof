import '@testing-library/jest-dom/vitest';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { SunCurveChart } from './SunCurveChart';

describe('SunCurveChart', () => {
  it('renders solar elevation SVG curve and marker label', () => {
    const sampleCurve: [number, number][] = [
      [360, 0.5],
      [720, 68.2],
      [1138, -2.5],
    ];
    render(
      <SunCurveChart
        sunCurve={sampleCurve}
        captureMinutes={1138}
        captureElev={-2.5}
        captureTimeStr="18:58 IST"
      />
    );
    expect(screen.getAllByText(/18:58 IST/i).length).toBeGreaterThanOrEqual(1);
  });
});
