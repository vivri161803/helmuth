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

const OLD_BLOCK = 'We use PostgreSQL as the primary database for all customer records.';
const NEW_TEXT = 'MongoDB is the primary database for all customer records.';
const UPDATE_SPEC = /update (the )?spec/i;

type Scenario = {
  sourceKind: 'confluence' | 'repo_file';
  executeStatus?: number;
  executeBody?: unknown;
};

function supersededDecision(sourceKind: 'confluence' | 'repo_file') {
  return makeDecision('d1', {
    statement: 'MongoDB is the primary database',
    spec_statement: 'PostgreSQL as primary database',
    state: 'superseded',
    open_transition_id: null,
    last_transition_id: 'tr-1',
    accepted_at: null,
    source: { kind: sourceKind, ref: sourceKind === 'confluence' ? '7001' : 'README.md', version: 1 },
  });
}

function install(scenario: Scenario) {
  const world = { decision: supersededDecision(scenario.sourceKind) };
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
          pending_count: 0,
          steps: [],
        },
      };
    }
    if (call.path === '/api/transitions/pending' && method === 'GET') {
      return { status: 200, body: { items: [] } };
    }
    if (call.path === '/api/realign/preview' && method === 'POST') {
      return {
        status: 200,
        body: {
          preview_id: 'pv-1',
          kind: 'update_spec',
          suggested: true,
          body: {
            page_id: '7001',
            page_title: 'Data layer decisions',
            page_version: 1,
            old_block: OLD_BLOCK,
            new_text: NEW_TEXT,
            diff: [
              { op: 'delete', text: OLD_BLOCK },
              { op: 'insert', text: NEW_TEXT },
            ],
            model_generated: true,
          },
        },
      };
    }
    if (call.path === '/api/realign/pv-1/execute' && method === 'POST') {
      if (scenario.executeStatus && scenario.executeStatus !== 200) {
        return { status: scenario.executeStatus, body: scenario.executeBody };
      }
      world.decision = makeDecision('d1', {
        statement: 'MongoDB is the primary database',
        spec_statement: 'MongoDB is the primary database',
        state: 'confirmed',
        last_transition_id: 'tr-1',
        accepted_at: null,
        source: { kind: 'confluence', ref: '7001', version: 2 },
      });
      return {
        status: 200,
        body: {
          status: 'executed',
          external_ref: '7001',
          external_url: 'https://site.atlassian.net/wiki/pages/7001',
          external_version: 2,
          steps: [],
        },
      };
    }
    if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path)) {
      return { status: 200, body: { decision: {}, facts: [], pending: [] } };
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

describe('RealignUpdateSpec', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T13-A1 Update spec mostra il diff del paragrafo marcato come generato dal modello prima di scrivere', async () => {
    install({ sourceKind: 'confluence' });
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: UPDATE_SPEC }));
    expect((await within(panel).findAllByText(new RegExp(NEW_TEXT))).length).toBeGreaterThan(0);
    expect(within(panel).getAllByText(new RegExp(OLD_BLOCK)).length).toBeGreaterThan(0);
    expect(within(panel).getByText(/generated/i)).toBeTruthy();
    expect(calls('/api/realign/preview')).toHaveLength(1);
    expect(calls('/api/realign/preview')[0].body).toEqual({
      kind: 'update_spec',
      decision_id: 'd1',
      transition_id: 'tr-1',
    });
    expect(calls('/api/realign/pv-1/execute')).toHaveLength(0);
  });

  it('T13-A1 la conferma esegue l anteprima e la decisione torna confermata', async () => {
    install({ sourceKind: 'confluence' });
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: UPDATE_SPEC }));
    await within(panel).findAllByText(new RegExp(NEW_TEXT));
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm action' }));
    await waitFor(() => expect(calls('/api/realign/pv-1/execute')).toHaveLength(1));
    const order = invokeRemote.mock.calls.map((c) => (c[0] as Call).path);
    expect(order.indexOf('/api/realign/preview')).toBeLessThan(
      order.indexOf('/api/realign/pv-1/execute'),
    );
    expect(await within(panel).findByText('Confirmed')).toBeTruthy();
    expect(within(panel).queryByRole('button', { name: UPDATE_SPEC })).toBeNull();
  });

  it('T13-A2 se la pagina e cambiata il pannello mostra il messaggio e non conferma la decisione', async () => {
    install({
      sourceKind: 'confluence',
      executeStatus: 409,
      executeBody: {
        error: 'stale_page_version',
        message: 'The page changed after the preview, ask for a new preview',
        detail: null,
      },
    });
    render(<App />);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole('button', { name: UPDATE_SPEC }));
    await within(panel).findAllByText(new RegExp(NEW_TEXT));
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm action' }));
    const alert = await within(panel).findByRole('alert');
    expect(alert.textContent).toMatch(/new preview/);
    expect(calls('/api/realign/pv-1/execute')).toHaveLength(1);
    expect(within(panel).getByText('Superseded')).toBeTruthy();
    expect(within(panel).queryByText('Confirmed')).toBeNull();
  });

  it('T13-A3 per una decisione che viene da un file del repository Update spec non e disponibile', async () => {
    install({ sourceKind: 'repo_file' });
    render(<App />);
    const panel = await openPanel();
    expect(await within(panel).findByRole('button', { name: 'Accept' })).toBeTruthy();
    expect(within(panel).getByRole('button', { name: 'Open ticket' })).toBeTruthy();
    expect(within(panel).queryByRole('button', { name: UPDATE_SPEC })).toBeNull();
    expect(calls('/api/realign/preview')).toHaveLength(0);
  });
});
