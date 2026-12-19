import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';

vi.hoisted(() => {
  (globalThis as unknown as { process: { env: Record<string, string> } }).process.env.TZ =
    'Europe/Rome';
});

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';
import { invokeRemote, makeTiles, type Call } from '../board/boardFixture';
import { PendingBanner } from './PendingBanner';

type Budget = {
  tenant_limit_usd: number;
  global_limit_usd: number;
  tenant_spent_usd: number;
  exhausted: 'tenant' | 'global' | null;
  resets_at: string;
};

const RESETS_AT = '2026-12-13T00:00:00Z';

function budget(overrides: Partial<Budget> = {}): Budget {
  return {
    tenant_limit_usd: 0.5,
    global_limit_usd: 2,
    tenant_spent_usd: 0,
    exhausted: null,
    resets_at: RESETS_AT,
    ...overrides,
  };
}

function noBoard(b: Budget, job: unknown = null) {
  return { status: 'none', board_project_key: null, job, budget: b };
}

function draftBoard(b: Budget, job: unknown = null) {
  return {
    status: 'draft',
    board_project_key: 'HELM',
    job,
    board: { id: 'b-1', status: 'draft', jira_project_key: 'HELM' },
    tiles: makeTiles(),
    budget: b,
  };
}

function activeBoard(b: Budget, job: unknown = null, budgetExceeded = false) {
  return {
    status: 'active',
    board_project_key: 'HELM',
    job,
    board: {
      id: 'b-1',
      status: 'active',
      is_demo: false,
      jira_project_key: 'HELM',
      repository: null,
      time_zero: '2026-01-01T00:00:00Z',
      last_refresh_at: '2026-02-01T10:00:00Z',
      budget_exceeded: budgetExceeded,
    },
    tiles: makeTiles(),
    decisions: [],
    pending_count: 0,
    steps: [],
    budget: b,
  };
}

