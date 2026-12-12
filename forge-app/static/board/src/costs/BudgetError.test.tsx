import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';
import { invokeRemote, type Call } from '../board/boardFixture';

const BUDGET = {
  tenant_limit_usd: 0.5,
  global_limit_usd: 2,
  tenant_spent_usd: 0.1,
  exhausted: null,
  resets_at: '2026-12-13T00:00:00Z',
};

function serve(limit: 'tenant' | 'global') {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return {
        status: 200,
        body: { status: 'none', board_project_key: null, job: null, budget: BUDGET },
      };
    }
    if (call.path.startsWith('/api/setup/confluence-spaces')) {
      return { status: 200, body: { spaces: [{ key: 'HELM', name: 'Helmuth' }] } };
    }
    if (call.path === '/api/setup/demo' && method === 'POST') {
      return {
        status: 429,
        body: {
          error: 'budget_exceeded',
          message: 'The daily model spending limit has been reached',
          detail: { limit },
        },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

async function loadDemo() {
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: /load demo project/i }));
  fireEvent.click(await screen.findByRole('button', { name: /load the demo/i }));
}

describe('T29-A3 spending limit reached when a job is requested', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('names the site limit, the restart time and that nothing is lost', async () => {
    serve('tenant');
    await loadDemo();
    const text = (await screen.findByText(/This site has used its daily/)).textContent ?? '';
    expect(text).toMatch(/midnight UTC/);
    expect(text).toMatch(/not lost/);
  });

  it('names the limit of all sites', async () => {
    serve('global');
    await loadDemo();
    expect(await screen.findByText(/All sites together have used/)).toBeTruthy();
  });
});
