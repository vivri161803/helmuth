import { cleanup, render } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import type { Tile as TileModel } from '../api/client';
import { makeTiles } from './boardFixture';
import { Tile } from './Tile';

function tileModel(): TileModel {
  return makeTiles()[0] as TileModel;
}

function renderTile(props: { confirmingDelete?: boolean; hovered?: boolean }) {
  const tile = tileModel();
  render(
    <Tile
      tile={tile}
      cells={[[tile.q, tile.r]]}
      decisions={[]}
      ruins={[]}
      onAskDelete={() => undefined}
      onOpenTile={() => undefined}
      {...props}
    />,
  );
  return document.querySelector<HTMLElement>('.hex-tile')!;
}

describe('Layer of the tile with the delete box', () => {
  afterEach(() => {
    cleanup();
  });

  it('the tile showing the confirmation sits above the others', () => {
    const confirming = renderTile({ confirmingDelete: true });
    expect(confirming.style.zIndex).toBe('10');
  });

  it('a still tile does not raise its layer', () => {
    const idle = renderTile({});
    expect(idle.style.zIndex).toBe('');
  });

  it('the tile under the mouse sits above still tiles but below the confirmation', () => {
    const hovered = renderTile({ hovered: true });
    expect(Number(hovered.style.zIndex)).toBeGreaterThan(0);
    expect(Number(hovered.style.zIndex)).toBeLessThan(10);
  });
});
