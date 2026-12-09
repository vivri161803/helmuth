export type TileColorSwatch = {
  primary: string;
  light: string;
  dark: string;
  surface: string;
};

export const UI_COLORS = {
  ivoryBg: '#f6f1e5',
  tileSurface: '#faf6ec',
  emptyHex: '#ece6d8',
  anthracite: '#2f2f2f',
  terracotta: '#c85a32',
  ruinDark: '#5e5b55',
  ruinMid: '#8a867e',
  ruinLight: '#bab6ae',
} as const;

export const TILE_PALETTE: Record<string, TileColorSwatch> = {
  inchiostro: {
    primary: '#2d3444',
    light: '#556078',
    dark: '#181c26',
    surface: '#eef0f4',
  },
  avorio: {
    primary: '#a89268',
    light: '#d4c39c',
    dark: '#6c5a3c',
    surface: '#faf5e8',
  },
  'blu notte': {
    primary: '#233b5d',
    light: '#476a99',
    dark: '#142338',
    surface: '#edf1f7',
  },
  'verde abete': {
    primary: '#264d3b',
    light: '#497d64',
    dark: '#162f23',
    surface: '#edf4f0',
  },
  viola: {
    primary: '#52346b',
    light: '#7e599c',
    dark: '#331f44',
    surface: '#f3eff7',
  },
};

export function resolveTileColor(name: string): TileColorSwatch {
  return TILE_PALETTE[name] ?? TILE_PALETTE.inchiostro;
}
