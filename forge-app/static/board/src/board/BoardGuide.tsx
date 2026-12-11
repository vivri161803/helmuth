import type { BoardStep, Tile } from '../api/client';
import { MAX_PER_HEX } from './layout';
import { UI_COLORS } from './sprites/palette';

const BOARD_CHANGE_TYPES = new Set([
  'tile_created',
  'tile_deleted',
  'tile_moved',
  'decision_moved',
]);

function utcDay(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value.slice(0, 10);
  return parsed.toISOString().slice(0, 10);
}

function describeBoardChange(
  step: BoardStep,
  tilesById: ReadonlyMap<string, Tile>,
): string {
  const firstTile = step.changed_tiles?.[0];
  const firstDecision = step.changed_decisions?.[0];

  if (step.type === 'tile_created') {
    return firstTile ? `Tile "${firstTile.title}" created` : 'Tile created';
  }
  if (step.type === 'tile_deleted') {
    return firstTile ? `Tile "${firstTile.title}" deleted` : 'Tile deleted';
  }
  if (step.type === 'tile_moved') {
    return firstTile ? `Tile "${firstTile.title}" moved on the board` : 'Tile moved on the board';
  }
  if (firstDecision) {
    const targetTile = firstDecision.tile_id
      ? tilesById.get(firstDecision.tile_id)?.title
      : null;
    return `"${firstDecision.statement}" moved to ${targetTile ?? 'Other'}`;
  }
  return 'Decision moved on the board';
}

type BoardGuideProps = {
  steps: readonly BoardStep[];
  tiles: readonly Tile[];
};

export function BoardGuide({ steps, tiles }: BoardGuideProps) {
  const today = new Date().toISOString().slice(0, 10);
  const tilesById = new Map(tiles.map((tile) => [tile.id, tile]));
  const liveTileCount = tiles.filter((tile) => !tile.deleted_at).length;

  const todayChanges = steps
    .filter(
      (step) =>
        BOARD_CHANGE_TYPES.has(step.type) && utcDay(step.occurred_at) === today,
    )
    .slice()
    .reverse()
    .map((step) => ({
      seq: step.seq,
      text: describeBoardChange(step, tilesById),
    }));

  return (
    <section
      aria-label="Your board"
      className="hm-card"
      style={{ padding: '20px 22px' }}
    >
      <div className="hm-eyebrow" style={{ color: UI_COLORS.label }}>
        Your board
      </div>
      <p style={{ margin: '10px 0 0' }}>
        {liveTileCount === 1
          ? 'Each tile is a part of the project, with its sources in Confluence, Jira and Bitbucket. We proposed 1 tile: keep it, delete it or add new ones in the dashed spaces.'
          : `Each tile is a part of the project, with its sources in Confluence, Jira and Bitbucket. We proposed ${liveTileCount} tiles: keep them, delete them or add new ones in the dashed spaces.`}
      </p>
      <div
        style={{
          marginTop: 14,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          fontSize: 13,
          color: '#3e3b36',
        }}
      >
        <div>
          Hover over a tile to inspect it and see its controls at the bottom.
        </div>
        <div>
          Hold a tile to enter edit mode and drag it to another spot on the
          board.
        </div>
        <div>
          {`Each hex holds at most ${MAX_PER_HEX} decisions. When there are more, the biome grows by one hex. If there is no free space around it, neighbouring tiles are pushed outward.`}
        </div>
        <div>
          The board has no edges: there are always free spaces around the tiles
          to add new ones.
        </div>
        <div>
          Click a pawn to see where it comes from and how it changed.
        </div>
        <div>
          Drag a pawn onto another tile if it is in the wrong place.
        </div>
      </div>
      {todayChanges.length > 0 ? (
        <div style={{ marginTop: 18 }}>
          <div className="hm-eyebrow" style={{ color: UI_COLORS.label }}>
            Board changes
          </div>
          <ul
            style={{
              margin: '6px 0 0',
              padding: 0,
              listStyle: 'none',
              display: 'flex',
              flexDirection: 'column',
            }}
          >
            {todayChanges.map((change) => (
              <li
                key={change.seq}
                style={{
                  padding: '8px 0',
                  borderTop: '1px solid #ece8e0',
                  fontSize: 13,
                }}
              >
                <span
                  className="hm-mono"
                  style={{ fontSize: 11, color: UI_COLORS.muted }}
                >
                  today
                </span>
                {' · '}
                {change.text}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
