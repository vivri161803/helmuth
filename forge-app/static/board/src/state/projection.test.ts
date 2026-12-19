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
  it('T14-A1 step 0 contains the baseline with the later deleted tile and without the pawns born later', () => {
    const state = stateAt(board, 0);
    expect(ids(state.tiles)).toEqual(['t-api', 't-arch', 't-cache', 't-data']);
    expect(byId(state.tiles, 't-cache').deleted_at ?? null).toBeNull();
    expect(ids(state.decisions)).toEqual(['d-cache', 'd-db', 'd-rest']);
    expect(byId(state.decisions, 'd-cache').tile_id).toBe('t-cache');
    expect(byId(state.decisions, 'd-db').state).toBe('confirmed');
  });

  it('T14-A1 an intermediate step applies only the facts up to that step', () => {
    const state = stateAt(board, 2);
    expect(byId(state.decisions, 'd-db').state).toBe('challenged');
    expect(ids(state.decisions)).toEqual(['d-cache', 'd-db', 'd-queue', 'd-rest']);
    expect(byId(state.tiles, 't-cache').deleted_at ?? null).toBeNull();
    expect(byId(state.decisions, 'd-cache').tile_id).toBe('t-cache');
  });

  it('T14-A1 the pawn born later is absent from earlier steps', () => {
    expect(ids(stateAt(board, 1).decisions)).not.toContain('d-queue');
    expect(ids(stateAt(board, 2).decisions)).toContain('d-queue');
  });

  it('T14-A1 the tile deletion appears only from the step that contains it', () => {
    expect(byId(stateAt(board, 2).tiles, 't-cache').deleted_at ?? null).toBeNull();
    expect(byId(stateAt(board, 3).tiles, 't-cache').deleted_at ?? null).not.toBeNull();
    expect(byId(stateAt(board, 3).decisions, 'd-cache').tile_id ?? null).toBeNull();
  });

  it('T14-A1 going back after going forward returns the earlier state', () => {
    const before = JSON.parse(JSON.stringify(stateAt(board, 1)));
    stateAt(board, LAST);
    stateAt(board, 3);
    expect(stateAt(board, 1)).toEqual(before);
  });

  it('T14-A1 stateAt does not change the board response', () => {
    const snapshot = JSON.parse(JSON.stringify(board));
    stateAt(board, 0);
    stateAt(board, LAST);
    expect(board).toEqual(snapshot);
  });

  it('T14-A4 the last step matches today\'s board', () => {
    const state = stateAt(board, LAST);
    const sorted = <T extends { id: string }>(items: T[]) =>
      [...items].sort((a, b) => a.id.localeCompare(b.id));
    expect(sorted(state.tiles)).toEqual(sorted(board.tiles ?? []));
    expect(sorted(state.decisions)).toEqual(sorted(board.decisions ?? []));
  });
});
