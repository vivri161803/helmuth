import { describe, expect, it } from 'vitest';
import type { BoardResponse } from '../api/client';
import fixture from '../../../../../fixtures/board_steps.json';
import { stateAt } from './projection';

const board = fixture as unknown as BoardResponse;
const LAST = (board.steps ?? []).length - 1;

function ids(items: { id: string }[]): string[] {
  return items.map((item) => item.id).sort();
}

function byId<T extends { id: string }>(items: T[], id: string): T {
  const found = items.find((item) => item.id === id);
  if (!found) throw new Error(`${id} missing`);
  return found;
}

describe('stateAt', () => {
  it('T14-A1 il passo 0 contiene la baseline con la tile poi cancellata e senza le pedine nate dopo', () => {
    const state = stateAt(board, 0);
    expect(ids(state.tiles)).toEqual(['t-api', 't-arch', 't-cache', 't-data']);
    expect(byId(state.tiles, 't-cache').deleted_at ?? null).toBeNull();
    expect(ids(state.decisions)).toEqual(['d-cache', 'd-db', 'd-rest']);
    expect(byId(state.decisions, 'd-cache').tile_id).toBe('t-cache');
    expect(byId(state.decisions, 'd-db').state).toBe('confirmed');
  });

  it('T14-A1 un passo intermedio applica solo i fatti fino a quel passo', () => {
    const state = stateAt(board, 2);
    expect(byId(state.decisions, 'd-db').state).toBe('challenged');
    expect(ids(state.decisions)).toEqual(['d-cache', 'd-db', 'd-queue', 'd-rest']);
    expect(byId(state.tiles, 't-cache').deleted_at ?? null).toBeNull();
    expect(byId(state.decisions, 'd-cache').tile_id).toBe('t-cache');
  });

  it('T14-A1 la pedina nata dopo e assente nei passi precedenti', () => {
    expect(ids(stateAt(board, 1).decisions)).not.toContain('d-queue');
    expect(ids(stateAt(board, 2).decisions)).toContain('d-queue');
  });

  it('T14-A1 la cancellazione della tile compare solo dal passo che la contiene', () => {
    expect(byId(stateAt(board, 2).tiles, 't-cache').deleted_at ?? null).toBeNull();
    expect(byId(stateAt(board, 3).tiles, 't-cache').deleted_at ?? null).not.toBeNull();
    expect(byId(stateAt(board, 3).decisions, 'd-cache').tile_id ?? null).toBeNull();
  });

  it('T14-A1 tornare indietro dopo essere andati avanti restituisce lo stato di prima', () => {
    const before = JSON.parse(JSON.stringify(stateAt(board, 1)));
    stateAt(board, LAST);
    stateAt(board, 3);
    expect(stateAt(board, 1)).toEqual(before);
  });

  it('T14-A1 stateAt non modifica la risposta della board', () => {
    const snapshot = JSON.parse(JSON.stringify(board));
    stateAt(board, 0);
    stateAt(board, LAST);
    expect(board).toEqual(snapshot);
  });

  it('T14-A4 l ultimo passo coincide con la board di oggi', () => {
    const state = stateAt(board, LAST);
    const sorted = <T extends { id: string }>(items: T[]) =>
      [...items].sort((a, b) => a.id.localeCompare(b.id));
    expect(sorted(state.tiles)).toEqual(sorted(board.tiles ?? []));
    expect(sorted(state.decisions)).toEqual(sorted(board.decisions ?? []));
  });
});
