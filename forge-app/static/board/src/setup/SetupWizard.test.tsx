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

const TOKEN = 'bb-secret-token-1234';
const REPO_URL = 'https://bitbucket.org/acme/widgets';

const TILES = [
  ['Architecture', 0, 0],
  ['API & contracts', 1, -1],
  ['Data model', 1, 0],
  ['Non-functional', 0, 1],
  ['Release & process', -1, 1],
  ['Functional scope', -1, 0],
  ['Technology', 0, -1],
] as const;

type Call = { path: string; method?: string; body?: unknown };

function installBackend(options: {
  board: unknown;
  verify?: { status: number; body: unknown };
  boardAfterCreate?: unknown;
}) {
  let created = false;
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return { status: 200, body: created && options.boardAfterCreate ? options.boardAfterCreate : options.board };
    }
    if (call.path === '/api/setup/repository/verify') {
      return (
        options.verify ?? {
          status: 200,
          body: { workspace: 'acme', slug: 'widgets', name: 'Widgets' },
        }
      );
    }
    if (call.path === '/api/setup/board') {
      created = true;
      return { status: 200, body: { board_id: 'b-1' } };
    }
    if (call.path === '/api/baseline/extract') {
      return { status: 200, body: { job_id: null } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function calls(path: string) {
  return invokeRemote.mock.calls.map((c) => c[0] as Call).filter((c) => c.path.split('?')[0] === path);
}

async function fillAndVerify() {
  fireEvent.click(await screen.findByRole('button', { name: /repository/i }));
  fireEvent.change(await screen.findByLabelText(/repository url/i), { target: { value: REPO_URL } });
  fireEvent.change(screen.getByLabelText(/token/i), { target: { value: TOKEN } });
  fireEvent.click(screen.getByRole('button', { name: /verify/i }));
}

describe('SetupWizard', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T1-A1 senza board mostra il wizard di configurazione', async () => {
    installBackend({ board: { status: 'none', board_project_key: null, job: null } });
    render(<App />);
    expect(await screen.findByText(/set up helmuth|connect a repository|get started/i)).toBeTruthy();
    expect(screen.getByRole('button', { name: /repository/i })).toBeTruthy();
    expect(calls('/api/board').length).toBeGreaterThan(0);
    expect(JSON.stringify(invokeRemote.mock.calls[0][0])).toContain('HELM');
  });

  it('T1-A2 token non valido mostra l errore e non salva nulla', async () => {
    installBackend({
      board: { status: 'none', board_project_key: null, job: null },
      verify: {
        status: 400,
        body: { error: 'invalid_repo_token', message: 'The token cannot read this repository', detail: null },
      },
    });
    render(<App />);
    await fillAndVerify();
    expect((await screen.findAllByText(/invalid|not valid/i)).length).toBeGreaterThan(0);
    expect(calls('/api/setup/repository/verify')).toHaveLength(1);
    expect(calls('/api/setup/board')).toHaveLength(0);
    expect(screen.queryByRole('button', { name: /create board/i })).toBeNull();
  });

  it('T1-A3 board creata mostra le 7 tile nelle loro posizioni e non mostra il token', async () => {
    const draft = {
      status: 'draft',
      board_project_key: 'HELM',
      job: null,
      board: { id: 'b-1', status: 'draft', jira_project_key: 'HELM' },
      tiles: TILES.map(([title, q, r], i) => ({
        id: `t-${i}`,
        title,
        description: `${title} description`,
        biome: 'montagna',
        pawn_set: 'torri',
        color: 'inchiostro',
        q,
        r,
        sources: {},
        deleted_at: null,
      })),
    };
    installBackend({
      board: { status: 'none', board_project_key: null, job: null },
      boardAfterCreate: draft,
    });
    const { container } = render(<App />);
    await fillAndVerify();
    fireEvent.click(await screen.findByRole('button', { name: /create board/i }));

    await waitFor(() => {
      for (const [title, q, r] of TILES) {
        const tile = screen.getByText(title).closest('[data-q]');
        expect(tile, title).not.toBeNull();
        expect(tile!.getAttribute('data-q')).toBe(String(q));
        expect(tile!.getAttribute('data-r')).toBe(String(r));
      }
    });

    const created = calls('/api/setup/board');
    expect(created).toHaveLength(1);
    const body = created[0].body as Record<string, unknown>;
    expect(body.jira_project_key).toBe('HELM');
    expect(body.repository_url).toBe(REPO_URL);
    expect(body.token).toBe(TOKEN);
    expect((body.tiles as unknown[]).length).toBe(7);

    expect(container.textContent).not.toContain(TOKEN);
    expect(screen.queryByDisplayValue(TOKEN)).toBeNull();
  });

  it('T1-A4 board in un altro progetto mostra solo il rimando e non il wizard', async () => {
    installBackend({ board: { status: 'other_project', board_project_key: 'PLAT', job: null } });
    render(<App />);
    expect(await screen.findByText(/PLAT/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: /repository/i })).toBeNull();
    expect(screen.queryByLabelText(/token/i)).toBeNull();
  });

  it('T1-A4 la seconda board rifiutata con board_exists non lascia il wizard in errore silenzioso', async () => {
    installBackend({ board: { status: 'none', board_project_key: null, job: null } });
    invokeRemote.mockImplementation(async (call: Call) => {
      if (call.path.startsWith('/api/board')) {
        return { status: 200, body: { status: 'none', board_project_key: null, job: null } };
      }
      if (call.path === '/api/setup/repository/verify') {
        return { status: 200, body: { workspace: 'acme', slug: 'widgets', name: 'Widgets' } };
      }
      if (call.path === '/api/setup/board') {
        return { status: 409, body: { error: 'board_exists', message: 'A board already exists', detail: null } };
      }
      return { status: 200, body: {} };
    });
    const { container } = render(<App />);
    await fillAndVerify();
    fireEvent.click(await screen.findByRole('button', { name: /create board/i }));
    expect(await screen.findByText(/already exists|board exists/i)).toBeTruthy();
    expect(container.textContent).not.toContain(TOKEN);
  });
});
