import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent,
} from 'react';
import type { Decision, Tile as TileModel } from '../api/client';
import { Bench } from './Bench';
import { EmptySlot } from './EmptySlot';
import {
  HEX_RADIUS,
  MAX_PER_HEX,
  freeNeighbors,
  hexCenter,
  hexKey,
  hexesNeeded,
  layoutTiles,
} from './layout';
import { UI_COLORS } from './sprites/palette';
import { Tile } from './Tile';

const VIEWPORT_HEIGHT = 720;
const DEFAULT_VIEWPORT_WIDTH = 900;
const MIN_ZOOM = 0.3;
const MAX_ZOOM = 2;
const ZOOM_FACTOR = 1.25;
const LONG_PRESS_MS = 550;
const PRESS_TOLERANCE_PX = 8;

type PressState = {
  tileId: string;
  x: number;
  y: number;
  timer: ReturnType<typeof setTimeout>;
};

type TileDragState = {
  tileId: string;
  sx: number;
  sy: number;
  dx: number;
  dy: number;
};

function elementUnderPointer(event: PointerEvent<HTMLElement>): Element | null {
  const fromPoint =
    typeof document.elementFromPoint === 'function'
      ? document.elementFromPoint(event.clientX, event.clientY)
      : null;
  return fromPoint ?? (event.target as Element | null);
}

type ViewState = {
  x: number;
  y: number;
  z: number;
};

type PanState = {
  sx: number;
  sy: number;
  x0: number;
  y0: number;
  z: number;
  k: number;
  pid: number;
};

type HexBoardProps = {
  tiles: TileModel[];
  decisions?: Decision[];
  selectedDecisionId?: string | null;
  readOnly?: boolean;
  changedDecisionIds?: ReadonlySet<string>;
  onSelectDecision?: (decision: Decision) => void;
  onMoveDecision?: (decisionId: string, tileId: string | null) => void;
  onMoveTile?: (tileId: string, q: number, r: number) => void;
  onCreateTile?: (q: number, r: number) => void;
  onOpenTile?: (tileId: string) => void;
  confirmingTileId?: string | null;
  onConfirmTileChange?: (tileId: string | null) => void;
  onDeleteTile?: (tileId: string) => void;
};

