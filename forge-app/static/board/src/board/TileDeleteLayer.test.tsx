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

describe('Livello della tile con il riquadro di cancellazione', () => {
  afterEach(() => {
    cleanup();
  });

  it('la tile che mostra la conferma sta sopra le altre', () => {
    const confirming = renderTile({ confirmingDelete: true });
    expect(confirming.style.zIndex).toBe('10');
  });

  it('una tile ferma non alza il suo livello', () => {
    const idle = renderTile({});
    expect(idle.style.zIndex).toBe('');
  });

  it('la tile sotto il mouse sta sopra le tile ferme ma sotto la conferma', () => {
    const hovered = renderTile({ hovered: true });
    expect(Number(hovered.style.zIndex)).toBeGreaterThan(0);
    expect(Number(hovered.style.zIndex)).toBeLessThan(10);
  });
});
