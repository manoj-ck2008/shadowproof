import { test, expect } from '@playwright/test';

test.describe('SHADOWPROOF v2.0 Workstation E2E', () => {
  test('loads Case A benchmark bundle, renders 5 pillars and interactive solar observatory', async ({ page }) => {
    await page.goto('/');

    await expect(page.getByText('SHADOWPROOF')).toBeVisible();
    const runButtons = page.getByRole('button', { name: /Run Forensic Screening/i });
    await expect(runButtons.first()).toBeVisible();

    await runButtons.first().click();

    await expect(page.getByText(/Priority review/i)).toBeVisible({ timeout: 15000 });
    await expect(page.getByText(/4 material incompatibilities/i)).toBeVisible();
    await expect(page.getByText(/Pillar 1: Light & Weather/i)).toBeVisible();
    await expect(page.getByText(/Pillar 5: Digital Provenance/i)).toBeVisible();

    await page.getByRole('button', { name: /Open 3-Point Shadow Caliper/i }).first().click();
    await expect(page.getByText(/Perspective-Honest 3-Point Shadow Caliper/i)).toBeVisible();
    await page.getByRole('button', { name: /Close Shadow Caliper/i }).click();

    await page.getByRole('button', { name: /Audit Dossier/i }).click();
    await expect(page.getByText(/Cryptographic Integrity & Reproducibility Envelope/i)).toBeVisible();
  });
});
