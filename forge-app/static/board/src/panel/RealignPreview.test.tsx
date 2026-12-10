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

const REASON = 'The team agreed that MongoDB is the way forward';
const ISSUE_URL = 'https://site.atlassian.net/browse/HELM-101';

type Fact = {
  seq: number;
  type: string;
  occurred_at: string;
  actor: string;
  summary: string;
  evidence: { source: string; ref: string; url: string | null; excerpt: string | null }[];
};

type Scenario = {
  decision?: ReturnType<typeof makeDecision>;
  facts?: Fact[];
  executeStatus?: number;
  executeBody?: unknown;
  openTransition?: boolean;
};

function supersededDecision() {
  return makeDecision('d1', {
    statement: 'MongoDB is the primary database',
    spec_statement: 'PostgreSQL as primary database',
    state: 'superseded',
    open_transition_id: null,
    last_transition_id: 'tr-1',
    accepted_at: null,
  });
}

function ticketFact(): Fact {
  return {
    seq: 12,
    type: 'realignment_executed',
    occurred_at: '2026-03-01T10:00:00Z',
    actor: 'account-1',
    summary: 'Opened ticket HELM-101 to realign the specification',
    evidence: [{ source: 'jira', ref: 'HELM-101', url: ISSUE_URL, excerpt: null }],
  };
}

function staleFact(): Fact {
  return {
    seq: 14,
    type: 'realignment_stale',
    occurred_at: '2026-03-02T10:00:00Z',
    actor: 'account-1',
    summary: 'The transition was reviewed again after the action',
    evidence: [{ source: 'jira', ref: 'HELM-101', url: ISSUE_URL, excerpt: null }],
  };
}

function install(scenario: Scenario = {}) {
  const world = {
    decision: scenario.decision ?? supersededDecision(),
    facts: scenario.facts ?? [],
    executed: false,
  };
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
          pending_count: scenario.openTransition ? 1 : 0,
          steps: [],
        },
      };
    }
    if (call.path === '/api/transitions/pending' && method === 'GET') {
      const items = scenario.openTransition
        ? [
            {
              transition_id: 'tr-2',
              decision_id: 'd1',
              statement: 'MongoDB is the primary database',
              from_state: 'confirmed',
              to_state: 'superseded',
              relation: 'supersedes',
              new_statement: 'MongoDB is the primary database',
              new_tile_id: null,
              pending_tile_id: null,
              evidence: [],
              confidence: 0.9,
              last_seq: 9,
              board_url: 'https://example.atlassian.net/board',
            },
          ]
        : [];
      return { status: 200, body: { items } };
    }
    if (call.path === '/api/realign/preview' && method === 'POST') {
      const body = call.body as { kind: string; reason?: string };
      if (body.kind === 'accept') {
        return {
          status: 200,
          body: {
            preview_id: 'pv-1',
            kind: 'accept',
            suggested: false,
            body: { reason: body.reason },
          },
        };
      }
      return {
        status: 200,
        body: {
          preview_id: 'pv-1',
          kind: 'open_ticket',
          suggested: false,
          body: {
            project_key: 'HELM',
            issue_type: 'Task',
            summary: 'Realign: PostgreSQL as primary database',
            description: 'Realign description body with the current MongoDB decision',
            labels: ['helmuth'],
            assignee_account_id: 'acc-1',
            assignee_name: 'Dana Developer',
          },
        },
      };
    }
    if (call.path === '/api/realign/pv-1/execute' && method === 'POST') {
      if (scenario.executeStatus && scenario.executeStatus !== 200) {
        return { status: scenario.executeStatus, body: scenario.executeBody };
      }
      world.executed = true;
      const preview = invokeRemote.mock.calls
        .map((c) => c[0] as Call)
        .find((c) => c.path === '/api/realign/preview');
      const kind = (preview?.body as { kind: string }).kind;
      if (kind === 'accept') {
        world.decision = makeDecision('d1', {
          statement: 'MongoDB is the primary database',
          spec_statement: 'PostgreSQL as primary database',
          state: 'confirmed',
          last_transition_id: 'tr-1',
          accepted_at: '2026-03-01T10:00:00Z',
        });
        world.facts = [
          {
            seq: 12,
            type: 'realignment_executed',
            occurred_at: '2026-03-01T10:00:00Z',
            actor: 'account-1',
            summary: `Accepted the current version: ${REASON}`,
            evidence: [],
          },
        ];
        return {
          status: 200,
          body: {
            status: 'executed',
            external_ref: null,
            external_url: null,
            external_version: null,
            steps: [],
          },
        };
      }
      world.facts = [ticketFact()];
      return {
        status: 200,
        body: {
          status: 'executed',
          external_ref: 'HELM-101',
          external_url: ISSUE_URL,
          external_version: null,
          steps: [],
        },
      };
    }
    if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path)) {
      return {
        status: 200,
        body: { decision: {}, facts: world.facts, pending: [] },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function calls(path: string): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path === path && c.method === 'POST');
}

async function openPanel(): Promise<HTMLElement> {
  await screen.findAllByTestId('pawn');
  const el = screen
    .getAllByTestId('pawn')
    .find((p) => p.getAttribute('data-decision-id') === 'd1') as HTMLElement;
  fireEvent.click(el);
  return screen.findByRole('dialog');
}

