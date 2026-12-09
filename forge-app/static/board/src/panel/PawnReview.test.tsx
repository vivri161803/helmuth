import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  invokeRemote,
  makeDecision,
  makeTiles,
  type Call,
} from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

type Evidence = {
  source: string;
  ref: string;
  url: string | null;
  excerpt: string;
  nli: string;
  committed: boolean;
};

const FIRST_EVIDENCE: Evidence = {
  source: 'jira',
  ref: 'HELM-1',
  url: null,
  excerpt: 'Lets move to MongoDB',
  nli: 'contradict',
  committed: false,
};

const SECOND_EVIDENCE: Evidence = {
  source: 'jira',
  ref: 'HELM-2',
  url: null,
  excerpt: 'We adopt MongoDB as the primary database',
  nli: 'contradict',
  committed: true,
};

function transition(lastSeq: number, evidence: Evidence[]) {
  return {
    transition_id: 'tr-1',
    decision_id: 'd1',
    statement: 'PostgreSQL as primary database',
    from_state: 'confirmed',
    to_state: 'challenged',
    relation: 'challenges',
    new_statement: null,
    new_tile_id: null,
    pending_tile_id: null,
    evidence,
    confidence: 0.9,
    last_seq: lastSeq,
    board_url: 'https://example.atlassian.net/board',
  };
}

type Scenario = {
  reviewStatus?: number;
  reviewBody?: unknown;
};

function pendingDecision() {
  return makeDecision('d1', {
    statement: 'PostgreSQL as primary database',
    state: 'challenged',
    open_transition_id: 'tr-1',
    last_transition_id: 'tr-1',
    pending_state: 'challenged',
    accepted_at: null,
  });
}

function install(scenario: Scenario = {}) {
  const world = { decision: pendingDecision(), reviewed: false };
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
          decisions: [world.decision],
          pending_count: world.reviewed ? 0 : 1,
          steps: [],
        },
      };
    }
    if (call.path === '/api/transitions/pending' && method === 'GET') {
      return {
        status: 200,
        body: { items: world.reviewed ? [] : [transition(7, [FIRST_EVIDENCE])] },
      };
    }
    if (call.path === '/api/transitions/tr-1/review' && method === 'POST') {
      if (scenario.reviewStatus && scenario.reviewStatus !== 200) {
        return { status: scenario.reviewStatus, body: scenario.reviewBody };
      }
      world.reviewed = true;
      const body = call.body as { outcome: string; state?: string; statement?: string; tile_id?: string };
      world.decision = makeDecision('d1', {
        statement: body.statement ?? 'PostgreSQL as primary database',
        state: body.outcome === 'confirmed' ? 'challenged' : (body.state ?? 'confirmed'),
        tile_id: body.tile_id ?? 't-arch',
        last_transition_id: 'tr-1',
        accepted_at: null,
      });
      return { status: 200, body: { steps: [] } };
    }
    if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path)) {
      return { status: 200, body: { decision: {}, facts: [], pending: [] } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function reviewCalls(): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path === '/api/transitions/tr-1/review' && c.method === 'POST');
}

async function openPanel(): Promise<HTMLElement> {
  await screen.findAllByTestId('pawn');
  const el = screen
    .getAllByTestId('pawn')
    .find((p) => p.getAttribute('data-decision-id') === 'd1') as HTMLElement;
  fireEvent.click(el);
  return screen.findByRole('dialog');
}

