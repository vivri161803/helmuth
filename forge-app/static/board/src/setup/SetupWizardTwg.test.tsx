import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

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
const SITE_PAGE_URL = 'https://site.atlassian.net/wiki/spaces/ENG/pages/777/Payments+runbook';

type Call = { path: string; method?: string; body?: unknown };
type SpecDocument = { kind: string; ref: string };
type TileBody = {
  title: string;
  description: string;
  biome: string;
  pawn_set: string;
  color: string;
  q: number;
  r: number;
  sources?: Record<string, string[]>;
};
type SetupBody = { tiles: TileBody[]; spec_documents: SpecDocument[] };

const PROPOSED = [
  { id: '9001', title: 'Payments runbook', url: 'https://site.atlassian.net/wiki/spaces/ENG/pages/9001/Payments' },
  { id: '9002', title: 'Billing design', url: 'https://site.atlassian.net/wiki/spaces/ENG/pages/9002/Billing' },
];

const DEFAULT_TITLES = [
  'Architecture',
  'API & contracts',
  'Data model',
  'Non-functional',
  'Release & process',
  'Functional scope',
  'Technology',
];

type Docs = { status: number; body: unknown } | 'reject';

function install(docs: Docs) {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    const path = call.path.split('?')[0];
    if (path === '/api/board' && method === 'GET') {
      return { status: 200, body: { status: 'none', board_project_key: null, job: null } };
    }
    if (path === '/api/setup/repository/verify') {
      return { status: 200, body: { workspace: 'acme', slug: 'widgets', name: 'Widgets' } };
    }
    if (path === '/api/setup/suggested-docs') {
      if (docs === 'reject') throw new Error('network down');
      return docs;
    }
    if (path === '/api/setup/board') {
      return { status: 200, body: { board_id: 'b-1' } };
    }
    if (path === '/api/baseline/extract') {
      return { status: 200, body: { job_id: null } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function calls(path: string) {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path.split('?')[0] === path);
}

function setupBody(): SetupBody {
  const made = calls('/api/setup/board');
  expect(made).toHaveLength(1);
  return made[0].body as SetupBody;
}

async function next() {
  fireEvent.click(await screen.findByRole('button', { name: /^(next|continue)/i }));
}

async function toTiles() {
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: /repository/i }));
  fireEvent.change(await screen.findByLabelText(/repository url/i), { target: { value: REPO_URL } });
  fireEvent.change(screen.getByLabelText(/token/i), { target: { value: TOKEN } });
  fireEvent.click(screen.getByRole('button', { name: /verify/i }));
  await next();
}

async function toDocuments() {
  await toTiles();
  await next();
}

async function createBoard() {
  fireEvent.click(await screen.findByRole('button', { name: /create board/i }));
  await waitFor(() => expect(calls('/api/setup/board')).toHaveLength(1));
  return setupBody();
}

async function setChecked(title: RegExp, wanted: boolean) {
  const box = (await screen.findByRole('checkbox', { name: title })) as HTMLInputElement;
  if (box.checked !== wanted) fireEvent.click(box);
  expect(box.checked).toBe(wanted);
}

async function addTile(fields: { title: string; description: string }) {
  fireEvent.click(await screen.findByRole('button', { name: /add a tile|add tile|new tile/i }));
  const dialog = await screen.findByRole('dialog');
  fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: fields.title } });
  fireEvent.change(within(dialog).getByLabelText(/^description$/i), {
    target: { value: fields.description },
  });
  return dialog;
}