function serve(body: unknown) {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') return { status: 200, body };
    if (call.path.startsWith('/api/setup/spaces')) return { status: 200, body: { spaces: [] } };
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function pageText(): string {
  return document.body.textContent ?? '';
}

async function openCosts() {
  fireEvent.click(await screen.findByRole('button', { name: /costs/i }));
}

describe('T29 trasparenza sui costi', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T29-A1 in the initial wizard the costs item explains it is free, the limits, the reset and the cost of a board', async () => {
    serve(noBoard(budget()));
    render(<App />);
    await openCosts();
    const text = pageText();
    expect(text).toMatch(/free/i);
    expect(text).toMatch(/author/i);
    expect(text).toMatch(/0\.50\s*USD/);
    expect(text).toMatch(/\b2(\.00)?\s*USD/);
    expect(text).toMatch(/midnight UTC/i);
    expect(text).toMatch(/0\.11\s*USD/);
  });

  it('T29-A1 on the board the costs item explains it is free, the limits, the reset and the cost of a board', async () => {
    serve(activeBoard(budget()));
    render(<App />);
    await openCosts();
    const text = pageText();
    expect(text).toMatch(/free/i);
    expect(text).toMatch(/author/i);
    expect(text).toMatch(/0\.50\s*USD/);
    expect(text).toMatch(/\b2(\.00)?\s*USD/);
    expect(text).toMatch(/midnight UTC/i);
    expect(text).toMatch(/0\.11\s*USD/);
  });

  it('T29-A2 the costs item shows today\'s spend of the own site against the limit', async () => {
    serve(activeBoard(budget({ tenant_spent_usd: 0.12 })));
    render(<App />);
    await openCosts();
    expect(pageText()).toContain('0.12 of 0.50 USD used today');
  });

  it('T29-A2 in the wizard the costs item shows today\'s spend of the own site', async () => {
    serve(noBoard(budget({ tenant_spent_usd: 0.12 })));
    render(<App />);
    await openCosts();
    expect(pageText()).toContain('0.12 of 0.50 USD used today');
  });

  it('T29-A3 on the board the site cap says which limit ran out, when it restarts and that work is kept', () => {
    const board = activeBoard(budget({ exhausted: 'tenant', tenant_spent_usd: 0.5 }), null, true);
    const { container } = render(
      <PendingBanner board={board as unknown as BoardResponse} onReload={() => {}} />,
    );
    const text = container.textContent ?? '';
    expect(text).toMatch(/this site/i);
    expect(text).not.toMatch(/all sites/i);
    expect(text).toMatch(/midnight UTC/i);
    expect(text).toMatch(/01:00/);
    expect(text).toMatch(/not lost|nothing is lost|is kept|is safe/i);
  });

  it('T29-A3 on the board the global cap says the limit of all sites ran out', () => {
    const board = activeBoard(budget({ exhausted: 'global' }), null, true);
    const { container } = render(
      <PendingBanner board={board as unknown as BoardResponse} onReload={() => {}} />,
    );
    const text = container.textContent ?? '';
    expect(text).toMatch(/all sites/i);
    expect(text).toMatch(/midnight UTC/i);
    expect(text).toMatch(/01:00/);
    expect(text).toMatch(/not lost|nothing is lost|is kept|is safe/i);
  });

  it('T29-A3 a refresh stopped by the cap says which limit, when it restarts and that work is kept', () => {
    const job = { id: 'job-1', type: 'replay', status: 'failed', error: 'budget_exceeded' };
    const board = activeBoard(budget({ exhausted: 'global' }), job, true);
    render(<PendingBanner board={board as unknown as BoardResponse} onReload={() => {}} />);
    const text = screen.getByRole('status').textContent ?? '';
    expect(text).toMatch(/all sites/i);
    expect(text).toMatch(/midnight UTC/i);
    expect(text).toMatch(/01:00/);
    expect(text).toMatch(/not lost|nothing is lost|is kept|is safe/i);
  });

  it('T29-A3 in the wizard a demo stopped by the cap says which limit, when it restarts and that work is kept', async () => {
    const job = { id: 'job-1', type: 'load_demo', status: 'failed', error: 'budget_exceeded' };
    serve(noBoard(budget({ exhausted: 'tenant', tenant_spent_usd: 0.5 }), job));
    render(<App />);
    await screen.findByRole('button', { name: /load demo project/i });
    const text = pageText();
    expect(text).toMatch(/this site/i);
    expect(text).toMatch(/midnight UTC/i);
    expect(text).toMatch(/01:00/);
    expect(text).toMatch(/not lost|nothing is lost|is kept|is safe/i);
  });

  it('T29-A3 in the baseline review the cap says which limit, when it restarts and that work is kept', async () => {
    const job = { id: 'job-1', type: 'build_baseline', status: 'failed', error: 'budget_exceeded' };
    serve(draftBoard(budget({ exhausted: 'global' }), job));
    render(<App />);
    await screen.findByRole('button', { name: /retry extraction/i });
    const text = pageText();
    expect(text).toMatch(/all sites/i);
    expect(text).toMatch(/midnight UTC/i);
    expect(text).toMatch(/01:00/);
    expect(text).toMatch(/not lost|nothing is lost|is kept|is safe/i);
  });

  it('T29-A4 the costs item shows the limits received from the backend and not fixed values', async () => {
    serve(activeBoard(budget({ tenant_limit_usd: 0.75, global_limit_usd: 3, tenant_spent_usd: 0.2 })));
    render(<App />);
    await openCosts();
    const text = pageText();
    expect(text).toMatch(/0\.75\s*USD/);
    expect(text).toMatch(/\b3(\.00)?\s*USD/);
    expect(text).toContain('0.20 of 0.75 USD used today');
    expect(text).not.toMatch(/0\.50\s*USD/);
    expect(text).not.toMatch(/\b2(\.00)?\s*USD/);
  });
});
