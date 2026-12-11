import type { Decision, Tile as TileModel } from '../api/client';
import { Bench } from './Bench';
import { EmptySlot } from './EmptySlot';
import { isInDrift } from './Pawn';
import { Tile } from './Tile';

const GRID_RADIUS = 2;
const HEX_SIZE = 74;
const HEX_WIDTH = 2 * HEX_SIZE;
const HEX_HEIGHT = Math.sqrt(3) * HEX_SIZE;
const HEX_GAP = 4;

type Position = { q: number; r: number };

function boardPositions(): Position[] {
  const positions: Position[] = [];
  for (let q = -GRID_RADIUS; q <= GRID_RADIUS; q += 1) {
    for (let r = -GRID_RADIUS; r <= GRID_RADIUS; r += 1) {
      if (Math.abs(q + r) <= GRID_RADIUS) positions.push({ q, r });
    }
  }
  return positions;
}

const STEP_X = (HEX_SIZE + HEX_GAP / Math.sqrt(3)) * 1.5;
const STEP_Y = HEX_HEIGHT + HEX_GAP;

function centre({ q, r }: Position) {
  return {
    left: STEP_X * (q + GRID_RADIUS),
    top: STEP_Y * (r + q / 2) + STEP_Y * GRID_RADIUS,
  };
}

const BOARD_WIDTH = STEP_X * 2 * GRID_RADIUS + HEX_WIDTH;
const BOARD_HEIGHT = STEP_Y * 2 * GRID_RADIUS + HEX_HEIGHT;

type HexBoardProps = {
  tiles: TileModel[];
  decisions?: Decision[];
  selectedDecisionId?: string | null;
  readOnly?: boolean;
  changedDecisionIds?: ReadonlySet<string>;
  onSelectDecision?: (decision: Decision) => void;
  onMoveDecision?: (decisionId: string, tileId: string | null) => void;
};

export function HexBoard({
  tiles,
  decisions,
  selectedDecisionId,
  readOnly = false,
  changedDecisionIds,
  onSelectDecision,
  onMoveDecision,
}: HexBoardProps) {
  const live = tiles.filter((tile) => !tile.deleted_at);
  const tilesById = new Map(live.map((tile) => [tile.id, tile]));
  const occupied = new Set(live.map((tile) => `${tile.q},${tile.r}`));
  const empty = boardPositions().filter(({ q, r }) => !occupied.has(`${q},${r}`));

  const visibleDecisions = (decisions ?? []).filter((decision) => !decision.dismissed_at);
  const byTile = new Map<string, Decision[]>();
  const ruinsByTile = new Map<string, Decision[]>();
  const benchDecisions: Decision[] = [];

  for (const decision of visibleDecisions) {
    if (decision.tile_id && tilesById.has(decision.tile_id)) {
      const list = byTile.get(decision.tile_id) ?? [];
      list.push(decision);
      byTile.set(decision.tile_id, list);
    } else {
      benchDecisions.push(decision);
    }
    if (
      decision.ruin_tile_id &&
      decision.ruin_slot !== null &&
      decision.ruin_slot !== undefined &&
      tilesById.has(decision.ruin_tile_id)
    ) {
      const ruinList = ruinsByTile.get(decision.ruin_tile_id) ?? [];
      ruinList.push(decision);
      ruinsByTile.set(decision.ruin_tile_id, ruinList);
    }
  }

  const driftRatio = (tileId: string) => {
    const list = byTile.get(tileId) ?? [];
    return list.length === 0 ? 0 : list.filter(isInDrift).length / list.length;
  };
  const highestRatio = live.reduce((highest, tile) => Math.max(highest, driftRatio(tile.id)), 0);

  return (
    <div style={{ width: BOARD_WIDTH, maxWidth: '100%', margin: '0 auto' }}>
      <div
        className="hex-board"
        style={{ position: 'relative', width: BOARD_WIDTH, height: BOARD_HEIGHT, margin: '0 auto' }}
      >
        {empty.map((position) => (
          <EmptySlot
            key={`empty-${position.q},${position.r}`}
            {...centre(position)}
            width={HEX_WIDTH}
            height={HEX_HEIGHT}
          />
        ))}
        {live.map((tile) => (
          <Tile
            key={tile.id}
            tile={tile}
            decisions={byTile.get(tile.id) ?? []}
            ruins={ruinsByTile.get(tile.id) ?? []}
            {...centre(tile)}
            width={HEX_WIDTH}
            height={HEX_HEIGHT}
            selectedDecisionId={selectedDecisionId}
            readOnly={readOnly}
            highlighted={highestRatio > 0 && driftRatio(tile.id) === highestRatio}
            changedDecisionIds={changedDecisionIds}
            onSelectDecision={onSelectDecision}
            onDropDecision={readOnly ? undefined : onMoveDecision}
          />
        ))}
      </div>
      {decisions !== undefined ? (
        <Bench
          decisions={benchDecisions}
          tilesById={tilesById}
          selectedDecisionId={selectedDecisionId}
          readOnly={readOnly}
          changedDecisionIds={changedDecisionIds}
          onSelectDecision={onSelectDecision}
          onDropDecision={readOnly ? undefined : onMoveDecision}
        />
      ) : null}
    </div>
  );
}
