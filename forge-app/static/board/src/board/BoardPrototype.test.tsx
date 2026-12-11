import { cleanup, createEvent, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';
import { stateAt } from '../state/projection';
import { install, invokeRemote, makeDecision, moveCalls, type Call } from './boardFixture';
import fixture from '../../../../../fixtures/board_steps.json';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

const SPEC_TITLE = 'Ledgerly — Technical Specification';

function installWithSteps() {
  const board = JSON.parse(JSON.stringify(fixture)) as BoardResponse;
  (board.board as Record<string, unknown>).spec_title = SPEC_TITLE;
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return { status: 200, body: JSON.parse(JSON.stringify(board)) };
    }
    if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path) && method === 'GET') {
      return { status: 200, body: { decision: {}, facts: [], pending: [] } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
  return stateAt(board, (board.steps ?? []).length - 1);
}

function tileEl(id: string): HTMLElement {
  const found = Array.from(document.querySelectorAll<HTMLElement>('.hex-tile')).find(
    (el) => el.getAttribute('data-tile-id') === id,
  );
  if (!found) throw new Error(`tile ${id} not rendered`);
  return found;
}

function pawnOf(id: string): HTMLElement {
  const found = screen
    .getAllByTestId('pawn')
    .find((el) => el.getAttribute('data-decision-id') === id);
  if (!found) throw new Error(`pawn ${id} not rendered`);
  return found;
}

function leafWithText(root: HTMLElement, matcher: RegExp): HTMLElement | undefined {
  return Array.from(root.querySelectorAll<HTMLElement>('*')).find(
    (el) => el.children.length === 0 && matcher.test(el.textContent ?? ''),
  );
}

function legendEntry(label: string): HTMLElement {
  const timeline = screen.getByRole('region', { name: 'Timeline' });
  const labelEl = screen
    .getAllByText(new RegExp(`^\\s*${label}\\s*$`))
    .find((el) => !timeline.contains(el) && !el.closest('.hex-tile') && !el.closest('[role="dialog"]'));
  if (!labelEl) throw new Error(`legend entry ${label} not rendered`);
  return labelEl.parentElement as HTMLElement;
}

function dataTransfer() {
  const store: Record<string, string> = {};
  return {
    setData: (k: string, v: string) => {
      store[k] = v;
    },
    getData: (k: string) => store[k] ?? '',
    effectAllowed: 'move',
    dropEffect: 'move',
    types: [] as string[],
  };
}

function dropOn(source: HTMLElement, target: HTMLElement) {
  const transfer = dataTransfer();
  fireEvent.dragStart(source, { dataTransfer: transfer });
  fireEvent(target, Object.assign(createEvent.dragEnter(target), { dataTransfer: transfer }));
  fireEvent(target, Object.assign(createEvent.dragOver(target), { dataTransfer: transfer }));
  fireEvent(target, Object.assign(createEvent.drop(target), { dataTransfer: transfer }));
  fireEvent.dragEnd(source, { dataTransfer: transfer });
}

describe('Board con l aspetto del prototipo', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T22-A1 in alto compare il titolo della spec', async () => {
    installWithSteps();
    render(<App />);
    await screen.findAllByTestId('pawn');
    const timeline = screen.getByRole('region', { name: 'Timeline' });
    const title = screen.getByText(SPEC_TITLE);
    expect(timeline.contains(title)).toBe(false);
    expect(title.closest('[role="dialog"]')).toBeNull();
  });

  it('T22-A1 in alto compare la data mostrata dalla timeline', async () => {
    installWithSteps();
    render(<App />);
    await screen.findAllByTestId('pawn');
    const timeline = screen.getByRole('region', { name: 'Timeline' });
    expect(timeline.textContent).toContain('2026-01-03');
    const outside = screen
      .getAllByText(/2026-01-03/)
      .filter((el) => !timeline.contains(el) && !el.closest('[role="dialog"]'));
    expect(outside.length).toBeGreaterThan(0);
  });

  it('T22-A1 la data in alto segue la timeline quando lo slider si sposta', async () => {
    installWithSteps();
    render(<App />);
    await screen.findAllByTestId('pawn');
    const slider = screen.getByRole('slider') as HTMLInputElement;
    fireEvent.change(slider, { target: { value: '0' } });
    const timeline = screen.getByRole('region', { name: 'Timeline' });
    await waitFor(() => expect(timeline.textContent).toContain('2026-01-01'));
    const outside = screen
      .getAllByText(/2026-01-01/)
      .filter((el) => !timeline.contains(el) && !el.closest('[role="dialog"]'));
    expect(outside.length).toBeGreaterThan(0);
    expect(screen.queryAllByText(/2026-01-03/).filter((el) => !timeline.contains(el))).toHaveLength(0);
  });

  it('T22-A1 la legenda elenca i cinque stati con il numero di decisioni di ciascuno', async () => {
    const final = installWithSteps();
    render(<App />);
    await screen.findAllByTestId('pawn');
    const labels: [string, string][] = [
      ['Confirmed', 'confirmed'],
      ['Under discussion', 'challenged'],
      ['Superseded', 'superseded'],
      ['Abandoned', 'abandoned'],
      ['New', 'new'],
    ];
    for (const [label, state] of labels) {
      const expected = final.decisions.filter((d) => d.state === state).length;
      const entry = legendEntry(label);
      expect(entry.textContent).toMatch(new RegExp(`\\b${expected}\\b`));
    }
    expect(legendEntry('Confirmed').textContent).toMatch(/\b2\b/);
    expect(legendEntry('Under discussion').textContent).toMatch(/\b1\b/);
    expect(legendEntry('New').textContent).toMatch(/\b1\b/);
    expect(legendEntry('Superseded').textContent).toMatch(/\b0\b/);
    expect(legendEntry('Abandoned').textContent).toMatch(/\b0\b/);
  });

  it('T22-A1 in alto compare il totale delle decisioni in drift', async () => {
    installWithSteps();
    render(<App />);
    await screen.findAllByTestId('pawn');
    const timeline = screen.getByRole('region', { name: 'Timeline' });
    const driftEl = screen
      .getAllByText(/drift/i)
      .find(
        (el) =>
          !timeline.contains(el) &&
          !el.closest('.hex-tile') &&
          !el.closest('[role="dialog"]') &&
          /\b2\b/.test(el.textContent ?? '') &&
          el.children.length === 0,
      );
    expect(driftEl).toBeDefined();
  });

  it('T22-A2 ogni tile con decisioni porta il titolo e il contatore drift su totale', async () => {
    installWithSteps();
    render(<App />);
    await screen.findAllByTestId('pawn');
    const expected: Record<string, [string, string]> = {
      't-data': ['Data model', '1/1'],
      't-arch': ['Architecture', '1/1'],
      't-api': ['API & contracts', '0/2'],
    };
    for (const [id, [title, counter]] of Object.entries(expected)) {
      const tile = tileEl(id);
      expect(within(tile).getByText(title)).toBeTruthy();
      const found = leafWithText(tile, new RegExp(`^\\s*${counter.replace('/', '\\s*/\\s*')}\\s*$`));
      expect(found, `contatore ${counter} nella tile ${id}`).toBeDefined();
    }
  });

  it('T22-A3 trascinando una pedina su un altra tile viene chiamato lo stesso spostamento del menu Move', async () => {
    install({
      decisions: [
        makeDecision('d1', { tile_id: 't-arch', slot: 0 }),
        makeDecision('d2', { tile_id: 't-data', slot: 1 }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    dropOn(pawnOf('d1'), tileEl('t-data'));
    await waitFor(() => expect(moveCalls()).toHaveLength(1));
    expect(moveCalls()[0].path).toBe('/api/decisions/d1/move');
    expect(moveCalls()[0].body).toEqual({ tile_id: 't-data' });
    await waitFor(() => expect(tileEl('t-data').contains(pawnOf('d1'))).toBe(true));
  });

  it('T22-A3 rilasciata fuori da una tile la pedina non si sposta e non parte nessuna chiamata', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    dropOn(pawnOf('d1'), screen.getByRole('main'));
    dropOn(pawnOf('d1'), document.body);
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(moveCalls()).toHaveLength(0);
    expect(tileEl('t-arch').contains(pawnOf('d1'))).toBe(true);
  });

  it('T22-A4 il pannello mostra le sezioni In the spec, Today in the work e History', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          tile_id: 't-arch',
          slot: 0,
          statement: 'Use Kafka for events',
          spec_statement: 'Use RabbitMQ for events',
        }),
      ],
      history: { decision: {}, facts: [], pending: [] },
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.click(pawnOf('d1'));
    const panel = await screen.findByRole('dialog', { name: 'Decision details' });
    expect(within(panel).getByText('In the spec')).toBeTruthy();
    expect(within(panel).getByText('Today in the work')).toBeTruthy();
    expect(within(panel).getByText('History')).toBeTruthy();
    expect(within(panel).getByText('Use RabbitMQ for events')).toBeTruthy();
    expect(within(panel).getByText('Use Kafka for events')).toBeTruthy();
  });

  it('T22-A4 per una transizione definitiva la sezione Realign marca come suggested l azione consigliata', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          tile_id: 't-arch',
          slot: 0,
          state: 'challenged',
          accepted_at: null,
          last_transition_id: 'tr-9',
          open_transition_id: null,
        }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.click(pawnOf('d1'));
    const panel = await screen.findByRole('dialog', { name: 'Decision details' });
    const realign = within(panel).getByRole('region', { name: 'Realign' });
    const marker = within(realign).getByText(/suggested/i);
    let holder: HTMLElement | null = marker;
    while (holder && holder.querySelectorAll('button').length === 0) holder = holder.parentElement;
    const buttons = holder ? Array.from(holder.querySelectorAll('button')) : [];
    expect(buttons).toHaveLength(1);
    expect(buttons[0].textContent).toMatch(/Open ticket/);
  });

  it('T22-A4 per una decisione new l azione suggested e Accept', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          tile_id: 't-arch',
          slot: 0,
          state: 'new',
          accepted_at: null,
          last_transition_id: 'tr-9',
          open_transition_id: null,
        }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.click(pawnOf('d1'));
    const panel = await screen.findByRole('dialog', { name: 'Decision details' });
    const realign = within(panel).getByRole('region', { name: 'Realign' });
    const marker = within(realign).getByText(/suggested/i);
    let holder: HTMLElement | null = marker;
    while (holder && holder.querySelectorAll('button').length === 0) holder = holder.parentElement;
    const buttons = holder ? Array.from(holder.querySelectorAll('button')) : [];
    expect(buttons).toHaveLength(1);
    expect(buttons[0].textContent).toMatch(/Accept/);
  });
});
