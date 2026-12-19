import { cleanup, createEvent, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { install, invokeRemote, makeDecision, moveCalls } from './boardFixture';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

function pawns(): HTMLElement[] {
  return screen.getAllByTestId('pawn');
}

function pawnOf(id: string): HTMLElement {
  const found = pawns().find((el) => el.getAttribute('data-decision-id') === id);
  if (!found) throw new Error(`pawn ${id} not rendered`);
  return found;
}

function tileEl(id: string): HTMLElement {
  const found = Array.from(document.querySelectorAll<HTMLElement>('.hex-tile')).find(
    (el) => el.getAttribute('data-tile-id') === id,
  );
  if (!found) throw new Error(`tile ${id} not rendered`);
  return found;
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

function drag(source: HTMLElement, target: HTMLElement) {
  const transfer = dataTransfer();
  fireEvent.dragStart(source, { dataTransfer: transfer });
  fireEvent(target, Object.assign(createEvent.dragEnter(target), { dataTransfer: transfer }));
  fireEvent(target, Object.assign(createEvent.dragOver(target), { dataTransfer: transfer }));
  fireEvent(target, Object.assign(createEvent.drop(target), { dataTransfer: transfer }));
  fireEvent.dragEnd(source, { dataTransfer: transfer });
}

describe('HexBoard', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T4-A1 all pawns are in the DOM, each in its tile and in a slot without overlaps', async () => {
    install({
      decisions: [
        makeDecision('d1', { tile_id: 't-arch', slot: 0 }),
        makeDecision('d2', { tile_id: 't-arch', slot: 1 }),
        makeDecision('d3', { tile_id: 't-api', slot: 0 }),
        makeDecision('d4', { tile_id: 't-data', slot: 0 }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(pawns()).toHaveLength(4);
    const seen = new Set<string>();
    for (const el of pawns()) {
      const key = `${el.getAttribute('data-tile-id')}#${el.getAttribute('data-slot')}`;
      expect(seen.has(key)).toBe(false);
      seen.add(key);
    }
    expect(pawnOf('d2').getAttribute('data-tile-id')).toBe('t-arch');
    expect(pawnOf('d2').getAttribute('data-slot')).toBe('1');
    expect(tileEl('t-arch').contains(pawnOf('d2'))).toBe(true);
    expect(tileEl('t-api').contains(pawnOf('d3'))).toBe(true);
  });

  it('T4-A1 decisions without a tile sit on the Other bench and not in a tile', async () => {
    install({
      decisions: [
        makeDecision('d1', { tile_id: 't-arch', slot: 0 }),
        makeDecision('d2', { tile_id: null, slot: null }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const bench = screen.getByTestId('bench');
    expect(bench.getAttribute('aria-label')).toBe('Other');
    expect(bench.contains(pawnOf('d2'))).toBe(true);
    expect(bench.contains(pawnOf('d1'))).toBe(false);
    expect(document.querySelectorAll('.hex-tile [data-testid="pawn"][data-decision-id="d2"]')).toHaveLength(0);
  });

  it('T4-A1 the board still shows all tiles as hexagons', async () => {
    install({ decisions: [makeDecision('d1')] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(document.querySelectorAll('.hex-tile')).toHaveLength(3);
  });

  it('T4-A3 dragging a pawn onto another tile calls move with the target tile', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    drag(pawnOf('d1'), tileEl('t-data'));
    await waitFor(() => expect(moveCalls()).toHaveLength(1));
    expect(moveCalls()[0].path).toBe('/api/decisions/d1/move');
    expect(moveCalls()[0].body).toEqual({ tile_id: 't-data' });
  });

  it('T4-A3 after the move the pawn appears in the new tile', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    drag(pawnOf('d1'), tileEl('t-data'));
    await waitFor(() => expect(tileEl('t-data').contains(pawnOf('d1'))).toBe(true));
    expect(tileEl('t-arch').contains(pawnOf('d1'))).toBe(false);
  });

  it('T4-A3 dragging onto the Other bench calls move with a null tile_id', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    drag(pawnOf('d1'), screen.getByTestId('bench'));
    await waitFor(() => expect(moveCalls()).toHaveLength(1));
    expect(moveCalls()[0].body).toEqual({ tile_id: null });
  });

  it('T4-A3 pawns are draggable', async () => {
    install({ decisions: [makeDecision('d1')] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(pawnOf('d1').getAttribute('draggable')).toBe('true');
  });

  it('T4-A4 a tile with 6 pawns has 10 slots and the first 5 stay where they are', async () => {
    install({
      decisions: [0, 1, 2, 3, 4, 5].map((slot) =>
        makeDecision(`d${slot}`, { tile_id: 't-arch', slot }),
      ),
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(tileEl('t-arch').getAttribute('data-slot-count')).toBe('10');
    for (let slot = 0; slot < 6; slot += 1) {
      expect(pawnOf(`d${slot}`).getAttribute('data-slot')).toBe(String(slot));
    }
  });

  it('T4-A4 a tile with 5 pawns stays at 5 slots', async () => {
    install({
      decisions: [0, 1, 2, 3, 4].map((slot) => makeDecision(`d${slot}`, { tile_id: 't-arch', slot })),
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(tileEl('t-arch').getAttribute('data-slot-count')).toBe('5');
  });
});
