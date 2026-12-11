import { HEX_SHAPE } from './Tile';
import { UI_COLORS } from './sprites/palette';

type EmptySlotProps = {
  left: number;
  top: number;
  width: number;
  height: number;
};

export function EmptySlot({ left, top, width, height }: EmptySlotProps) {
  return (
    <div
      className="hex-empty"
      aria-hidden="true"
      style={{
        position: 'absolute',
        left,
        top,
        width,
        height,
        clipPath: HEX_SHAPE,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: UI_COLORS.hexStroke,
        fontSize: 16,
      }}
    >
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}
      >
        <polygon
          points="25,0.5 75,0.5 99.5,50 75,99.5 25,99.5 0.5,50"
          fill={UI_COLORS.emptyHex}
          fillOpacity={0.5}
          stroke={UI_COLORS.hexStroke}
          strokeWidth={1}
          strokeDasharray="3 4"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      <span style={{ position: 'relative' }}>+</span>
    </div>
  );
}
