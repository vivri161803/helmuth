import { useState } from 'react';
import { HEX_RADIUS, hexCenter, hexPoints, type HexCoord } from './layout';
import { UI_COLORS } from './sprites/palette';

type EmptySlotProps = {
  coord: HexCoord;
  onEnter?: () => void;
  onCreate?: (coord: HexCoord) => void;
  readOnly?: boolean;
};

export function EmptySlot({ coord, onEnter, onCreate, readOnly = false }: EmptySlotProps) {
  const [hovered, setHovered] = useState(false);
  const [cx, cy] = hexCenter(coord);
  const pad = HEX_RADIUS + 4;
  const size = pad * 2;
  const localPoints = hexPoints(pad, pad, HEX_RADIUS - 3);

  return (
    <div
      className="hex-empty"
      data-q={String(coord[0])}
      data-r={String(coord[1])}
      style={{
        position: 'absolute',
        left: cx - pad,
        top: cy - pad,
        width: size,
        height: size,
        pointerEvents: 'none',
      }}
    >
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        aria-hidden="true"
        style={{
          position: 'absolute',
          left: 0,
          top: 0,
          shapeRendering: 'crispEdges',
          overflow: 'visible',
        }}
      >
        <polygon
          data-pan="1"
          points={localPoints}
          onMouseEnter={() => {
            setHovered(true);
            onEnter?.();
          }}
          onMouseLeave={() => setHovered(false)}
          style={{
            fill: hovered ? UI_COLORS.emptyHex : 'transparent',
            stroke: hovered ? UI_COLORS.muted : UI_COLORS.lineStrong,
            strokeWidth: 1.5,
            strokeDasharray: '5 5',
            transition: 'fill 0.2s',
            pointerEvents: 'all',
          }}
        />
      </svg>
      {readOnly ? null : (
        <div
          style={{
            position: 'absolute',
            left: pad,
            top: pad,
            transform: 'translate(-50%, -50%)',
            pointerEvents: 'auto',
          }}
        >
          <button
            className="sd-btn"
            type="button"
            onMouseEnter={() => {
              setHovered(true);
              onEnter?.();
            }}
            onMouseLeave={() => setHovered(false)}
            onFocus={() => setHovered(true)}
            onBlur={() => setHovered(false)}
            onClick={() => onCreate?.(coord)}
            aria-label="Create a new tile here"
            style={{
              width: 44,
              height: 44,
              padding: 0,
              border: `2px dashed ${hovered ? UI_COLORS.anthracite : '#b9b3a8'}`,
              background: hovered ? UI_COLORS.tileSurface : 'transparent',
              color: hovered ? UI_COLORS.anthracite : '#8a857c',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 14 14"
              aria-hidden="true"
              style={{ shapeRendering: 'crispEdges' }}
            >
              <rect x="6" y="1" width="2" height="12" fill="currentColor" />
              <rect x="1" y="6" width="12" height="2" fill="currentColor" />
            </svg>
          </button>
        </div>
      )}
    </div>
  );
}
