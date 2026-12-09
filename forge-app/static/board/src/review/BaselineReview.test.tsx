import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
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

const REPO_URL = 'https://bitbucket.org/acme/widgets';
const TOKEN = 'bb-secret-token-1234';

const TILES = [
  ['Architecture', 0, 0],
  ['API & contracts', 1, -1],
  ['Data model', 1, 0],
  ['Non-functional', 0, 1],
  ['Release & process', -1, 1],
  ['Functional scope', -1, 0],
  ['Technology', 0, -1],
] as const;

const KAFKA_QUOTE = 'All inter-service communication will use Kafka topics';
const KAFKA_STATEMENT = 'Inter-service events go through Kafka';
const LICENSE_QUOTE = 'We ship under the MIT license';
const LICENSE_STATEMENT = 'Code is released under the MIT license';

const DRAFT_ITEMS = [
  {
    draft_id: 'd-1',
    decision: { statement: KAFKA_STATEMENT, quote: KAFKA_QUOTE },
    tile_id: 't-0',
    status: 'pending',
    quote: KAFKA_QUOTE,
    chunk_text: `Services must stay decoupled. ${KAFKA_QUOTE}. Retries are idempotent.`,
    section_path: 'Architecture > Messaging',
    quote_start: 32,
    quote_end: 32 + KAFKA_QUOTE.length,
  },
  {
    draft_id: 'd-2',
    decision: { statement: LICENSE_STATEMENT, quote: LICENSE_QUOTE },
    tile_id: null,
    status: 'pending',
    quote: LICENSE_QUOTE,
    chunk_text: `${LICENSE_QUOTE}.`,
    section_path: 'Widgets > Licensing',
    quote_start: 0,
    quote_end: LICENSE_QUOTE.length,
  },
];

type Call = { path: string; method?: string; body?: unknown };

function tiles() {
  return TILES.map(([title, q, r], i) => ({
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
  }));
}

function draftBoard(job: unknown) {
  return {
    status: 'draft',
    board_project_key: 'HELM',
    job,
    board: { id: 'b-1', status: 'draft', jira_project_key: 'HELM' },
    tiles: tiles(),
  };
}

function calls(path: string) {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path.split('?')[0] === path);
}

function ancestorWith(start: Element, test: (element: Element) => boolean): Element | null {
  let current: Element | null = start;
  while (current) {
    if (test(current)) return current;
    current = current.parentElement;
  }
  return null;
}

function itemScope(mark: Element, statement: string, label: RegExp, otherStatement: string) {
  const withStatement = ancestorWith(mark, (e) => (e.textContent ?? '').includes(statement));
  expect(withStatement, `statement ${statement}`).not.toBeNull();
  const scope = ancestorWith(withStatement!, (e) => label.test(e.textContent ?? ''));
  expect(scope, `label ${label}`).not.toBeNull();
  expect(scope!.textContent).not.toContain(otherStatement);
}

