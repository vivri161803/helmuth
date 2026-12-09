import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote, makeDecision, makeTiles, type Call } from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

type Scenario = {
  pendingBefore: number;
  pendingAfter?: number;
  lastRefreshBefore: string | null;
  lastRefreshAfter?: string;
  job?: Record<string, unknown> | null;
};

function install(scenario: Scenario) {
  let refreshed = false;
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return {
        status: 200,
        body: {
          status: 'active',
          board_project_key: 'HELM',
          job: scenario.job ?? null,
          board: {
            id: 'b-1',
            status: 'active',
            is_demo: false,
            jira_project_key: 'HELM',
            repository: null,
            time_zero: '2026-01-01T00:00:00Z',
            last_refresh_at: refreshed
              ? (scenario.lastRefreshAfter ?? scenario.lastRefreshBefore)
              : scenario.lastRefreshBefore,
            budget_exceeded: false,
          },
          tiles: makeTiles(),
          decisions: [makeDecision('d1')],
          pending_count: refreshed
            ? (scenario.pendingAfter ?? scenario.pendingBefore)
            : scenario.pendingBefore,
          steps: [],
        },
      };
    }
    if (call.path === '/api/refresh' && method === 'POST') {
      return { status: 200, body: { job_id: 'job-1' } };
    }
    if (call.path === '/api/jobs/job-1' && method === 'GET') {
      refreshed = true;
      return {
        status: 200,
        body: {
          id: 'job-1',
          type: 'replay',
          status: 'done',
          phase: null,
          progress: 100,
          error: null,
          result: null,
        },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function callsTo(path: string, method: string): Call[] {
  return invokeRemote.mock.calls
    .map((entry) => entry[0] as Call)
    .filter((call) => call.path === path && (call.method ?? 'GET') === method);
}

describe('PendingBanner', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T7 contatore: mostra N to confirm da pending_count', async () => {
    install({ pendingBefore: 3, lastRefreshBefore: '2031-04-15T14:30:00Z' });
    render(<App />);
    expect(await screen.findByText(/3 to confirm/i)).toBeTruthy();
  });

  it('T7 data: mostra la data dell ultimo aggiornamento', async () => {
    install({ pendingBefore: 0, lastRefreshBefore: '2031-04-15T14:30:00Z' });
    render(<App />);
    await screen.findByRole('button', { name: /refresh/i });
    await waitFor(() => expect(document.body.textContent).toContain('2031'));
  });

  it('T7 Aggiorna: chiama POST /api/refresh e segue il job', async () => {
    install({ pendingBefore: 3, lastRefreshBefore: '2031-04-15T14:30:00Z' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: /refresh/i }));
    await waitFor(() => expect(callsTo('/api/refresh', 'POST')).toHaveLength(1));
    await waitFor(() => expect(callsTo('/api/jobs/job-1', 'GET').length).toBeGreaterThan(0), {
      timeout: 4000,
    });
  });

  it('T7 Aggiorna: a job finito ricarica la board con contatore e data nuovi', async () => {
    install({
      pendingBefore: 3,
      pendingAfter: 1,
      lastRefreshBefore: '2031-04-15T14:30:00Z',
      lastRefreshAfter: '2032-05-16T09:00:00Z',
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: /refresh/i }));
    expect(await screen.findByText(/1 to confirm/i, undefined, { timeout: 4000 })).toBeTruthy();
    await waitFor(() => expect(document.body.textContent).toContain('2032'));
  });

  it.each(['restart_during_download', 'token_expired'])(
    'T7-A4 job replay fallito per %s: la board chiede di premere di nuovo Aggiorna',
    async (error) => {
      install({
        pendingBefore: 0,
        lastRefreshBefore: null,
        job: { id: 'job-0', type: 'replay', status: 'failed', error },
      });
      render(<App />);
      expect(await screen.findByText(/press refresh again/i)).toBeTruthy();
    },
  );
});
