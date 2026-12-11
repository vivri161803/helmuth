import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';
import fixture from '../../../../../fixtures/board_steps.json';
import {
  install,
  invokeRemote,
  makeDecision,
  makeTiles,
  moveCalls,
  type Call,
} from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

const steps = fixture as unknown as BoardResponse;

async function openPanel(id: string): Promise<HTMLElement> {
  await screen.findAllByTestId('pawn');
  const el = screen
    .getAllByTestId('pawn')
    .find((p) => p.getAttribute('data-decision-id') === id) as HTMLElement;
  fireEvent.click(el);
  return screen.findByRole('dialog', { name: 'Decision details' });
}

const HISTORY = {
  decision: { id: 'd1' },
  facts: [
    {
      seq: 1,
      type: 'decision_created',
      occurred_at: '2026-01-01T00:00:00Z',
      actor: 'system',
      summary: 'Decision created from the specification.',
      evidence: [],
    },
    {
      seq: 2,
      type: 'transition_proposed',
      occurred_at: '2026-02-01T00:00:00Z',
      actor: 'system',
      summary: 'A change was proposed.',
      evidence: [
        { source: 'jira', ref: 'HELM-77', url: null, excerpt: 'x', nli: 'contradict', committed: false },
      ],
    },
  ],
  pending: [],
};

function firstContactHistory(extra: Record<string, unknown> = {}) {
  return {
    ...HISTORY,
    first_contact: {
      date: '2026-03-11T09:00:00Z',
      days_after_spec: 3,
      born_in_work: false,
      kind: 'pull_request',
      ref: 'PR #7',
      title: 'Switch the cache layer',
      url: null,
      issue: { key: 'HELM-1', url: null },
      issue_link: 'classifier',
      ...extra,
    },
  };
}

describe('Pannello della pedina nuovo design', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T25-A1 la testata mostra tile, bioma e set, stato e segno da confermare', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          state: 'challenged',
          open_transition_id: 'tr-1',
          pending_state: 'challenged',
        }),
      ],
      history: HISTORY,
    });
    render(<App />);
    const panel = await openPanel('d1');
    const header = within(panel).getByTestId('pawn-panel-header');
    expect(header.textContent).toContain('Architecture');
    expect(header.textContent).toContain('Mountain · Towers');
    expect(header.textContent).toContain('Under discussion');
    expect(header.textContent).toContain('To confirm');
  });

  it('T25-A1 la testata mostra tile d origine e tile quando la pedina ha cambiato tile', async () => {
    install({
      decisions: [makeDecision('d1', { tile_id: 't-data', ruin_tile_id: 't-arch' })],
      history: HISTORY,
    });
    render(<App />);
    const panel = await openPanel('d1');
    expect(within(panel).getByTestId('pawn-panel-header').textContent).toContain(
      'Architecture → Data model',
    );
  });

  it('T25-A1 il pannello ha le sezioni con i testi in inglese e le fonti di ogni passo', async () => {
    install({
      decisions: [makeDecision('d1', { spec_statement: 'Spec text', statement: 'Work text' })],
      history: HISTORY,
    });
    render(<App />);
    const panel = await openPanel('d1');
    expect(within(panel).getByText('In the spec')).toBeTruthy();
    expect(within(panel).getByText('Today in the work')).toBeTruthy();
    expect(within(panel).getByText('History')).toBeTruthy();
    expect(within(panel).getByText('How it changed, with sources')).toBeTruthy();
    expect(await within(panel).findByText(/HELM-77/)).toBeTruthy();
  });

  it('T25-A1 senza transizione aperta la testata non mostra il segno da confermare', async () => {
    install({ decisions: [makeDecision('d1')], history: HISTORY });
    render(<App />);
    const panel = await openPanel('d1');
    expect(within(panel).getByTestId('pawn-panel-header').textContent).not.toContain('To confirm');
    expect(within(panel).getByTestId('pawn-panel-header').textContent).toContain('Confirmed');
  });
});

function reclassTransition() {
  return {
    transition_id: 'tr-1',
    decision_id: 'd1',
    statement: 'PostgreSQL as primary database',
    from_state: 'confirmed',
    to_state: 'challenged',
    relation: 'challenges',
    new_statement: 'New text',
    new_tile_id: 't-data',
    pending_tile_id: 't-data',
    evidence: [],
    confidence: 0.9,
    last_seq: 7,
    board_url: 'https://example.atlassian.net/board',
  };
}

