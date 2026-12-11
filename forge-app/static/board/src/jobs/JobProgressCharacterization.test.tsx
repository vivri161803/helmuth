import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote, type Call } from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';
import { JobProgress } from './JobProgress';

const JOB = { id: 'job-1', type: 'replay', status: 'running', error: null };

function jobAnswers(statuses: string[]) {
  let index = 0;
  invokeRemote.mockImplementation(async (call: Call) => {
    if (call.path === '/api/jobs/job-1') {
      const status = statuses[Math.min(index, statuses.length - 1)];
      index += 1;
      if (status === 'network') throw new Error('network down');
      return {
        status: 200,
        body: { id: 'job-1', type: 'replay', status, phase: null, progress: 10, error: null, result: null },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

async function advance(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

describe('JobProgress and page loading before T23', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it('calls onFinished once the job is done', async () => {
    vi.useFakeTimers();
    jobAnswers(['running', 'done']);
    const onFinished = vi.fn();
    render(<JobProgress job={JOB} label="Refreshing the board…" onFinished={onFinished} />);
    await advance(0);
    expect(onFinished).not.toHaveBeenCalled();
    await advance(2000);
    expect(onFinished).toHaveBeenCalledTimes(1);
  });

  it('calls onFinished when the job fails', async () => {
    vi.useFakeTimers();
    jobAnswers(['failed']);
    const onFinished = vi.fn();
    render(<JobProgress job={JOB} label="Refreshing the board…" onFinished={onFinished} />);
    await advance(0);
    expect(onFinished).toHaveBeenCalledTimes(1);
  });

  it('keeps polling after a network error', async () => {
    vi.useFakeTimers();
    jobAnswers(['network', 'done']);
    const onFinished = vi.fn();
    render(<JobProgress job={JOB} label="Refreshing the board…" onFinished={onFinished} />);
    await advance(0);
    expect(onFinished).not.toHaveBeenCalled();
    await advance(2000);
    expect(onFinished).toHaveBeenCalledTimes(1);
  });

  it('shows the label of the job', async () => {
    vi.useFakeTimers();
    jobAnswers(['running']);
    render(<JobProgress job={JOB} label="Refreshing the board…" onFinished={vi.fn()} />);
    await advance(0);
    expect(screen.getAllByText(/Refreshing the board…/).length).toBeGreaterThan(0);
  });

  it('shows the backend error when the board cannot be read', async () => {
    invokeRemote.mockImplementation(async (call: Call) => {
      if (call.path.startsWith('/api/board')) {
        return { status: 500, body: { error: 'internal_error', message: 'The board is unavailable.', detail: null } };
      }
      return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
    });
    render(<App />);
    expect((await screen.findByRole('alert')).textContent).toContain('The board is unavailable.');
  });
});
