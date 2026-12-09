import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const invokeRemote = vi.fn();

vi.mock('@forge/bridge', () => ({
  invokeRemote: (...args: unknown[]) => invokeRemote(...args),
  view: {
    getContext: vi.fn().mockResolvedValue({
      extension: { project: { key: 'HELM' }, location: 'https://site.atlassian.net/jira/software/projects/HELM/apps/a/e' },
    }),
  },
}));

import { App } from '../App';

type Call = { path: string; method?: string; body?: unknown };

const SPACES = [
  { key: 'ENG', name: 'Engineering' },
  { key: 'OPS', name: 'Operations' },
];

function job(status: string, error: string | null = null) {
  return { id: 'job-1', type: 'load_demo', status, error };
}

function installBackend(options: {
  board: unknown;
  boardAfterStart?: unknown;
  start?: { status: number; body: unknown };
  progress?: number;
}) {
  let started = false;
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return { status: 200, body: started && options.boardAfterStart ? options.boardAfterStart : options.board };
    }
    if (call.path === '/api/setup/confluence-spaces') {
      return { status: 200, body: { spaces: SPACES } };
    }
    if (call.path === '/api/setup/demo' && method === 'POST') {
      started = true;
      return options.start ?? { status: 200, body: { job_id: 'job-1' } };
    }
    if (call.path === '/api/jobs/job-1') {
      return {
        status: 200,
        body: {
          id: 'job-1',
          type: 'load_demo',
          status: 'running',
          phase: 'download',
          progress: options.progress ?? 40,
          error: null,
          result: null,
        },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function calls(path: string) {
  return invokeRemote.mock.calls.map((c) => c[0] as Call).filter((c) => c.path.split('?')[0] === path);
}

const NO_BOARD = { status: 'none', board_project_key: null, job: null };

async function chooseSpaceAndLoad(space = 'ENG') {
  fireEvent.click(await screen.findByRole('button', { name: /demo/i }));
  const select = await screen.findByLabelText(/confluence space/i);
  await screen.findByText(/engineering/i);
  fireEvent.change(select, { target: { value: space } });
  const buttons = screen.getAllByRole('button', { name: /demo/i });
  fireEvent.click(buttons[buttons.length - 1]);
}

describe('DemoSetup', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T6-A1 il wizard offre il progetto demo, elenca gli spazi e chiama setup/demo con progetto e spazio', async () => {
    installBackend({
      board: NO_BOARD,
      boardAfterStart: { status: 'none', board_project_key: null, job: job('running') },
    });
    render(<App />);
    await chooseSpaceAndLoad('OPS');

    await waitFor(() => expect(calls('/api/setup/demo')).toHaveLength(1));
    expect(calls('/api/setup/confluence-spaces').length).toBeGreaterThan(0);
    const request = calls('/api/setup/demo')[0];
    expect(request.method).toBe('POST');
    expect(request.body).toEqual({ jira_project_key: 'HELM', confluence_space_key: 'OPS' });
    expect(calls('/api/setup/board')).toHaveLength(0);
  });

  it('T6-A1 dopo l avvio mostra l avanzamento del caricamento invece del wizard', async () => {
    installBackend({
      board: NO_BOARD,
      boardAfterStart: { status: 'none', board_project_key: null, job: job('running') },
    });
    render(<App />);
    await chooseSpaceAndLoad();

    expect(await screen.findByRole('progressbar')).toBeTruthy();
    await waitFor(() => expect(calls('/api/jobs/job-1').length).toBeGreaterThan(0));
    expect(screen.queryByRole('button', { name: /repository/i })).toBeNull();
  });

  it('T6-A2 un ricaricamento con un caricamento in corso mostra l avanzamento e non il wizard', async () => {
    installBackend({
      board: { status: 'none', board_project_key: null, job: job('running') },
      progress: 55,
    });
    render(<App />);

    expect(await screen.findByRole('progressbar')).toBeTruthy();
    await waitFor(() => expect(calls('/api/jobs/job-1').length).toBeGreaterThan(0));
    expect(screen.queryByRole('button', { name: /repository/i })).toBeNull();
    expect(screen.queryByRole('button', { name: /demo/i })).toBeNull();
    expect(calls('/api/setup/demo')).toHaveLength(0);
  });

  it('T6-A2 un caricamento in coda mostra l avanzamento e non il wizard', async () => {
    installBackend({ board: { status: 'none', board_project_key: null, job: job('queued') } });
    render(<App />);

    expect(await screen.findByRole('progressbar')).toBeTruthy();
    expect(screen.queryByRole('button', { name: /repository/i })).toBeNull();
  });

  it('T6-A3 il limite giornaliero raggiunto viene spiegato all utente', async () => {
    installBackend({
      board: NO_BOARD,
      start: {
        status: 429,
        body: {
          error: 'demo_daily_limit',
          message: 'The demo can be loaded once a day',
          detail: null,
        },
      },
    });
    render(<App />);
    await chooseSpaceAndLoad();

    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toMatch(/once a day|daily|limit/i);
    expect(screen.queryByRole('progressbar')).toBeNull();
  });

  it('T6-A3 dopo un caricamento fallito il wizard permette un nuovo tentativo', async () => {
    installBackend({
      board: { status: 'none', board_project_key: null, job: job('failed', 'upstream_error') },
    });
    render(<App />);

    expect(await screen.findByRole('button', { name: /demo/i })).toBeTruthy();
    expect(screen.queryByRole('progressbar')).toBeNull();
  });

  it('T6-A4 senza permesso di creare issue il wizard spiega come dare accesso all app o usare un altro progetto', async () => {
    installBackend({
      board: {
        status: 'none',
        board_project_key: null,
        job: job('failed', 'app_missing_permissions'),
      },
    });
    render(<App />);

    expect(await screen.findByText(/company-managed/i)).toBeTruthy();
    expect(screen.getAllByText(/project settings/i).length).toBeGreaterThan(0);
    expect(screen.queryByRole('progressbar')).toBeNull();
  });
});