export function HexBoard({
  tiles,
  decisions,
  selectedDecisionId,
  readOnly = false,
  changedDecisionIds,
  onSelectDecision,
  onMoveDecision,
  onMoveTile,
  onCreateTile,
  onOpenTile,
  confirmingTileId = null,
  onConfirmTileChange,
  onDeleteTile,
}: HexBoardProps) {
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const pressRef = useRef<PressState | null>(null);
  const [editModeOn, setEditModeOn] = useState(false);
  const [tileDrag, setTileDrag] = useState<TileDragState | null>(null);
  const editMode = editModeOn && !readOnly;
  const panRef = useRef<PanState | null>(null);
  const [userView, setUserView] = useState<ViewState | null>(null);
  const [panning, setPanning] = useState(false);
  const [hoveredTileId, setHoveredTileId] = useState<string | null>(null);
  const [viewportWidth, setViewportWidth] = useState<number>(
    DEFAULT_VIEWPORT_WIDTH,
  );

  useEffect(() => {
    const updateWidth = () => {
      const width = viewportRef.current?.clientWidth;
      if (width && width > 0) setViewportWidth(width);
    };
    updateWidth();
    window.addEventListener('resize', updateWidth);
    return () => window.removeEventListener('resize', updateWidth);
  }, []);

  const live = useMemo(
    () => tiles.filter((tile) => !tile.deleted_at),
    [tiles],
  );
  const tilesById = useMemo(
    () => new Map(live.map((tile) => [tile.id, tile])),
    [live],
  );

  const visibleDecisions = useMemo(
    () => (decisions ?? []).filter((decision) => !decision.dismissed_at),
    [decisions],
  );

  const { byTile, ruinsByTile, benchDecisions } = useMemo(() => {
    const byTileMap = new Map<string, Decision[]>();
    const ruinsMap = new Map<string, Decision[]>();
    const bench: Decision[] = [];

    for (const decision of visibleDecisions) {
      if (decision.tile_id && tilesById.has(decision.tile_id)) {
        const list = byTileMap.get(decision.tile_id) ?? [];
        list.push(decision);
        byTileMap.set(decision.tile_id, list);
      } else {
        bench.push(decision);
      }
      if (
        decision.ruin_tile_id &&
        decision.ruin_slot !== null &&
        decision.ruin_slot !== undefined &&
        tilesById.has(decision.ruin_tile_id)
      ) {
        const list = ruinsMap.get(decision.ruin_tile_id) ?? [];
        list.push(decision);
        ruinsMap.set(decision.ruin_tile_id, list);
      }
    }

    return { byTile: byTileMap, ruinsByTile: ruinsMap, benchDecisions: bench };
  }, [visibleDecisions, tilesById]);

  const layout = useMemo(() => {
    const needed: Record<string, number> = {};
    for (const tile of live) {
      needed[tile.id] = hexesNeeded(visibleDecisions, tile.id);
    }
    return layoutTiles(live, needed);
  }, [live, visibleDecisions]);

  const freeCells = useMemo(
    () => (readOnly ? [] : freeNeighbors(layout.regions, layout.owner)),
    [readOnly, layout],
  );

  const fitView = useMemo<ViewState>(() => {
    let bx0 = Infinity;
    let bx1 = -Infinity;
    let by0 = Infinity;
    let by1 = -Infinity;

    for (const tile of live) {
      const cells = layout.regions[tile.id] ?? [[tile.q, tile.r]];
      for (const cell of cells) {
        const [x, y] = hexCenter(cell);
        bx0 = Math.min(bx0, x - HEX_RADIUS);
        bx1 = Math.max(bx1, x + HEX_RADIUS);
        by0 = Math.min(by0, y - HEX_RADIUS);
        by1 = Math.max(by1, y + HEX_RADIUS);
      }
    }

    for (const cell of freeCells) {
      const [x, y] = hexCenter(cell);
      bx0 = Math.min(bx0, x - HEX_RADIUS);
      bx1 = Math.max(bx1, x + HEX_RADIUS);
      by0 = Math.min(by0, y - HEX_RADIUS);
      by1 = Math.max(by1, y + HEX_RADIUS);
    }

    if (bx0 === Infinity) {
      bx0 = -2 * HEX_RADIUS;
      bx1 = 2 * HEX_RADIUS;
      by0 = -2 * HEX_RADIUS;
      by1 = 2 * HEX_RADIUS;
    }

    const fw = bx1 - bx0 + 40;
    const fh = by1 - by0 + 90;
    const z = Math.max(
      MIN_ZOOM,
      Math.min(1, viewportWidth / fw, VIEWPORT_HEIGHT / fh),
    );
    return {
      z,
      x: -((bx0 + bx1) / 2) * z,
      y: -((by0 + by1) / 2) * z + 10,
    };
  }, [live, layout, freeCells, viewportWidth]);

  const activeView = userView ?? fitView;

  const handlePanDown = (event: PointerEvent<HTMLDivElement>) => {
    const target = event.target as HTMLElement | null;
    if (
      !target ||
      target.getAttribute('data-pan') !== '1' ||
      (event.button !== undefined && event.button !== 0)
    ) {
      return;
    }
    const element = event.currentTarget;
    const rectWidth = element.getBoundingClientRect().width;
    const k =
      element.offsetWidth > 0 && rectWidth > 0
        ? rectWidth / element.offsetWidth
        : 1;
    panRef.current = {
      sx: event.clientX,
      sy: event.clientY,
      x0: activeView.x,
      y0: activeView.y,
      z: activeView.z,
      k,
      pid: event.pointerId,
    };
    try {
      element.setPointerCapture(event.pointerId);
    } catch {
      void 0;
    }
    setPanning(true);
    setUserView({ x: activeView.x, y: activeView.y, z: activeView.z });
  };

  const cancelPress = () => {
    if (pressRef.current) clearTimeout(pressRef.current.timer);
    pressRef.current = null;
  };

  useEffect(() => () => cancelPress(), []);

  const handleTilePointerDown = (tileId: string, event: PointerEvent<Element>) => {
    if (readOnly || (event.button !== undefined && event.button !== 0)) return;
    const x = event.clientX;
    const y = event.clientY;
    if (editMode) {
      event.preventDefault();
      setTileDrag({ tileId, sx: x, sy: y, dx: 0, dy: 0 });
      return;
    }
    cancelPress();
    pressRef.current = {
      tileId,
      x,
      y,
      timer: setTimeout(() => {
        pressRef.current = null;
        setEditModeOn(true);
        setTileDrag({ tileId, sx: x, sy: y, dx: 0, dy: 0 });
      }, LONG_PRESS_MS),
    };
  };

  const finishTileDrag = (event: PointerEvent<HTMLDivElement>) => {
    const drag = tileDrag;
    setTileDrag(null);
    if (!drag || (drag.dx === 0 && drag.dy === 0)) return;
    const target = elementUnderPointer(event);
    const empty = target?.closest('.hex-empty');
    if (empty) {
      const q = Number(empty.getAttribute('data-q'));
      const r = Number(empty.getAttribute('data-r'));
      if (Number.isFinite(q) && Number.isFinite(r)) onMoveTile?.(drag.tileId, q, r);
      return;
    }
    const hex = target?.closest('[data-testid="tile-hex"]');
    const otherId = hex?.getAttribute('data-tile-id');
    if (!otherId || otherId === drag.tileId) return;
    const other = tilesById.get(otherId);
    if (other) onMoveTile?.(drag.tileId, other.q, other.r);
  };

  const handlePanMove = (event: PointerEvent<HTMLDivElement>) => {
    const press = pressRef.current;
    if (
      press &&
      Math.hypot(event.clientX - press.x, event.clientY - press.y) > PRESS_TOLERANCE_PX
    ) {
      cancelPress();
    }
    if (tileDrag) {
      setTileDrag({
        ...tileDrag,
        dx: (event.clientX - tileDrag.sx) / activeView.z,
        dy: (event.clientY - tileDrag.sy) / activeView.z,
      });
      return;
    }
    const current = panRef.current;
    if (!current || current.pid !== event.pointerId) return;
    setUserView({
      x: current.x0 + (event.clientX - current.sx) / current.k,
      y: current.y0 + (event.clientY - current.sy) / current.k,
      z: current.z,
    });
  };

  const handlePanUp = (event: PointerEvent<HTMLDivElement>) => {
    cancelPress();
    if (tileDrag) {
      finishTileDrag(event);
      return;
    }
    if (!panRef.current) return;
    try {
      event.currentTarget.releasePointerCapture(event.pointerId);
    } catch {
      void 0;
    }
    panRef.current = null;
    setPanning(false);
  };

  const handleZoomIn = () => {
    setUserView((current) => {
      const base = current ?? fitView;
      const nextZ = Math.min(MAX_ZOOM, base.z * ZOOM_FACTOR);
      const ratio = nextZ / base.z;
      return { x: base.x * ratio, y: base.y * ratio, z: nextZ };
    });
  };

  const handleZoomOut = () => {
    setUserView((current) => {
      const base = current ?? fitView;
      const nextZ = Math.max(MIN_ZOOM, base.z / ZOOM_FACTOR);
      const ratio = nextZ / base.z;
      return { x: base.x * ratio, y: base.y * ratio, z: nextZ };
    });
  };

  const handleFit = () => {
    setUserView(null);
  };

  return (
    <div>
      <div
        ref={viewportRef}
        data-testid="board-viewport"
        data-pan="1"
        onMouseLeave={() => setHoveredTileId(null)}
        onPointerDown={handlePanDown}
        onPointerMove={handlePanMove}
        onPointerUp={handlePanUp}
        onPointerCancel={handlePanUp}
        style={{
          position: 'relative',
          height: VIEWPORT_HEIGHT,
          marginTop: 10,
          overflow: 'hidden',
          border: `2px solid ${UI_COLORS.line}`,
          backgroundColor: UI_COLORS.viewportBg,
          backgroundImage: `radial-gradient(${UI_COLORS.viewportDot} 1.5px, transparent 1.5px)`,
          backgroundSize: '18px 18px',
          backgroundPosition: `calc(50% + ${activeView.x.toFixed(0)}px) calc(50% + ${activeView.y.toFixed(0)}px)`,
          cursor: panning ? 'grabbing' : 'grab',
          touchAction: 'none',
          userSelect: 'none',
        }}
      >
        <div
          className="hex-board"
          data-testid="board-world"
          data-pan="1"
          data-x={String(activeView.x)}
          data-y={String(activeView.y)}
          data-zoom={String(activeView.z)}
          style={{
            position: 'absolute',
            left: '50%',
            top: '50%',
            width: 1,
            height: 1,
            transform: `translate(${activeView.x.toFixed(1)}px, ${activeView.y.toFixed(1)}px) scale(${activeView.z.toFixed(4)})`,
            transformOrigin: '0 0',
            transition: panning ? 'none' : 'transform 0.35s steps(5, end)',
          }}
        >
          {freeCells.map((coord) => (
            <EmptySlot
              key={`empty-${hexKey(coord)}`}
              coord={coord}
              readOnly={readOnly}
              onEnter={() => setHoveredTileId(null)}
              onCreate={onCreateTile ? ([q, r]) => onCreateTile(q, r) : undefined}
            />
          ))}
          {live.map((tile) => (
            <Tile
              key={tile.id}
              tile={tile}
              cells={layout.regions[tile.id] ?? [[tile.q, tile.r]]}
              decisions={byTile.get(tile.id) ?? []}
              ruins={ruinsByTile.get(tile.id) ?? []}
              selectedDecisionId={selectedDecisionId}
              readOnly={readOnly}
              hovered={!editMode && hoveredTileId === tile.id}
              editing={editMode}
              dragOffset={
                tileDrag && tileDrag.tileId === tile.id
                  ? { dx: tileDrag.dx, dy: tileDrag.dy }
                  : null
              }
              onTilePointerDown={handleTilePointerDown}
              confirmingDelete={!readOnly && confirmingTileId === tile.id}
              onAskDelete={readOnly || !onConfirmTileChange ? undefined : onConfirmTileChange}
              onOpenTile={readOnly ? undefined : onOpenTile}
              onConfirmDelete={onDeleteTile}
              onCancelDelete={() => onConfirmTileChange?.(null)}
              changedDecisionIds={changedDecisionIds}
              onHover={setHoveredTileId}
              onSelectDecision={onSelectDecision}
              onDropDecision={readOnly ? undefined : onMoveDecision}
            />
          ))}
        </div>

        {editMode ? (
          <div
            data-testid="edit-mode-bar"
            style={{
              position: 'absolute',
              left: '50%',
              top: 0,
              transform: 'translateX(-50%)',
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              padding: '4px 4px 4px 12px',
              background: UI_COLORS.anthracite,
              color: UI_COLORS.tileSurface,
              fontSize: 12,
              whiteSpace: 'nowrap',
              zIndex: 7,
            }}
          >
            <span>Edit mode · drag a tile onto a free space, or onto another tile to swap them</span>
            <button
              type="button"
              className="sd-btn"
              onClick={() => {
                cancelPress();
                setTileDrag(null);
                setEditModeOn(false);
              }}
              style={{
                minHeight: 32,
                padding: '0 12px',
                border: `2px solid ${UI_COLORS.tileSurface}`,
                background: UI_COLORS.tileSurface,
                color: UI_COLORS.anthracite,
                cursor: 'pointer',
                font: 'inherit',
                fontSize: 12,
                fontWeight: 600,
              }}
            >
              Done
            </button>
          </div>
        ) : null}

        <div
          style={{
            position: 'absolute',
            right: 10,
            bottom: 10,
            display: 'flex',
            gap: 6,
            alignItems: 'center',
            zIndex: 3,
          }}
        >
          <button
            className="sd-mini"
            type="button"
            onClick={handleZoomOut}
            aria-label="Zoom out"
            style={{
              width: 32,
              height: 32,
              padding: 0,
              border: `2px solid ${UI_COLORS.anthracite}`,
              boxShadow: `2px 2px 0 ${UI_COLORS.anthracite}`,
              color: UI_COLORS.anthracite,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <svg
              width="12"
              height="12"
              viewBox="0 0 12 12"
              aria-hidden="true"
              style={{ shapeRendering: 'crispEdges' }}
            >
              <rect x="1" y="5" width="10" height="2" fill="currentColor" />
            </svg>
          </button>
          <button
            className="sd-mini"
            type="button"
            onClick={handleZoomIn}
            aria-label="Zoom in"
            style={{
              width: 32,
              height: 32,
              padding: 0,
              border: `2px solid ${UI_COLORS.anthracite}`,
              boxShadow: `2px 2px 0 ${UI_COLORS.anthracite}`,
              color: UI_COLORS.anthracite,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <svg
              width="12"
              height="12"
              viewBox="0 0 12 12"
              aria-hidden="true"
              style={{ shapeRendering: 'crispEdges' }}
            >
              <rect x="1" y="5" width="10" height="2" fill="currentColor" />
              <rect x="5" y="1" width="2" height="10" fill="currentColor" />
            </svg>
          </button>
          <button
            className="sd-mini"
            type="button"
            onClick={handleFit}
            style={{
              height: 32,
              padding: '0 10px',
              border: `2px solid ${UI_COLORS.anthracite}`,
              boxShadow: `2px 2px 0 ${UI_COLORS.anthracite}`,
              color: UI_COLORS.anthracite,
              cursor: 'pointer',
              font: 'inherit',
              fontSize: 12,
              fontWeight: 600,
            }}
          >
            Fit
          </button>
        </div>

        <div
          style={{
            position: 'absolute',
            left: 10,
            bottom: 10,
            padding: '4px 8px',
            background: 'rgba(251, 250, 247, 0.9)',
            fontSize: 12,
            color: UI_COLORS.label,
            pointerEvents: 'none',
            zIndex: 3,
          }}
        >
          {`Drag background to pan · max ${MAX_PER_HEX} decisions per hex`}
        </div>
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
