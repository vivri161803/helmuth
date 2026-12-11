import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote } from '../board/boardFixture';
import { installJob, setReducedMotion } from './loadingHelpers';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { JobProgress } from '../jobs/JobProgress';

const JOB = { id: 'job-1', type: 'replay', status: 'running', error: null };

async function advance(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

function blocks() {
  return screen.getAllByTestId('progress-block');
}

function filledCount() {
  return blocks().filter((b) => b.getAttribute('data-filled') === 'true').length;
}

describe('Barra di un job', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
    setReducedMotion(false);
    vi.useFakeTimers();
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it('T23-A4 riempie blocchi proporzionali a progress e mostra la percentuale', async () => {
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(blocks()).toHaveLength(12);
    expect(filledCount()).toBe(6);
    expect(screen.getByText(/50\s*%/)).toBeTruthy();
  });

  it('T23-A4 arrotonda i blocchi con Math.round(progress * 12 / 100)', async () => {
    installJob(40);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(5);
    expect(screen.getByText(/40\s*%/)).toBeTruthy();
  });

  it('T23-A4 senza progress la barra e in attesa senza numero', async () => {
    installJob(null);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(0);
    expect(document.body.textContent).not.toMatch(/\d\s*%/);
    expect(screen.getByRole('progressbar').hasAttribute('aria-valuenow')).toBe(false);
  });

  it('T23-A4 prima della prima risposta la barra e in attesa senza numero', async () => {
    invokeRemote.mockImplementation(() => new Promise(() => {}));
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(0);
    expect(document.body.textContent).not.toMatch(/\d\s*%/);
  });

  it('T23-A5 la pedina sta sopra l ultimo blocco pieno', async () => {
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(screen.getByTestId('progress-pawn').getAttribute('data-block')).toBe('5');
  });

  it('T23-A5 senza blocchi pieni la pedina non e su nessun blocco', async () => {
    installJob(null);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    const pawn = screen.queryByTestId('progress-pawn');
    expect(pawn === null || [null, '-1'].includes(pawn.getAttribute('data-block'))).toBe(true);
  });

  it('T23-A5 i blocchi riempiti restano interi: ogni blocco e pieno o vuoto, senza transizioni', async () => {
    installJob(75);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(9);
    for (const block of blocks()) {
      expect(block.style.transition === '' || block.style.transition === 'none').toBe(true);
    }
  });

  it('T23-A5 con movimento ridotto pedina senza transizione e data-motion reduced', async () => {
    setReducedMotion(true);
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(screen.getByRole('progressbar').getAttribute('data-motion')).toBe('reduced');
    const style = screen.getByTestId('progress-pawn').style;
    expect(style.transition === '' || style.transition === 'none').toBe(true);
    expect(style.animation === '' || style.animation === 'none').toBe(true);
  });

  it('T23-A6 il job ha role progressbar, nome dell etichetta e aria-valuenow', async () => {
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    const bar = screen.getByRole('progressbar', { name: 'Loading the demo project…' });
    expect(bar.getAttribute('aria-valuemin')).toBe('0');
    expect(bar.getAttribute('aria-valuemax')).toBe('100');
    expect(bar.getAttribute('aria-valuenow')).toBe('50');
  });

  it('T23-A6 il job in attesa non ha aria-valuenow', async () => {
    installJob(null);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    const bar = screen.getByRole('progressbar', { name: 'Loading the demo project…' });
    expect(bar.hasAttribute('aria-valuenow')).toBe(false);
  });
});
