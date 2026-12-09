import { UI_COLORS } from './sprites/palette';

const HEX_SHAPE = 'polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%)';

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
        background: UI_COLORS.emptyHex,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: '#a39b8b',
        fontSize: 16,
      }}
    >
      +
    </div>
  );
}
