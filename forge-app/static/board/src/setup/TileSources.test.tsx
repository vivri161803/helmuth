import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote, makeDecision, makeTiles, type Call } from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

type Item = { group: string; value: string; label: string; folder?: boolean };
type SearchParams = { kind: string; q: string; path: string | null };
type Reply = { status: number; items?: Item[] };

type World = {
  answer: (params: SearchParams) => Reply;
};

const WAIT = { timeout: 4000 };

const PAGE: Item = {
  group: 'confluence_pages',
  value: 'ENG › Payments runbook',
  label: 'Payments runbook',
};
const EPIC: Item = { group: 'jira_epics', value: 'HELM-1', label: 'HELM-1 Checkout redesign' };
const COMPONENT: Item = {
  group: 'jira_components',
  value: 'billing-api',
  label: 'billing-api',
};
const LABEL: Item = { group: 'jira_labels', value: 'payments', label: 'payments' };
const FILE: Item = {
  group: 'repo_paths',
  value: 'src/payments/charge.py',
  label: 'src/payments/charge.py',
  folder: false,
};
const FOLDER: Item = { group: 'repo_paths', value: 'src', label: 'src', folder: true };

function paramsOf(path: string): SearchParams {
  const url = new URL(path, 'http://backend.local');
  return {
    kind: url.searchParams.get('kind') ?? '',
    q: url.searchParams.get('q') ?? '',
    path: url.searchParams.get('path'),
  };
}

function install(world: World) {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return {
        status: 200,
        body: {
          status: 'active',
          board_project_key: 'HELM',
          job: null,
          board: {
            id: 'b-1',
            status: 'active',
            is_demo: false,
            jira_project_key: 'HELM',
            repository: null,
            time_zero: '2026-01-01T00:00:00Z',
            last_refresh_at: null,
            budget_exceeded: false,
          },
          tiles: makeTiles(),
          decisions: [makeDecision('d-1', { tile_id: 't-arch', slot: 0 })],
          pending_count: 0,
          steps: [
            {
              seq: 1,
              type: 'baseline_confirmed',
              occurred_at: '2026-01-01T00:00:00Z',
              changed_decisions: [],
              changed_tiles: makeTiles(),
            },
          ],
        },
      };
    }
    if (call.path === '/api/tiles' && method === 'POST') {
      return { status: 200, body: { ...(call.body as object), id: 't-new', deleted_at: null } };
    }
    if (call.path.startsWith('/api/sources/search') && method === 'GET') {
      const reply = world.answer(paramsOf(call.path));
      if (reply.status !== 200) {
        return {
          status: reply.status,
          body: { error: 'upstream_error', message: 'The source did not answer', detail: null },
        };
      }
      return { status: 200, body: { items: reply.items ?? [] } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function searchCalls(): SearchParams[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path.startsWith('/api/sources/search'))
    .map((c) => paramsOf(c.path));
}

function createCalls(): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path === '/api/tiles' && c.method === 'POST');
}

async function openEditor() {
  render(<App />);
  await screen.findAllByTestId('tile-hex');
  const spot = Array.from(document.querySelectorAll<HTMLElement>('.hex-empty')).find(
    (el) => el.getAttribute('data-q') === '2' && el.getAttribute('data-r') === '-2',
  );
  if (!spot) throw new Error('no free spot');
  fireEvent.click(within(spot).getByRole('button', { name: /create a new tile here/i }));
  return screen.findByRole('dialog');
}

const CONFLUENCE = 'Confluence pages';
const JIRA = 'Jira: epics, components, labels';
const REPO = 'Paths in the Bitbucket repository';

function field(dialog: HTMLElement, title: string): HTMLInputElement {
  return within(dialog).getByLabelText(title) as HTMLInputElement;
}

function browseButtons(dialog: HTMLElement): HTMLElement[] {
  return within(dialog).getAllByRole('button', { name: /browse/i });
}

function type(dialog: HTMLElement, title: string, text: string) {
  fireEvent.change(field(dialog, title), { target: { value: text } });
}

function paste(dialog: HTMLElement, title: string, text: string) {
  const input = field(dialog, title);
  fireEvent.paste(input, { clipboardData: { getData: () => text } });
  fireEvent.change(input, { target: { value: text } });
}

async function choose(dialog: HTMLElement, label: string) {
  const entry = await within(dialog).findByText(label, undefined, WAIT);
  fireEvent.click(entry);
}

async function chip(dialog: HTMLElement, pattern: RegExp) {
  return within(dialog).findByRole('button', { name: pattern }, WAIT);
}

function fillAndCreate(dialog: HTMLElement) {
  fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: 'Payments' } });
  fireEvent.change(within(dialog).getByLabelText(/^description$/i), {
    target: { value: 'Gateway and fraud checks' },
  });
  fireEvent.click(within(dialog).getByRole('button', { name: 'Create the tile' }));
}