function installReclass() {
  const world = { reviewed: false };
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
          decisions: [
            makeDecision('d1', {
              statement: 'PostgreSQL as primary database',
              state: 'challenged',
              tile_id: 't-arch',
              open_transition_id: world.reviewed ? null : 'tr-1',
              pending_state: 'challenged',
              pending_tile_id: 't-data',
            }),
          ],
          pending_count: world.reviewed ? 0 : 1,
          steps: [],
        },
      };
    }
    if (call.path === '/api/transitions/pending' && method === 'GET') {
      return { status: 200, body: { items: world.reviewed ? [] : [reclassTransition()] } };
    }
    if (call.path === '/api/transitions/tr-1/review' && method === 'POST') {
      world.reviewed = true;
      return { status: 200, body: { steps: [] } };
    }
    if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path)) {
      return { status: 200, body: HISTORY };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function reviewCalls(): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => c.path === '/api/transitions/tr-1/review' && c.method === 'POST');
}

describe('Riclassificazione provvisoria', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T25-A2 il pannello chiede se lo spostamento automatico e giusto', async () => {
    installReclass();
    render(<App />);
    const panel = await openPanel('d1');
    expect(
      await within(panel).findByText('Moved automatically to Data model. Is that right?'),
    ).toBeTruthy();
  });

  it('T25-A2 Confirm conferma la transizione e toglie il segno da confermare', async () => {
    installReclass();
    render(<App />);
    const panel = await openPanel('d1');
    await within(panel).findByText('Moved automatically to Data model. Is that right?');
    fireEvent.click(within(panel).getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(reviewCalls()).toHaveLength(1));
    expect(reviewCalls()[0].body).toEqual({ outcome: 'confirmed', expected_seq: 7 });
    await waitFor(() => expect(screen.queryByText('To confirm')).toBeNull());
  });

  it('T25-A2 scegliendo un altra tile la transizione si corregge con quella tile', async () => {
    installReclass();
    render(<App />);
    const panel = await openPanel('d1');
    await within(panel).findByText('Moved automatically to Data model. Is that right?');
    fireEvent.change(within(panel).getByRole('combobox', { name: 'Or choose another tile' }), {
      target: { value: 't-api' },
    });
    fireEvent.click(within(panel).getByRole('button', { name: 'Use this tile' }));
    await waitFor(() => expect(reviewCalls()).toHaveLength(1));
    expect(reviewCalls()[0].body).toEqual({
      outcome: 'corrected',
      expected_seq: 7,
      state: 'challenged',
      statement: 'New text',
      tile_id: 't-api',
    });
  });

  it('T25-A2 senza riclassificazione la domanda non compare', async () => {
    install({ decisions: [makeDecision('d1')], history: HISTORY });
    render(<App />);
    const panel = await openPanel('d1');
    expect(within(panel).queryByText(/Moved automatically/)).toBeNull();
  });
});

