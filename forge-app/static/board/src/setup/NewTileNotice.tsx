import { useEffect, useId, useRef } from 'react';
import type { Tile } from '../api/client';
import { resolveBiome } from '../board/sprites/biomes';
import { UI_COLORS } from '../board/sprites/palette';

type NewTileNoticeProps = {
  tile: Tile;
  onClose: () => void;
};

const PANEL_BG = '#FBFAF7';
const SOFT_TEXT = '#3E3B36';

export function NewTileNotice({ tile, onClose }: NewTileNoticeProps) {
  const titleId = useId();
  const closeRef = useRef<HTMLButtonElement | null>(null);
  const frame = resolveBiome(tile.biome).frame;

  useEffect(() => {
    closeRef.current?.focus();
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [onClose]);

  return (
    <div
      onClick={onClose}
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 50,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 16,
        background: 'rgba(31, 30, 28, 0.35)',
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
        className="sd-pop"
        style={{
          width: '100%',
          maxWidth: 420,
          background: PANEL_BG,
          border: `3px solid ${PANEL_BG}`,
          boxShadow: [
            `0 -4px 0 0 ${frame}`,
            `0 4px 0 0 ${frame}`,
            `-4px 0 0 0 ${frame}`,
            `4px 0 0 0 ${frame}`,
            `inset 0 0 0 2px ${frame}`,
            `8px 8px 0 4px rgba(31, 30, 28, 0.25)`,
          ].join(', '),
          color: UI_COLORS.anthracite,
          fontSize: 14,
          lineHeight: 1.45,
          overflowWrap: 'anywhere',
        }}
      >
        <div style={{ padding: '10px 14px', background: frame, color: PANEL_BG }}>
          <div
            className="hm-mono"
            style={{ fontSize: 11, letterSpacing: '0.06em', textTransform: 'uppercase', opacity: 0.9 }}
          >
            New tile
          </div>
          <div id={titleId} style={{ fontWeight: 600, fontSize: 15 }}>
            {`«${tile.title}» is on the board`}
          </div>
        </div>
        <div style={{ padding: '14px 16px 16px', display: 'flex', flexDirection: 'column', gap: 10 }}>
          <p style={{ margin: 0 }}>
            <strong>Pawns already on the board stay where they are.</strong> Helmuth does not move them
            into the new tile: if some of them belong here, drag them onto it.
          </p>
          <p style={{ margin: 0, color: SOFT_TEXT }}>
            From now on the tile is a candidate whenever the classifier places a pawn: new decisions
            found by Refresh, decisions whose text changes, and pawns left in Other after a tile is
            deleted. Those moves arrive as suggestions to confirm.
          </p>
          <p style={{ margin: 0, fontSize: 12, color: '#6B675F' }}>
            The description and the suggested sources tell the classifier what belongs here.
          </p>
          <button
            ref={closeRef}
            type="button"
            className="sd-btn"
            onClick={onClose}
            style={{
              alignSelf: 'flex-start',
              minHeight: 44,
              padding: '0 18px',
              border: `2px solid ${UI_COLORS.anthracite}`,
              boxShadow: `3px 3px 0 ${UI_COLORS.anthracite}`,
              background: UI_COLORS.anthracite,
              color: PANEL_BG,
              cursor: 'pointer',
              font: 'inherit',
              fontWeight: 600,
            }}
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
}