describe('RealignPreview', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T12-A1 Accept resta disabilitato senza motivo e non chiama il backend', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: 'Accept' }));
    const reason = within(panel).getByRole('textbox', { name: /reason/i });
    const confirm = within(panel).getByRole('button', { name: 'Confirm action' });
    expect((confirm as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(reason, { target: { value: '   ' } });
    expect((confirm as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(confirm);
    expect(calls('/api/realign/preview')).toHaveLength(0);
    expect(calls('/api/realign/pv-1/execute')).toHaveLength(0);
  });

  it('T12-A1 Accept con motivo invia anteprima ed esecuzione e la decisione torna confermata', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: 'Accept' }));
    fireEvent.change(within(panel).getByRole('textbox', { name: /reason/i }), {
      target: { value: REASON },
    });
    const confirm = within(panel).getByRole('button', { name: 'Confirm action' });
    expect((confirm as HTMLButtonElement).disabled).toBe(false);
    expect(calls('/api/realign/pv-1/execute')).toHaveLength(0);
    fireEvent.click(confirm);
    await waitFor(() => expect(calls('/api/realign/pv-1/execute')).toHaveLength(1));
    expect(calls('/api/realign/preview')).toHaveLength(1);
    expect(calls('/api/realign/preview')[0].body).toEqual({
      kind: 'accept',
      decision_id: 'd1',
      transition_id: 'tr-1',
      reason: REASON,
    });
    const order = invokeRemote.mock.calls.map((c) => (c[0] as Call).path);
    expect(order.indexOf('/api/realign/preview')).toBeLessThan(
      order.indexOf('/api/realign/pv-1/execute'),
    );
    await waitFor(() =>
      expect(within(panel).queryByRole('button', { name: 'Accept' })).toBeNull(),
    );
    expect(await within(panel).findByText('Confirmed')).toBeTruthy();
    expect(await within(panel).findByText(new RegExp(REASON))).toBeTruthy();
  });

  it('T12-A2 Open ticket mostra titolo, descrizione e assegnatario prima di scrivere', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: 'Open ticket' }));
    expect(await within(panel).findByText('Realign: PostgreSQL as primary database')).toBeTruthy();
    expect(within(panel).getByText(/Realign description body/)).toBeTruthy();
    expect(within(panel).getByText(/Dana Developer/)).toBeTruthy();
    expect(calls('/api/realign/preview')).toHaveLength(1);
    expect(calls('/api/realign/preview')[0].body).toEqual({
      kind: 'open_ticket',
      decision_id: 'd1',
      transition_id: 'tr-1',
    });
    expect(calls('/api/realign/pv-1/execute')).toHaveLength(0);
  });

  it('T12-A2 Open ticket esegue solo dopo la conferma e il ticket compare nella cronologia', async () => {
    install();
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: 'Open ticket' }));
    await within(panel).findByText('Realign: PostgreSQL as primary database');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm action' }));
    await waitFor(() => expect(calls('/api/realign/pv-1/execute')).toHaveLength(1));
    expect(await within(panel).findByText(/Opened ticket HELM-101/)).toBeTruthy();
    expect(within(panel).getByText('Superseded')).toBeTruthy();
    expect(within(panel).getByRole('button', { name: 'Accept' })).toBeTruthy();
  });

  it('T12-A3 se Jira rifiuta la scrittura il pannello mostra il messaggio e non registra nulla', async () => {
    install({
      executeStatus: 403,
      executeBody: {
        error: 'forbidden',
        message: 'Jira refused the write: you cannot create issues in HELM',
        detail: null,
      },
    });
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: 'Open ticket' }));
    await within(panel).findByText('Realign: PostgreSQL as primary database');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm action' }));
    const alert = await within(panel).findByRole('alert');
    expect(alert.textContent).toMatch(/Jira refused the write/);
    expect(calls('/api/realign/pv-1/execute')).toHaveLength(1);
    expect(within(panel).queryByText(/Opened ticket/)).toBeNull();
    expect(within(panel).getByText('Superseded')).toBeTruthy();
  });

  it('T12-A4 con realignment_stale il pannello mostra l avviso con il link alla issue', async () => {
    install({ facts: [ticketFact(), staleFact()] });
    render(<App />);
    const panel = await openPanel();
    const warning = await within(panel).findByRole('region', { name: 'Realignment warning' });
    expect(warning.textContent).toMatch(/corrected/i);
    const link = within(warning).getByRole('link', { name: /HELM-101/ });
    expect(link.getAttribute('href')).toBe(ISSUE_URL);
  });

  it('T12-A4 senza realignment_stale il pannello non mostra l avviso', async () => {
    install({ facts: [ticketFact()] });
    render(<App />);
    const panel = await openPanel();
    await within(panel).findByText(/Opened ticket HELM-101/);
    expect(within(panel).queryByRole('region', { name: 'Realignment warning' })).toBeNull();
  });

  it('T12-A5 con una transizione provvisoria le azioni di riallineamento non sono disponibili', async () => {
    install({
      openTransition: true,
      decision: makeDecision('d1', {
        statement: 'MongoDB is the primary database',
        spec_statement: 'PostgreSQL as primary database',
        state: 'superseded',
        open_transition_id: 'tr-2',
        last_transition_id: 'tr-2',
        pending_state: 'superseded',
        accepted_at: null,
      }),
    });
    render(<App />);
    const panel = await openPanel();
    expect(await within(panel).findByRole('button', { name: 'Confirm' })).toBeTruthy();
    expect(within(panel).queryByRole('button', { name: 'Accept' })).toBeNull();
    expect(within(panel).queryByRole('button', { name: 'Open ticket' })).toBeNull();
    expect(calls('/api/realign/preview')).toHaveLength(0);
  });
});
