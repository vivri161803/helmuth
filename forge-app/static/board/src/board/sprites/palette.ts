export type TileColorSwatch = {
  fill: string;
  outline: string;
  primary: string;
  light: string;
  dark: string;
  surface: string;
};

export const UI_COLORS = {
  ivoryBg: '#f6f4ef',
  tileSurface: '#fbfaf7',
  viewportBg: '#f3f0e9',
  viewportDot: '#d9d3c7',
  emptyHex: '#efebe3',
  anthracite: '#1f1e1c',
  muted: '#6b675f',
  label: '#5e5a53',
  line: '#e2ddd3',
  lineStrong: '#cfc9bd',
  hexStroke: '#cfc9bd',
  terracotta: '#c2502e',
  terracottaText: '#9c3c1e',
  terracottaSoft: 'rgba(194, 80, 46, 0.14)',
  ruinDark: '#5e5b55',
  ruinMid: '#7a766e',
  ruinLight: '#bab6ae',
  ruinFill: '#7a766e',
  ruinOutline: '#fbfaf7',
  originRuinFill: '#8a857c',
  originRuinOutline: '#e9e5dc',
  cloudLight: '#f4f2ec',
  cloudHeavy: '#a9a6a8',
  rain: '#5c88b0',
} as const;

export const TILE_PALETTE: Record<string, TileColorSwatch> = {
  inchiostro: {
    fill: '#1f1e1c',
    outline: '#fbfaf7',
    primary: '#1f1e1c',
    light: '#556078',
    dark: '#181c26',
    surface: '#eef0f4',
  },
  avorio: {
    fill: '#fbfaf7',
    outline: '#1f1e1c',
    primary: '#a89268',
    light: '#d4c39c',
    dark: '#6c5a3c',
    surface: '#faf5e8',
  },
  'blu notte': {
    fill: '#2f5d8a',
    outline: '#fbfaf7',
    primary: '#2f5d8a',
    light: '#476a99',
    dark: '#142338',
    surface: '#edf1f7',
  },
  'verde abete': {
    fill: '#2f5a3a',
    outline: '#fbfaf7',
    primary: '#2f5a3a',
    light: '#497d64',
    dark: '#162f23',
    surface: '#edf4f0',
  },
  viola: {
    fill: '#5b4b8a',
    outline: '#fbfaf7',
    primary: '#5b4b8a',
    light: '#7e599c',
    dark: '#331f44',
    surface: '#f3eff7',
  },
};

const COLOR_ALIASES: Record<string, string> = {
  blu: 'blu notte',
  abete: 'verde abete',
};

export function resolveTileColor(name: string): TileColorSwatch {
  const key = COLOR_ALIASES[name] ?? name;
  return TILE_PALETTE[key] ?? TILE_PALETTE.inchiostro;
}
