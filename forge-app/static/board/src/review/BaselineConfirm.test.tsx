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

const TILE_TITLES = ['Architecture', 'API & contracts', 'Data model'];

const STATEMENTS = [
  'Inter-service events go through Kafka',
  'Customer records live in Postgres',
  'Code is released under the MIT license',
];

type Call = { path: string; method?: string; body?: unknown };

function tiles() {
  return TILE_TITLES.map((title, i) => ({
    id: `t-${i}`,
    title,
    description: `${title} description`,
    biome: 'montagna',
    pawn_set: 'torri',
    color: 'inchiostro',
    q: i,
    r: 0,
    sources: {},
    deleted_at: null,
  }));
}

function draftItems() {
  return STATEMENTS.map((statement, i) => ({
    draft_id: `d-${i}`,
    decision: { statement, quote: `quote ${i}` },
    tile_id: i < 2 ? `t-${i}` : null,
    status: 'pending',
    quote: `quote ${i}`,
    chunk_text: `Context before quote ${i} and after.`,
    section_path: `Doc > Section ${i}`,
    quote_start: 15,
    quote_end: 15 + `quote ${i}`.length,
  }));
}

function install(reviewResponse: { status: number; body: unknown } = { status: 200, body: { job_id: null } }) {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return {
        status: 200,
        body: {
          status: 'draft',
          board_project_key: 'HELM',
          job: { id: 'job-1', type: 'build_baseline', status: 'done', error: null },
          board: { id: 'b-1', status: 'draft', jira_project_key: 'HELM' },
          tiles: tiles(),
        },
      };
    }
    if (call.path === '/api/baseline/draft') return { status: 200, body: { items: draftItems() } };
    if (call.path === '/api/baseline/review') return reviewResponse;
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function reviewCalls() {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path === '/api/baseline/review');
}

type ReviewBody = {
  confirm: boolean;
  items: { draft_id: string; action: string; tile_id?: string }[];
};

function itemRoot(statement: string): HTMLElement {
  let current: HTMLElement | null = screen.getByText(statement);
  while (current) {
    const others = STATEMENTS.filter((s) => s !== statement);
    const text = current.textContent ?? '';
    if (
      within(current).queryAllByRole('button').length > 0 &&
      others.every((s) => !text.includes(s))
    ) {
      return current;
    }
    current = current.parentElement;
  }
  throw new Error(`no item container for ${statement}`);
}

describe('BaselineConfirm', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T3-A1 scarta una decisione, sposta un altra e conferma: il corpo porta le azioni scelte', async () => {
    install();
    render(<App />);
    await screen.findByText(STATEMENTS[0]);

    fireEvent.click(within(itemRoot(STATEMENTS[0])).getByRole('button', { name: /accept/i }));
    fireEvent.click(within(itemRoot(STATEMENTS[1])).getByRole('button', { name: /discard/i }));

    const moveScope = itemRoot(STATEMENTS[2]);
    const selector = within(moveScope).getByRole('combobox');
    fireEvent.change(selector, { target: { value: 't-1' } });

    fireEvent.click(screen.getByRole('button', { name: /confirm baseline/i }));

    await waitFor(() => expect(reviewCalls()).toHaveLength(1));
    const call = reviewCalls()[0];
    expect(call.method).toBe('POST');
    const body = call.body as ReviewBody;
    expect(body.confirm).toBe(true);
    const byId = Object.fromEntries(body.items.map((i) => [i.draft_id, i]));
    expect(byId['d-1'].action).toBe('discard');
    expect(byId['d-2'].action).toBe('move');
    expect(byId['d-2'].tile_id).toBe('t-1');
  });

  it('T3-A1 accetta esplicitamente una decisione e il corpo la riporta come accept', async () => {
    install();
    render(<App />);
    await screen.findByText(STATEMENTS[0]);

    for (const statement of STATEMENTS) {
      fireEvent.click(within(itemRoot(statement)).getByRole('button', { name: /accept/i }));
    }
    fireEvent.click(screen.getByRole('button', { name: /confirm baseline/i }));

    await waitFor(() => expect(reviewCalls()).toHaveLength(1));
    const body = reviewCalls()[0].body as ReviewBody;
    expect(body.items.find((i) => i.draft_id === 'd-0')?.action).toBe('accept');
  });

  it('T3-A2 mostra quante bozze non riviste saranno accettate prima di inviare', async () => {
    install();
    render(<App />);
    await screen.findByText(STATEMENTS[0]);

    fireEvent.click(within(itemRoot(STATEMENTS[1])).getByRole('button', { name: /discard/i }));
    fireEvent.click(screen.getByRole('button', { name: /confirm baseline/i }));

    expect(await screen.findByText(/2 not reviewed will be accepted/i)).toBeTruthy();
    expect(reviewCalls()).toHaveLength(0);
  });

  it('T3-A2 dopo l avviso la conferma invia la richiesta con confirm vero', async () => {
    install();
    render(<App />);
    await screen.findByText(STATEMENTS[0]);

    fireEvent.click(screen.getByRole('button', { name: /confirm baseline/i }));
    expect(await screen.findByText(/3 not reviewed will be accepted/i)).toBeTruthy();
    expect(reviewCalls()).toHaveLength(0);

    const buttons = screen.getAllByRole('button', { name: /confirm/i });
    fireEvent.click(buttons[buttons.length - 1]);

    await waitFor(() => expect(reviewCalls()).toHaveLength(1));
    expect((reviewCalls()[0].body as ReviewBody).confirm).toBe(true);
  });

  it('T3-A3 se il backend rifiuta con invalid_state la pagina mostra l errore', async () => {
    install({
      status: 409,
      body: { error: 'invalid_state', message: 'The baseline was already confirmed', detail: null },
    });
    render(<App />);
    await screen.findByText(STATEMENTS[0]);

    fireEvent.click(within(itemRoot(STATEMENTS[0])).getByRole('button', { name: /accept/i }));
    fireEvent.click(within(itemRoot(STATEMENTS[1])).getByRole('button', { name: /accept/i }));
    fireEvent.click(within(itemRoot(STATEMENTS[2])).getByRole('button', { name: /accept/i }));
    fireEvent.click(screen.getByRole('button', { name: /confirm baseline/i }));

    expect(await screen.findByText(/already confirmed/i)).toBeTruthy();
  });
});