describe('Fonti della tile con ricerca (T27)', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T27-A1 scrivendo due caratteri nel gruppo Confluence compare il menù e la scelta entra nel gruppo', async () => {
    install({ answer: () => ({ status: 200, items: [PAGE] }) });
    const dialog = await openEditor();
    type(dialog, CONFLUENCE, 'pay');
    await choose(dialog, PAGE.label);
    await chip(dialog, /remove .*payments runbook/i);
    expect(searchCalls().some((c) => c.kind === 'confluence_pages' && c.q === 'pay')).toBe(true);
  });

  it('T27-A1 con un solo carattere non parte nessuna ricerca', async () => {
    install({ answer: () => ({ status: 200, items: [PAGE] }) });
    const dialog = await openEditor();
    type(dialog, CONFLUENCE, 'p');
    await new Promise((resolve) => setTimeout(resolve, 900));
    expect(searchCalls()).toHaveLength(0);
    expect(within(dialog).queryByText(PAGE.label)).toBeNull();
  });

  it('T27-A1 nel gruppo Jira la ricerca usa il tipo scelto e la scelta entra nel gruppo', async () => {
    install({
      answer: ({ kind }) => ({
        status: 200,
        items: kind === 'jira_components' ? [COMPONENT] : kind === 'jira_epics' ? [EPIC] : [],
      }),
    });
    const dialog = await openEditor();
    type(dialog, JIRA, 'chec');
    await choose(dialog, EPIC.label);
    await chip(dialog, /remove .*helm-1/i);
    expect(searchCalls().some((c) => c.kind === 'jira_epics' && c.q === 'chec')).toBe(true);

    fireEvent.change(within(dialog).getByLabelText('Jira reference type'), {
      target: { value: 'jira_components' },
    });
    type(dialog, JIRA, 'bill');
    await choose(dialog, COMPONENT.label);
    await chip(dialog, /remove .*billing-api/i);
    expect(searchCalls().some((c) => c.kind === 'jira_components' && c.q === 'bill')).toBe(true);
  });

  it('T27-A1 nel gruppo del repository la ricerca cerca file e cartelle e la scelta entra nel gruppo', async () => {
    install({ answer: () => ({ status: 200, items: [FILE] }) });
    const dialog = await openEditor();
    type(dialog, REPO, 'charge');
    await choose(dialog, FILE.label);
    await chip(dialog, /remove src\/payments\/charge\.py/i);
    expect(searchCalls().some((c) => c.kind === 'repo_paths' && c.q === 'charge')).toBe(true);
  });

  it('T27-A2 Browse nel gruppo Confluence mostra l elenco senza scrivere e permette di sceglierne uno', async () => {
    install({ answer: () => ({ status: 200, items: [PAGE] }) });
    const dialog = await openEditor();
    expect(browseButtons(dialog)).toHaveLength(3);
    fireEvent.click(browseButtons(dialog)[0]);
    await choose(dialog, PAGE.label);
    await chip(dialog, /remove .*payments runbook/i);
    expect(searchCalls().some((c) => c.kind === 'confluence_pages' && c.q === '')).toBe(true);
  });

  it('T27-A2 Browse nel gruppo Jira elenca secondo il tipo scelto', async () => {
    install({
      answer: ({ kind }) => ({
        status: 200,
        items: kind === 'jira_labels' ? [LABEL] : kind === 'jira_epics' ? [EPIC] : [],
      }),
    });
    const dialog = await openEditor();
    fireEvent.click(browseButtons(dialog)[1]);
    await choose(dialog, EPIC.label);
    await chip(dialog, /remove .*helm-1/i);

    fireEvent.change(within(dialog).getByLabelText('Jira reference type'), {
      target: { value: 'jira_labels' },
    });
    fireEvent.click(browseButtons(dialog)[1]);
    await choose(dialog, LABEL.label);
    await chip(dialog, /remove .*payments/i);
    expect(searchCalls().some((c) => c.kind === 'jira_labels' && c.q === '')).toBe(true);
  });

  it('T27-A2 Browse nel gruppo del repository parte dalla radice senza cartella', async () => {
    install({ answer: () => ({ status: 200, items: [FOLDER, FILE] }) });
    const dialog = await openEditor();
    fireEvent.click(browseButtons(dialog)[2]);
    await within(dialog).findByText(FOLDER.label, undefined, WAIT);
    await within(dialog).findByText(FILE.label, undefined, WAIT);
    const first = searchCalls().find((c) => c.kind === 'repo_paths');
    expect(first?.q).toBe('');
    expect(first?.path ?? '').toBe('');
  });

  it('T27-A2 Browse del repository entra in una sottocartella', async () => {
    install({
      answer: ({ kind, path }) => ({
        status: 200,
        items: kind === 'repo_paths' ? (path === 'src' ? [FILE] : [FOLDER]) : [],
      }),
    });
    const dialog = await openEditor();
    fireEvent.click(browseButtons(dialog)[2]);
    await choose(dialog, FOLDER.label);
    await within(dialog).findByText(FILE.label, undefined, WAIT);
    expect(
      searchCalls().some((c) => c.kind === 'repo_paths' && c.q === '' && c.path === 'src'),
    ).toBe(true);
    expect(within(dialog).queryAllByRole('button', { name: /^remove /i })).toHaveLength(0);
    await choose(dialog, FILE.label);
    await chip(dialog, /remove src\/payments\/charge\.py/i);
  });

  it('T27-A3 un link riconosciuto aggiunge il riferimento al gruppo giusto', async () => {
    install({
      answer: ({ kind }) => ({ status: 200, items: kind === 'link' ? [EPIC] : [] }),
    });
    const dialog = await openEditor();
    const url = 'https://site.example.net/browse/HELM-1';
    paste(dialog, CONFLUENCE, url);
    await chip(dialog, /remove .*helm-1/i);
    expect(searchCalls().some((c) => c.kind === 'link' && c.q === url)).toBe(true);
    fillAndCreate(dialog);
    await waitFor(() => expect(createCalls()).toHaveLength(1));
    const sources = (createCalls()[0].body as { sources: Record<string, string[]> }).sources;
    expect(sources.jira_epics).toEqual(['HELM-1']);
    expect(sources.confluence_pages).toEqual([]);
  });

  it('T27-A3 un link a un file del repository incollato altrove va nei percorsi', async () => {
    install({
      answer: ({ kind }) => ({ status: 200, items: kind === 'link' ? [FILE] : [] }),
    });
    const dialog = await openEditor();
    paste(dialog, JIRA, 'https://bitbucket.org/acme/widgets/src/main/src/payments/charge.py');
    await chip(dialog, /remove src\/payments\/charge\.py/i);
  });

  it('T27-A3 un link non riconosciuto mostra un messaggio e non aggiunge nulla', async () => {
    install({ answer: () => ({ status: 200, items: [] }) });
    const dialog = await openEditor();
    paste(dialog, CONFLUENCE, 'https://example.com/some/page');
    await within(dialog).findByText(/recogni[sz]ed|recogni[sz]e/i, undefined, WAIT);
    expect(within(dialog).queryAllByRole('button', { name: /^remove /i })).toHaveLength(0);
    expect(searchCalls().some((c) => c.kind === 'link')).toBe(true);
  });

  it('T27-A4 se la ricerca risponde con errore l editor dice che non è disponibile', async () => {
    install({ answer: () => ({ status: 502 }) });
    const dialog = await openEditor();
    type(dialog, CONFLUENCE, 'pay');
    await within(dialog).findByText(/search .*(not available|unavailable)/i, undefined, WAIT);
  });

  it('T27-A4 se Browse risponde con errore l editor dice che la ricerca non è disponibile', async () => {
    install({ answer: () => ({ status: 502 }) });
    const dialog = await openEditor();
    fireEvent.click(browseButtons(dialog)[2]);
    await within(dialog).findByText(/search .*(not available|unavailable)/i, undefined, WAIT);
  });

  it('T27-A4 con la ricerca non disponibile l inserimento a mano resta possibile', async () => {
    install({ answer: () => ({ status: 502 }) });
    const dialog = await openEditor();
    type(dialog, REPO, 'src/payments/**');
    await within(dialog).findByText(/search .*(not available|unavailable)/i, undefined, WAIT);
    fireEvent.click(within(dialog).getByRole('button', { name: `Add to ${REPO}` }));
    await chip(dialog, /remove src\/payments\/\*\*/i);
    fillAndCreate(dialog);
    await waitFor(() => expect(createCalls()).toHaveLength(1));
    const sources = (createCalls()[0].body as { sources: Record<string, string[]> }).sources;
    expect(sources.repo_paths).toEqual(['src/payments/**']);
  });

  it('T27-A5 i riferimenti scelti dalla ricerca finiscono nelle sources nello stesso formato', async () => {
    install({
      answer: ({ kind }) => ({
        status: 200,
        items:
          kind === 'confluence_pages'
            ? [PAGE]
            : kind === 'jira_labels'
              ? [LABEL]
              : kind === 'repo_paths'
                ? [FILE]
                : [],
      }),
    });
    const dialog = await openEditor();
    type(dialog, CONFLUENCE, 'pay');
    await choose(dialog, PAGE.label);
    await chip(dialog, /remove .*payments runbook/i);

    fireEvent.change(within(dialog).getByLabelText('Jira reference type'), {
      target: { value: 'jira_labels' },
    });
    fireEvent.click(browseButtons(dialog)[1]);
    await choose(dialog, LABEL.label);
    await chip(dialog, /remove .*payments$/i);

    type(dialog, REPO, 'charge');
    await choose(dialog, FILE.label);
    await chip(dialog, /remove src\/payments\/charge\.py/i);

    fireEvent.change(within(dialog).getByLabelText('Jira reference type'), {
      target: { value: 'jira_epics' },
    });
    type(dialog, JIRA, 'HELM-9');
    fireEvent.click(within(dialog).getByRole('button', { name: `Add to ${JIRA}` }));

    fillAndCreate(dialog);
    await waitFor(() => expect(createCalls()).toHaveLength(1));
    expect((createCalls()[0].body as { sources: unknown }).sources).toEqual({
      confluence_pages: [PAGE.value],
      jira_epics: expect.arrayContaining(['HELM-9']),
      jira_components: [],
      jira_labels: [LABEL.value],
      repo_paths: [FILE.value],
    });
  });
});