describe('First contact nel pannello', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T25-A3 la sezione mostra data, giorni dopo la spec, tipo, riferimento e titolo', async () => {
    install({
      decisions: [makeDecision('d1', { first_contact_at: '2026-03-11T09:00:00Z' })],
      history: firstContactHistory(),
    });
    render(<App />);
    const panel = await openPanel('d1');
    const section = within(panel).getByRole('region', { name: 'First contact' });
    expect(section.textContent).toContain('First contact: 2026-03-11');
    expect(await within(section).findByText('3 days after the spec')).toBeTruthy();
    expect(within(section).getByText('First pull request that touches it')).toBeTruthy();
    expect(section.textContent).toContain('PR #7');
    expect(section.textContent).toContain('Switch the cache layer');
  });

  it('T25-A3 il percorso mostra tre passi con la provenienza di ogni anello', async () => {
    install({
      decisions: [makeDecision('d1', { first_contact_at: '2026-03-11T09:00:00Z' })],
      history: firstContactHistory(),
    });
    render(<App />);
    const panel = await openPanel('d1');
    const section = within(panel).getByRole('region', { name: 'First contact' });
    expect(await within(section).findByText(/Decision → Jira HELM-1/)).toBeTruthy();
    expect(within(section).getByText('Link proposed by the classifier.')).toBeTruthy();
    expect(within(section).getByText(/Jira HELM-1 → PR #7/)).toBeTruthy();
    expect(
      within(section).getByText(
        'Link found in the Teamwork Graph between issue, pull request and commit.',
      ),
    ).toBeTruthy();
    expect(within(section).getByText(/Date: 2026-03-11/)).toBeTruthy();
    expect(
      within(section).getByText(
        'The oldest among linked pull requests and commits, read from the Bitbucket API.',
      ),
    ).toBeTruthy();
    expect(within(section).getAllByRole('listitem')).toHaveLength(3);
  });

  it('T25-A3 con prove allegate la provenienza lo dice e un commit e il primo commit', async () => {
    install({
      decisions: [makeDecision('d1', { first_contact_at: '2026-03-11T09:00:00Z' })],
      history: firstContactHistory({ kind: 'commit', ref: 'c0ffee1', issue_link: 'attached' }),
    });
    render(<App />);
    const panel = await openPanel('d1');
    const section = within(panel).getByRole('region', { name: 'First contact' });
    expect(
      await within(section).findByText('Link from evidence attached to the decision.'),
    ).toBeTruthy();
    expect(within(section).getByText('First commit that touches it')).toBeTruthy();
  });

  it('T25-A3 una decisione nata nel lavoro lo dice al posto dei giorni', async () => {
    install({
      decisions: [makeDecision('d1', { first_contact_at: '2026-03-11T09:00:00Z' })],
      history: firstContactHistory({ born_in_work: true, days_after_spec: null }),
    });
    render(<App />);
    const panel = await openPanel('d1');
    const section = within(panel).getByRole('region', { name: 'First contact' });
    expect(
      await within(section).findByText('Born in the work, without going through the spec'),
    ).toBeTruthy();
  });

  it('T25-A3 lo stesso giorno della spec e un giorno dopo si scrivono per esteso', async () => {
    install({
      decisions: [makeDecision('d1', { first_contact_at: '2026-03-11T09:00:00Z' })],
      history: firstContactHistory({ days_after_spec: 0 }),
    });
    render(<App />);
    const panel = await openPanel('d1');
    const section = within(panel).getByRole('region', { name: 'First contact' });
    expect(await within(section).findByText('the same day as the spec')).toBeTruthy();
    cleanup();
    invokeRemote.mockReset();
    install({
      decisions: [makeDecision('d1', { first_contact_at: '2026-03-11T09:00:00Z' })],
      history: firstContactHistory({ days_after_spec: 1 }),
    });
    render(<App />);
    const again = await openPanel('d1');
    expect(await within(again).findByText('1 day after the spec')).toBeTruthy();
  });

  it('T25-A3 senza primo contatto la sezione non compare', async () => {
    install({ decisions: [makeDecision('d1')], history: HISTORY });
    render(<App />);
    const panel = await openPanel('d1');
    expect(within(panel).queryByRole('region', { name: 'First contact' })).toBeNull();
  });
});

describe('Spostamento dal pannello', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T25-A4 scegliendo una tile in Move to another tile la pedina si sposta', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })], history: HISTORY });
    render(<App />);
    const panel = await openPanel('d1');
    fireEvent.change(within(panel).getByRole('combobox', { name: 'Move to another tile' }), {
      target: { value: 't-data' },
    });
    await waitFor(() => expect(moveCalls()).toHaveLength(1));
    expect(moveCalls()[0].path).toBe('/api/decisions/d1/move');
    expect(moveCalls()[0].body).toEqual({ tile_id: 't-data' });
    await waitFor(() => {
      const el = screen
        .getAllByTestId('pawn')
        .find((p) => p.getAttribute('data-decision-id') === 'd1') as HTMLElement;
      expect(el.getAttribute('data-tile-id')).toBe('t-data');
    });
  });

  it('T25-A4 sulla timeline al passato lo spostamento e disabilitato', async () => {
    invokeRemote.mockImplementation(async (call: Call) => {
      const method = call.method ?? 'GET';
      if (call.path.startsWith('/api/board') && method === 'GET') {
        return { status: 200, body: JSON.parse(JSON.stringify(steps)) };
      }
      if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path) && method === 'GET') {
        return { status: 200, body: { decision: {}, facts: [], pending: [] } };
      }
      return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.change(screen.getByRole('slider'), { target: { value: '1' } });
    const first = screen.getAllByTestId('pawn')[0];
    fireEvent.click(first);
    const panel = await screen.findByRole('dialog', { name: 'Decision details' });
    const select = within(panel).getByRole('combobox', {
      name: 'Move to another tile',
    }) as HTMLSelectElement;
    expect(select.disabled).toBe(true);
  });
});
