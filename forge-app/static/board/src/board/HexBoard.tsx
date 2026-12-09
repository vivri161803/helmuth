import type { Tile } from '../api/client';

const GRID_RADIUS = 2;
const HEX_SIZE = 56;
const HEX_WIDTH = Math.sqrt(3) * HEX_SIZE;
const HEX_HEIGHT = 2 * HEX_SIZE;
const HEX_SHAPE = 'polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%)';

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

function centre({ q, r }: Position) {
  return {
    left: HEX_WIDTH * (q + r / 2) + HEX_WIDTH * GRID_RADIUS,
    top: HEX_SIZE * 1.5 * r + HEX_SIZE * 1.5 * GRID_RADIUS,
  };
}

const BOARD_WIDTH = HEX_WIDTH * (2 * GRID_RADIUS + 1);
const BOARD_HEIGHT = HEX_SIZE * 1.5 * 2 * GRID_RADIUS + HEX_HEIGHT;

export function HexBoard({ tiles }: { tiles: Tile[] }) {
  const live = tiles.filter((tile) => !tile.deleted_at);
  const occupied = new Set(live.map((tile) => `${tile.q},${tile.r}`));
  const empty = boardPositions().filter(({ q, r }) => !occupied.has(`${q},${r}`));

  return (
    <div className="hex-board" style={{ position: 'relative', width: BOARD_WIDTH, height: BOARD_HEIGHT }}>
      {empty.map((position) => (
        <div
          key={`empty-${position.q},${position.r}`}
          className="hex-empty"
          aria-hidden="true"
          style={{
            position: 'absolute',
            ...centre(position),
            width: HEX_WIDTH,
            height: HEX_HEIGHT,
            clipPath: HEX_SHAPE,
            background: '#ece6d8',
          }}
        />
      ))}
      {live.map((tile) => (
        <div
          key={tile.id}
          className="hex-tile"
          data-q={tile.q}
          data-r={tile.r}
          title={tile.description}
          style={{
            position: 'absolute',
            ...centre(tile),
            width: HEX_WIDTH,
            height: HEX_HEIGHT,
            clipPath: HEX_SHAPE,
            background: '#faf6ec',
            border: '1px solid #2f2f2f',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            textAlign: 'center',
            fontSize: 12,
            padding: 8,
            boxSizing: 'border-box',
          }}
        >
          <span>{tile.title}</span>
        </div>
      ))}
    </div>
  );
}
