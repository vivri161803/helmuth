import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const invokeRemote = vi.fn();

vi.mock('@forge/bridge', () => ({
  invokeRemote: (...args: unknown[]) => invokeRemote(...args),
  view: {
    getContext: vi.fn().mockResolvedValue({
      extension: {
        project: { key: 'HELM' },
        location: 'https://site.atlassian.net/jira/software/projects/HELM/apps/a/e',
      },
    }),
  },
}));

import { App } from '../App';

const TOKEN = 'bb-secret-token-1234';
const REPO_URL = 'https://bitbucket.org/acme/widgets';
const PAGE = {
  group: 'confluence_pages',
  value: 'ENG › Payments runbook',
  label: 'Payments runbook',
  detail: 'ENG',
  folder: false,
};

type Call = { path: string; method?: string; body?: Record<string, unknown> };

beforeEach(() => {
  invokeRemote.mockReset();
  invokeRemote.mockImplementation(async (call: Call) => {
    const path = call.path.split('?')[0];
    if (path === '/api/board') {
      return { status: 200, body: { status: 'none', board_project_key: null, job: null } };
    }
    if (path === '/api/setup/repository/verify') {
      return { status: 200, body: { workspace: 'acme', slug: 'widgets', name: 'Widgets' } };
    }
    if (path === '/api/setup/sources/search' && call.method === 'POST') {
      return { status: 200, body: { items: [PAGE] } };
    }
    return { status: 404, body: { error: 'no_board', message: 'There is no board yet', detail: null } };
  });
});

afterEach(cleanup);

it('nel wizard la ricerca delle fonti di una tile funziona prima che la board esista', async () => {
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: /repository/i }));
  fireEvent.change(await screen.findByLabelText(/repository url/i), { target: { value: REPO_URL } });
  fireEvent.change(screen.getByLabelText(/token/i), { target: { value: TOKEN } });
  fireEvent.click(screen.getByRole('button', { name: /verify/i }));
  fireEvent.click(await screen.findByRole('button', { name: /^next/i }));
  fireEvent.click(await screen.findByRole('button', { name: /add a tile/i }));
  const dialog = await screen.findByRole('dialog');

  fireEvent.click(within(dialog).getAllByRole('button', { name: /browse/i })[0]);

  expect(await within(dialog).findByText(PAGE.label)).toBeTruthy();
  expect(within(dialog).queryByText(/search is not available/i)).toBeNull();
  const searches = invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path.startsWith('/api/setup/sources/search'));
  await waitFor(() => expect(searches.length).toBeGreaterThan(0));
  expect(searches[0].method).toBe('POST');
  expect(searches[0].body).toMatchObject({
    kind: 'confluence_pages',
    jira_project_key: 'HELM',
    repository_url: REPO_URL,
    token: TOKEN,
  });
  expect(invokeRemote.mock.calls.some((c) => (c[0] as Call).path.startsWith('/api/sources/search'))).toBe(false);
});
