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

describe('Job bar', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
    setReducedMotion(false);
    vi.useFakeTimers();
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it('T23-A4 fills blocks proportional to progress and shows the percentage', async () => {
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(blocks()).toHaveLength(12);
    expect(filledCount()).toBe(6);
    expect(screen.getByText(/50\s*%/)).toBeTruthy();
  });

  it('T23-A4 rounds blocks with Math.round(progress * 12 / 100)', async () => {
    installJob(40);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(5);
    expect(screen.getByText(/40\s*%/)).toBeTruthy();
  });

  it('T23-A4 without progress the bar is waiting with no number', async () => {
    installJob(null);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(0);
    expect(document.body.textContent).not.toMatch(/\d\s*%/);
    expect(screen.getByRole('progressbar').hasAttribute('aria-valuenow')).toBe(false);
  });

  it('T23-A4 before the first response the bar is waiting with no number', async () => {
    invokeRemote.mockImplementation(() => new Promise(() => {}));
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(0);
    expect(document.body.textContent).not.toMatch(/\d\s*%/);
  });

  it('T23-A5 the pawn sits above the last full block', async () => {
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(screen.getByTestId('progress-pawn').getAttribute('data-block')).toBe('5');
  });

  it('T23-A5 without full blocks the pawn is on no block', async () => {
    installJob(null);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    const pawn = screen.queryByTestId('progress-pawn');
    expect(pawn === null || [null, '-1'].includes(pawn.getAttribute('data-block'))).toBe(true);
  });

  it('T23-A5 filled blocks stay whole: every block is full or empty, without transitions', async () => {
    installJob(75);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(filledCount()).toBe(9);
    for (const block of blocks()) {
      expect(block.style.transition === '' || block.style.transition === 'none').toBe(true);
    }
  });

  it('T23-A5 with reduced motion the pawn has no transition and data-motion is reduced', async () => {
    setReducedMotion(true);
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    expect(screen.getByRole('progressbar').getAttribute('data-motion')).toBe('reduced');
    const style = screen.getByTestId('progress-pawn').style;
    expect(style.transition === '' || style.transition === 'none').toBe(true);
    expect(style.animation === '' || style.animation === 'none').toBe(true);
  });

  it('T23-A6 the job has role progressbar, the label as name and aria-valuenow', async () => {
    installJob(50);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    const bar = screen.getByRole('progressbar', { name: 'Loading the demo project…' });
    expect(bar.getAttribute('aria-valuemin')).toBe('0');
    expect(bar.getAttribute('aria-valuemax')).toBe('100');
    expect(bar.getAttribute('aria-valuenow')).toBe('50');
  });

  it('T23-A6 a waiting job has no aria-valuenow', async () => {
    installJob(null);
    render(<JobProgress job={JOB} label="Loading the demo project…" onFinished={vi.fn()} />);
    await advance(0);
    const bar = screen.getByRole('progressbar', { name: 'Loading the demo project…' });
    expect(bar.hasAttribute('aria-valuenow')).toBe(false);
  });
});