describe('PawnPanel review', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T8-A1 il pannello mostra prove e verdetto della transizione provvisoria', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    expect(await within(panel).findByText('Lets move to MongoDB')).toBeTruthy();
    expect(within(panel).getByText(/HELM-1/)).toBeTruthy();
    expect(within(panel).getByRole('button', { name: 'Confirm' })).toBeTruthy();
    expect(within(panel).getByRole('button', { name: 'Correct' })).toBeTruthy();
  });

  it('T8-A1 Conferma invia outcome confirmed con expected_seq visto', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    await within(panel).findByText('Lets move to MongoDB');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(reviewCalls()).toHaveLength(1));
    expect(reviewCalls()[0].body).toEqual({ outcome: 'confirmed', expected_seq: 7 });
  });

  it('T8-A1 dopo la conferma il segno da confermare sparisce e il contatore scende', async () => {
    install();
    render(<App />);
    expect(await screen.findByText(/1 to confirm/)).toBeTruthy();
    const panel = await openPanel();
    await within(panel).findByText('Lets move to MongoDB');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(screen.queryByText(/1 to confirm/)).toBeNull());
    await waitFor(() => expect(screen.queryByText('To confirm')).toBeNull());
    expect(screen.queryByRole('button', { name: 'Confirm' })).toBeNull();
  });

  it('T8-A2 Correggi invia stato, testo e tile scelti dall utente', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    await within(panel).findByText('Lets move to MongoDB');
    fireEvent.click(within(panel).getByRole('button', { name: 'Correct' }));
    fireEvent.change(within(panel).getByRole('combobox', { name: /^state$/i }), {
      target: { value: 'superseded' },
    });
    fireEvent.change(within(panel).getByRole('textbox', { name: /^statement$/i }), {
      target: { value: 'MongoDB is the primary database' },
    });
    fireEvent.change(within(panel).getByRole('combobox', { name: /^tile$/i }), {
      target: { value: 't-data' },
    });
    fireEvent.click(within(panel).getByRole('button', { name: 'Save correction' }));
    await waitFor(() => expect(reviewCalls()).toHaveLength(1));
    expect(reviewCalls()[0].body).toEqual({
      outcome: 'corrected',
      expected_seq: 7,
      state: 'superseded',
      statement: 'MongoDB is the primary database',
      tile_id: 't-data',
    });
  });

  it('T8-A2 dopo la correzione la pedina mostra la versione dell utente nella nuova tile', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    await within(panel).findByText('Lets move to MongoDB');
    fireEvent.click(within(panel).getByRole('button', { name: 'Correct' }));
    fireEvent.change(within(panel).getByRole('textbox', { name: /^statement$/i }), {
      target: { value: 'MongoDB is the primary database' },
    });
    fireEvent.change(within(panel).getByRole('combobox', { name: /^tile$/i }), {
      target: { value: 't-data' },
    });
    fireEvent.click(within(panel).getByRole('button', { name: 'Save correction' }));
    await waitFor(() => {
      const el = screen
        .getAllByTestId('pawn')
        .find((p) => p.getAttribute('data-decision-id') === 'd1') as HTMLElement;
      expect(el.getAttribute('data-tile-id')).toBe('t-data');
    });
    expect(await screen.findByText('MongoDB is the primary database')).toBeTruthy();
    expect(screen.queryByText('To confirm')).toBeNull();
  });

  it('T8-A3 con stale_seq il pannello sostituisce la transizione e chiede di rivederla', async () => {
    install({
      reviewStatus: 409,
      reviewBody: {
        error: 'stale_seq',
        message: 'The transition changed',
        detail: transition(9, [FIRST_EVIDENCE, SECOND_EVIDENCE]),
      },
    });
    render(<App />);
    const panel = await openPanel();
    await within(panel).findByText('Lets move to MongoDB');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm' }));
    expect(
      await within(panel).findByText('We adopt MongoDB as the primary database'),
    ).toBeTruthy();
    expect(within(panel).getByRole('alert').textContent).toMatch(/again/i);
    expect(within(panel).getByRole('button', { name: 'Confirm' })).toBeTruthy();
  });

  it('T8-A3 dopo stale_seq una nuova conferma usa il seq della versione nuova', async () => {
    install({
      reviewStatus: 409,
      reviewBody: {
        error: 'stale_seq',
        message: 'The transition changed',
        detail: transition(9, [FIRST_EVIDENCE, SECOND_EVIDENCE]),
      },
    });
    render(<App />);
    const panel = await openPanel();
    await within(panel).findByText('Lets move to MongoDB');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm' }));
    await within(panel).findByText('We adopt MongoDB as the primary database');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(reviewCalls()).toHaveLength(2));
    expect(reviewCalls()[1].body).toEqual({ outcome: 'confirmed', expected_seq: 9 });
  });
});
