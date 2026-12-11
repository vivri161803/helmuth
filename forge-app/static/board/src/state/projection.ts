import type { BoardResponse, Decision, Tile } from '../api/client';

export type BoardState = {
  tiles: Tile[];
  decisions: Decision[];
};

export function stateAt(board: BoardResponse, stepIndex: number): BoardState {
  const steps = board.steps ?? [];
  if (steps.length === 0 || stepIndex >= steps.length - 1) {
    return {
      tiles: [...(board.tiles ?? [])],
      decisions: [...(board.decisions ?? [])],
    };
  }

  const limit = Math.min(Math.max(stepIndex, 0), steps.length - 1);
  const tilesById = new Map<string, Tile>();
  const decisionsById = new Map<string, Decision>();

  for (let index = 0; index <= limit; index += 1) {
    const step = steps[index];
    for (const tile of step.changed_tiles ?? []) {
      tilesById.set(tile.id, tile);
    }
    for (const decision of step.changed_decisions ?? []) {
      decisionsById.set(decision.id, decision);
    }
  }

  return {
    tiles: Array.from(tilesById.values()),
    decisions: Array.from(decisionsById.values()),
  };
}