describe('SetupWizard, tiles and documents (T20)', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T20-A2 the tiles step shows the 7 proposals', async () => {
    install({ status: 200, body: { pages: [] } });
    await toTiles();
    for (const title of DEFAULT_TITLES) {
      expect(await screen.findByText(title)).toBeTruthy();
    }
    expect(calls('/api/setup/board')).toHaveLength(0);
  });

  it('T20-A2 without changes the board starts with the 7 proposed tiles', async () => {
    install({ status: 200, body: { pages: [] } });
    await toDocuments();
    const body = await createBoard();
    expect(body.tiles.map((tile) => tile.title)).toEqual(DEFAULT_TITLES);
  });

  it('T20-A2 a removed proposed tile does not enter the board', async () => {
    install({ status: 200, body: { pages: [] } });
    await toTiles();
    fireEvent.click(await screen.findByRole('button', { name: /remove.*architecture/i }));
    expect(screen.queryByText('Architecture')).toBeNull();
    await next();
    const body = await createBoard();
    expect(body.tiles).toHaveLength(6);
    expect(body.tiles.map((tile) => tile.title)).not.toContain('Architecture');
    expect(body.tiles.map((tile) => tile.title)).toContain('Data model');
  });

  it('T20-A2 a tile added with title description biome set colour and sources enters the board', async () => {
    install({ status: 200, body: { pages: [] } });
    await toTiles();
    const dialog = await addTile({ title: 'Payments', description: 'Gateway and fraud checks' });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Sea' }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Boats' }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Ivory' }));
    fireEvent.change(within(dialog).getByLabelText('Paths in the Bitbucket repository'), {
      target: { value: 'src/payments/**' },
    });
    fireEvent.click(
      within(dialog).getByRole('button', { name: 'Add to Paths in the Bitbucket repository' }),
    );
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create the tile' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    await next();
    const body = await createBoard();
    expect(body.tiles).toHaveLength(8);
    const added = body.tiles.find((tile) => tile.title === 'Payments');
    expect(added).toMatchObject({
      description: 'Gateway and fraud checks',
      biome: 'mare',
      pawn_set: 'barche',
      color: 'avorio',
    });
    expect(added?.sources?.repo_paths).toEqual(['src/payments/**']);
    const positions = body.tiles.map((tile) => `${tile.q},${tile.r}`);
    expect(new Set(positions).size).toBe(positions.length);
  });

  it('T20-A2 without a description the tile cannot be created', async () => {
    install({ status: 200, body: { pages: [] } });
    await toTiles();
    const dialog = await addTile({ title: 'Payments', description: '' });
    const create = within(dialog).getByRole('button', { name: 'Create the tile' }) as HTMLButtonElement;
    expect(create.disabled).toBe(true);
  });

  it('T20-A2 you can remove a proposed tile and add a new one in the same creation', async () => {
    install({ status: 200, body: { pages: [] } });
    await toTiles();
    fireEvent.click(await screen.findByRole('button', { name: /remove.*technology/i }));
    const dialog = await addTile({ title: 'Payments', description: 'Gateway and fraud checks' });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create the tile' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    await next();
    const body = await createBoard();
    const titles = body.tiles.map((tile) => tile.title);
    expect(titles).toHaveLength(7);
    expect(titles).toContain('Payments');
    expect(titles).not.toContain('Technology');
  });

  it('T20-A1 the documents step shows the pages linked from the Teamwork Graph', async () => {
    install({ status: 200, body: { pages: PROPOSED } });
    await toDocuments();
    expect(await screen.findByText('Payments runbook')).toBeTruthy();
    expect(screen.getByText('Billing design')).toBeTruthy();
    expect(calls('/api/setup/suggested-docs').length).toBeGreaterThan(0);
  });

  it('T20-A1 a proposed and chosen page enters spec_documents as a Confluence page with its id', async () => {
    install({ status: 200, body: { pages: PROPOSED } });
    await toDocuments();
    await setChecked(/payments runbook/i, true);
    await setChecked(/billing design/i, false);
    const body = await createBoard();
    expect(body.spec_documents).toEqual([{ kind: 'confluence', ref: '9001' }]);
  });

  it('T20-A1 a proposed and removed page does not enter spec_documents', async () => {
    install({ status: 200, body: { pages: PROPOSED } });
    await toDocuments();
    await setChecked(/payments runbook/i, false);
    await setChecked(/billing design/i, false);
    const body = await createBoard();
    expect(body.spec_documents).toEqual([]);
  });

  it('T20-A1 the URL of a Confluence page added by hand enters as a page with its id', async () => {
    install({ status: 200, body: { pages: [] } });
    await toDocuments();
    fireEvent.change(await screen.findByLabelText(/page url/i), { target: { value: SITE_PAGE_URL } });
    fireEvent.click(screen.getByRole('button', { name: /add page/i }));
    expect(await screen.findByText(/payments.runbook|777/i)).toBeTruthy();
    const body = await createBoard();
    expect(body.spec_documents).toEqual([{ kind: 'confluence', ref: '777' }]);
  });

  it('T20-A1 the repository path added by hand enters as a repository file', async () => {
    install({ status: 200, body: { pages: [] } });
    await toDocuments();
    fireEvent.change(await screen.findByLabelText(/repository path/i), {
      target: { value: 'docs/architecture.md' },
    });
    fireEvent.click(screen.getByRole('button', { name: /add path/i }));
    expect(await screen.findByText('docs/architecture.md')).toBeTruthy();
    const body = await createBoard();
    expect(body.spec_documents).toEqual([{ kind: 'repo_file', ref: 'docs/architecture.md' }]);
  });

  it('T20-A1 proposed pages, URLs and paths add up', async () => {
    install({ status: 200, body: { pages: PROPOSED } });
    await toDocuments();
    await setChecked(/payments runbook/i, true);
    await setChecked(/billing design/i, false);
    fireEvent.change(await screen.findByLabelText(/page url/i), { target: { value: SITE_PAGE_URL } });
    fireEvent.click(screen.getByRole('button', { name: /add page/i }));
    fireEvent.change(await screen.findByLabelText(/repository path/i), {
      target: { value: 'README.md' },
    });
    fireEvent.click(screen.getByRole('button', { name: /add path/i }));
    const body = await createBoard();
    expect(body.spec_documents).toEqual(
      expect.arrayContaining([
        { kind: 'confluence', ref: '9001' },
        { kind: 'confluence', ref: '777' },
        { kind: 'repo_file', ref: 'README.md' },
      ]),
    );
    expect(body.spec_documents).toHaveLength(3);
  });

  it('T20-A1 if the Teamwork Graph answers with an error the list is empty and the wizard continues', async () => {
    install({
      status: 502,
      body: { error: 'upstream_error', message: 'The graph did not answer', detail: null },
    });
    await toDocuments();
    expect(screen.queryByRole('checkbox')).toBeNull();
    expect(await screen.findByLabelText(/page url/i)).toBeTruthy();
    const body = await createBoard();
    expect(body.spec_documents).toEqual([]);
    expect(body.tiles).toHaveLength(7);
  });

  it('T20-A1 if the suggestions call does not arrive the list is empty and the wizard continues', async () => {
    install('reject');
    await toDocuments();
    expect(screen.queryByRole('checkbox')).toBeNull();
    const body = await createBoard();
    expect(body.spec_documents).toEqual([]);
  });

  it('T20-A1 with empty pages the wizard continues and creates the board without documents', async () => {
    install({ status: 200, body: { pages: [] } });
    await toDocuments();
    const body = await createBoard();
    expect(body.spec_documents).toEqual([]);
  });
});