describe('BaselineReview', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it(
    'T2-A1 dopo la creazione avvia l estrazione, mostra l avanzamento e poi le bozze con la citazione evidenziata',
    async () => {
      let created = false;
      let jobPolls = 0;
      let finished = false;
      invokeRemote.mockImplementation(async (call: Call) => {
        const method = call.method ?? 'GET';
        if (call.path.startsWith('/api/board') && method === 'GET') {
          if (!created) {
            return { status: 200, body: { status: 'none', board_project_key: null, job: null } };
          }
          const job = {
            id: 'job-1',
            type: 'build_baseline',
            status: finished ? 'done' : 'running',
            error: null,
          };
          return { status: 200, body: draftBoard(job) };
        }
        if (call.path === '/api/setup/repository/verify') {
          return { status: 200, body: { workspace: 'acme', slug: 'widgets', name: 'Widgets' } };
        }
        if (call.path === '/api/setup/board') {
          created = true;
          return { status: 200, body: { board_id: 'b-1' } };
        }
        if (call.path === '/api/baseline/extract') {
          return { status: 200, body: { job_id: 'job-1' } };
        }
        if (call.path === '/api/jobs/job-1') {
          jobPolls += 1;
          if (jobPolls >= 3) finished = true;
          return {
            status: 200,
            body: {
              id: 'job-1',
              type: 'build_baseline',
              status: finished ? 'done' : 'running',
              phase: finished ? 'process' : 'download',
              progress: finished ? 100 : 40,
              error: null,
              result: null,
            },
          };
        }
        if (call.path === '/api/baseline/draft') {
          return { status: 200, body: { items: DRAFT_ITEMS } };
        }
        return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
      });

      render(<App />);
      fireEvent.click(await screen.findByRole('button', { name: /repository/i }));
      fireEvent.change(await screen.findByLabelText(/repository url/i), {
        target: { value: REPO_URL },
      });
      fireEvent.change(screen.getByLabelText(/token/i), { target: { value: TOKEN } });
      fireEvent.click(screen.getByRole('button', { name: /verify/i }));
      fireEvent.click(await screen.findByRole('button', { name: /create board/i }));

      await waitFor(() => expect(calls('/api/baseline/extract')).toHaveLength(1));
      expect(calls('/api/baseline/extract')[0].method).toBe('POST');
      const order = invokeRemote.mock.calls.map((c) => (c[0] as Call).path);
      expect(order.indexOf('/api/setup/board')).toBeLessThan(order.indexOf('/api/baseline/extract'));

      await waitFor(
        () => {
          const bar = screen.queryByRole('progressbar') ?? screen.queryByText(/40\s*%/);
          expect(bar).not.toBeNull();
        },
        { timeout: 8000 },
      );

      await waitFor(() => expect(screen.getByText(KAFKA_STATEMENT)).toBeTruthy(), {
        timeout: 15000,
      });
      expect(screen.getByText(LICENSE_STATEMENT)).toBeTruthy();
      expect(calls('/api/baseline/draft').length).toBeGreaterThan(0);

      const marks = Array.from(document.querySelectorAll('mark'));
      const kafkaMark = marks.find((m) => m.textContent === KAFKA_QUOTE);
      const licenseMark = marks.find((m) => m.textContent === LICENSE_QUOTE);
      expect(kafkaMark).toBeTruthy();
      expect(licenseMark).toBeTruthy();
      const kafkaChunk = ancestorWith(kafkaMark!, (e) =>
        (e.textContent ?? '').includes('Services must stay decoupled.'),
      );
      expect(kafkaChunk).not.toBeNull();
      expect(kafkaChunk!.textContent).toContain('Retries are idempotent.');

      itemScope(kafkaMark!, KAFKA_STATEMENT, /Architecture/, LICENSE_STATEMENT);
      itemScope(licenseMark!, LICENSE_STATEMENT, /Other/i, KAFKA_STATEMENT);
    },
    30000,
  );

  it('T2-A4 job fallito mostra l errore e Retry extraction richiama l estrazione', async () => {
    let restarted = false;
    invokeRemote.mockImplementation(async (call: Call) => {
      const method = call.method ?? 'GET';
      if (call.path.startsWith('/api/board') && method === 'GET') {
        const job = restarted
          ? { id: 'job-2', type: 'build_baseline', status: 'running', error: null }
          : { id: 'job-1', type: 'build_baseline', status: 'failed', error: 'model_unavailable' };
        return { status: 200, body: draftBoard(job) };
      }
      if (call.path === '/api/baseline/extract') {
        restarted = true;
        return { status: 200, body: { job_id: 'job-2' } };
      }
      if (call.path.startsWith('/api/jobs/')) {
        return {
          status: 200,
          body: {
            id: 'job-2',
            type: 'build_baseline',
            status: 'running',
            phase: 'process',
            progress: 10,
            error: null,
            result: null,
          },
        };
      }
      if (call.path === '/api/baseline/draft') {
        return { status: 200, body: { items: [] } };
      }
      return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
    });

    render(<App />);
    expect(await screen.findByText(/model_unavailable|unavailable/i)).toBeTruthy();
    expect(calls('/api/baseline/extract')).toHaveLength(0);

    fireEvent.click(await screen.findByRole('button', { name: /retry extraction/i }));

    await waitFor(() => expect(calls('/api/baseline/extract')).toHaveLength(1));
    expect(calls('/api/baseline/extract')[0].method).toBe('POST');
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: /retry extraction/i })).toBeNull(),
    );
  });

  it('T2-A3 job fallito per tetto di spesa mostra il messaggio del tetto raggiunto', async () => {
    invokeRemote.mockImplementation(async (call: Call) => {
      const method = call.method ?? 'GET';
      if (call.path.startsWith('/api/board') && method === 'GET') {
        return {
          status: 200,
          body: draftBoard({
            id: 'job-1',
            type: 'build_baseline',
            status: 'failed',
            error: 'budget_exceeded',
          }),
        };
      }
      if (call.path === '/api/baseline/extract') {
        return {
          status: 429,
          body: { error: 'budget_exceeded', message: 'Daily spending limit reached', detail: null },
        };
      }
      return { status: 200, body: { items: [] } };
    });

    render(<App />);
    expect((await screen.findAllByText(/budget|spending|limit/i)).length).toBeGreaterThan(0);
    fireEvent.click(await screen.findByRole('button', { name: /retry extraction/i }));
    await waitFor(() => expect(calls('/api/baseline/extract')).toHaveLength(1));
    expect((await screen.findAllByText(/budget|spending|limit/i)).length).toBeGreaterThan(0);
  });
});
