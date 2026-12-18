import { useEffect, useId, useMemo, useRef, useState, type ChangeEvent } from 'react';
import {
  searchSources,
  type SourceItem,
  type SourceKind,
  type SourceSearchResponse,
  type Tile,
  type TileSpec,
} from '../api/client';
import { BIOMES, resolveBiome, type BiomeSpec } from '../board/sprites/biomes';
import { resolveTileColor, TILE_PALETTE, UI_COLORS } from '../board/sprites/palette';
import { pawnSpriteCells, PAWN_SPRITES } from '../board/sprites/pawns';

type SourceKey = 'confluence_pages' | 'jira' | 'repo_paths';
type JiraKind = 'jira_epics' | 'jira_components' | 'jira_labels';
type Sources = NonNullable<TileSpec['sources']>;

type MenuState = {
  group: SourceKey;
  mode: 'search' | 'browse';
  path: string;
  items: SourceItem[];
  status: 'loading' | 'ready' | 'error' | 'unrecognised';
};

const SEARCH_DELAY_MS = 300;
const MIN_QUERY = 2;
const LINK = /^https?:\/\//i;
const SEARCH_UNAVAILABLE = 'Search is not available right now. You can still add it by hand.';
const LINK_NOT_RECOGNISED =
  "This link was not recognised. Paste a Confluence page, a Jira issue or a path in the board's repository.";

const BIOME_OPTIONS: readonly (readonly [string, string])[] = [
  ['prateria', 'Grassland'],
  ['foresta', 'Forest'],
  ['montagna', 'Mountain'],
  ['tundra', 'Tundra'],
  ['deserto', 'Desert'],
  ['lava', 'Lava'],
  ['mare', 'Sea'],
  ['palude', 'Swamp'],
];

const SET_OPTIONS: readonly (readonly [string, string])[] = [
  ['edifici', 'Buildings'],
  ['alberi', 'Trees'],
  ['cristalli', 'Crystals'],
  ['barche', 'Boats'],
  ['torri', 'Towers'],
];

const COLOR_OPTIONS: readonly (readonly [string, string])[] = [
  ['inchiostro', 'Ink'],
  ['avorio', 'Ivory'],
  ['blu notte', 'Night blue'],
  ['verde abete', 'Fir green'],
  ['viola', 'Violet'],
];

const JIRA_KINDS: readonly (readonly [JiraKind, string])[] = [
  ['jira_epics', 'Epic'],
  ['jira_components', 'Component'],
  ['jira_labels', 'Label'],
];

const SOURCE_GROUPS: readonly {
  key: SourceKey;
  title: string;
  color: string;
  placeholder: string;
}[] = [
  { key: 'confluence_pages', title: 'Confluence pages', color: '#2F5D8A', placeholder: 'Space › Page › Section' },
  { key: 'jira', title: 'Jira: epics, components, labels', color: '#5B4B8A', placeholder: 'CHK-1 or checkout-core' },
  { key: 'repo_paths', title: 'Paths in the Bitbucket repository', color: '#2F5A3A', placeholder: 'src/payments/**' },
];

const TEXT = '#1F1E1C';
const SOFT_TEXT = '#3E3B36';
const HINT = '#6B675F';
const FIELD_BORDER = '#CFC9BD';
const IDLE_BORDER = '#DCD6CB';
const PREVIEW_BG = '#F1EEE7';
const PANEL_BG = '#FBFAF7';

type Draft = {
  title: string;
  description: string;
  biome: string;
  pawnSet: string;
  color: string;
  sources: Required<Sources>;
};

type PixelRect = { x: number; y: number; w: number; h: number; f: string };

function emptySources(): Required<Sources> {
  return {
    confluence_pages: [],
    jira_epics: [],
    jira_components: [],
    jira_labels: [],
    repo_paths: [],
  };
}

function draftFrom(tile: Tile | null): Draft {
  const sources = { ...emptySources(), ...(tile?.sources ?? {}) };
  return {
    title: tile?.title ?? '',
    description: tile?.description ?? '',
    biome: tile?.biome ?? 'prateria',
    pawnSet: tile?.pawn_set ?? 'edifici',
    color: tile?.color ?? 'inchiostro',
    sources: {
      confluence_pages: [...(sources.confluence_pages ?? [])],
      jira_epics: [...(sources.jira_epics ?? [])],
      jira_components: [...(sources.jira_components ?? [])],
      jira_labels: [...(sources.jira_labels ?? [])],
      repo_paths: [...(sources.repo_paths ?? [])],
    },
  };
}

function hexRects(biome: BiomeSpec, cx: number, cy: number, radius: number, cell: number): PixelRect[] {
  const out: PixelRect[] = [];
  const half = (radius * Math.sqrt(3)) / 2;
  const j0 = Math.ceil((cy - half) / cell);
  const j1 = Math.floor((cy + half) / cell) - 1;
  for (let j = j0; j <= j1; j += 1) {
    const yc = j * cell + cell / 2;
    const width = radius - Math.abs(yc - cy) / Math.sqrt(3);
    const i0 = Math.ceil((cx - width) / cell);
    const i1 = Math.floor((cx + width) / cell) - 1;
    if (i1 < i0) continue;
    out.push({ x: i0 * cell, y: j * cell, w: (i1 - i0 + 1) * cell, h: cell, f: biome.g });
    for (let i = i0; i <= i1; i += 1) {
      const k = (i * 31 + j * 17) % 11;
      if (k === 0) out.push({ x: i * cell, y: j * cell, w: cell, h: cell, f: biome.g2 });
      else if (k === 5 && (i + j) % 3 === 0) out.push({ x: i * cell, y: j * cell, w: cell, h: cell, f: biome.d });
    }
  }
  return out;
}

function previewRects(draft: Draft): PixelRect[] {
  const biome = resolveBiome(draft.biome);
  const color = resolveTileColor(draft.color);
  const rects = hexRects(biome, 84, 73, 80, 6);
  const pawns: readonly (readonly [number, number])[] = [
    [60, 52],
    [100, 66],
    [72, 92],
  ];
  for (const [x, y] of pawns) {
    for (const cell of pawnSpriteCells(draft.pawnSet, color.fill, color.outline)) {
      rects.push({ x: x - 10 + cell.x, y: y - 10 + cell.y, w: 3, h: 3, f: cell.f });
    }
  }
  return rects;
}

function biomeSwatch(biome: BiomeSpec): { x: number; y: number; f: string }[] {
  const cells: { x: number; y: number; f: string }[] = [];
  for (let y = 0; y < 4; y += 1) {
    for (let x = 0; x < 8; x += 1) {
      const h = (x * 5 + y * 3) % 7;
      cells.push({ x, y, f: h === 0 ? biome.d : h % 2 ? biome.g : biome.g2 });
    }
  }
  return cells;
}

function sourceLabels(sources: Required<Sources>, key: SourceKey): { label: string; field: keyof Sources; index: number }[] {
  if (key === 'jira') {
    return JIRA_KINDS.flatMap(([field, name]) =>
      sources[field].map((value, index) => ({ label: `${name} ${value}`, field, index })),
    );
  }
  return sources[key].map((value, index) => ({ label: value, field: key, index }));
}

const visuallyHidden = {
  position: 'absolute',
  width: 1,
  height: 1,
  overflow: 'hidden',
  clip: 'rect(0 0 0 0)',
} as const;

const fieldLabel = { display: 'block', fontSize: 12, fontWeight: 600, color: SOFT_TEXT } as const;
const hint = { fontSize: 12, color: HINT } as const;

type TileEditorProps = {
  mode: 'new' | 'view';
  tile?: Tile | null;
  q?: number;
  r?: number;
  busy?: boolean;
  error?: string | null;
  onCreate?: (spec: TileSpec) => void;
  onClose: () => void;
  onDelete?: () => void;
  search?: SourceSearch;
};

export type SourceSearch = (
  kind: SourceKind,
  q: string,
  path: string,
) => Promise<SourceSearchResponse>;

export function TileEditor({
  mode,
  tile = null,
  q = 0,
  r = 0,
  busy = false,
  error = null,
  onCreate,
  onClose,
  onDelete,
  search = searchSources,
}: TileEditorProps) {
  const ids = useId();
  const readOnly = mode === 'view';
  const [draft, setDraft] = useState<Draft>(() => draftFrom(tile));
  const [inputs, setInputs] = useState<Record<SourceKey, string>>({
    confluence_pages: '',
    jira: '',
    repo_paths: '',
  });
  const [jiraKind, setJiraKind] = useState<JiraKind>('jira_epics');
  const [menu, setMenu] = useState<MenuState | null>(null);
  const requestRef = useRef(0);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    },
    [],
  );

  const biome = resolveBiome(draft.biome);
  const color = resolveTileColor(draft.color);
  const preview = useMemo(() => previewRects(draft), [draft]);
  const cantSave = !draft.title.trim() || !draft.description.trim() || busy;
  const setName = SET_OPTIONS.find(([key]) => key === draft.pawnSet)?.[1] ?? draft.pawnSet;
  const colorName = COLOR_OPTIONS.find(([key]) => key === draft.color)?.[1] ?? draft.color;

  const update = (patch: Partial<Draft>) => setDraft((current) => ({ ...current, ...patch }));

  const addValue = (field: keyof Sources, value: string) => {
    setDraft((current) =>
      current.sources[field].includes(value)
        ? current
        : {
            ...current,
            sources: { ...current.sources, [field]: [...current.sources[field], value] },
          },
    );
  };

  const closeMenu = () => {
    requestRef.current += 1;
    if (timerRef.current) clearTimeout(timerRef.current);
    setMenu(null);
  };

  const addSource = (key: SourceKey) => {
    const value = inputs[key].trim();
    if (!value) return;
    addValue(key === 'jira' ? jiraKind : key, value);
    setInputs((current) => ({ ...current, [key]: '' }));
    closeMenu();
  };

  const kindFor = (key: SourceKey): SourceKind => (key === 'jira' ? jiraKind : key);

  const runSearch = (key: SourceKey, kind: SourceKind, q: string, path: string, browsing: boolean) => {
    requestRef.current += 1;
    const request = requestRef.current;
    const base = { group: key, mode: browsing ? 'browse' : 'search', path } as const;
    setMenu({ ...base, items: [], status: 'loading' });
    search(kind, q, path)
      .then((response) => {
        if (request !== requestRef.current) return;
        const items = response.items ?? [];
        if (kind === 'link') {
          const first = items[0];
          if (!first) {
            setMenu({ ...base, items: [], status: 'unrecognised' });
            return;
          }
          addValue(first.group, first.value);
          setInputs((current) => ({ ...current, [key]: '' }));
          setMenu(null);
          return;
        }
        setMenu({ ...base, items, status: 'ready' });
      })
      .catch(() => {
        if (request !== requestRef.current) return;
        setMenu({ ...base, items: [], status: 'error' });
      });
  };

  const typeSource = (key: SourceKey, value: string) => {
    setInputs((current) => ({ ...current, [key]: value }));
    if (timerRef.current) clearTimeout(timerRef.current);
    const text = value.trim();
    if (LINK.test(text)) {
      timerRef.current = setTimeout(() => runSearch(key, 'link', text, '', false), SEARCH_DELAY_MS);
      return;
    }
    if (text.length < MIN_QUERY) {
      requestRef.current += 1;
      setMenu(null);
      return;
    }
    timerRef.current = setTimeout(
      () => runSearch(key, kindFor(key), text, '', false),
      SEARCH_DELAY_MS,
    );
  };

  const browse = (key: SourceKey, path = '') => {
    if (timerRef.current) clearTimeout(timerRef.current);
    runSearch(key, kindFor(key), '', path, true);
  };

  const pick = (key: SourceKey, item: SourceItem) => {
    if (item.folder && item.group === 'repo_paths') {
      browse(key, item.value);
      return;
    }
    addValue(item.group, item.value);
    setInputs((current) => ({ ...current, [key]: '' }));
    closeMenu();
  };

  const parentOf = (path: string) => path.split('/').slice(0, -1).join('/');

  const removeSource = (field: keyof Sources, index: number) => {
    setDraft((current) => ({
      ...current,
      sources: {
        ...current.sources,
        [field]: current.sources[field].filter((_, position) => position !== index),
      },
    }));
  };

  const submit = () => {
    if (cantSave || !onCreate) return;
    onCreate({
      title: draft.title.trim(),
      description: draft.description.trim(),
      biome: draft.biome,
      pawn_set: draft.pawnSet,
      color: draft.color,
      q,
      r,
      sources: draft.sources,
    });
  };

  const pickStyle = (on: boolean) => ({
    border: `2px solid ${on ? TEXT : IDLE_BORDER}`,
    cursor: readOnly ? 'default' : 'pointer',
  });

  return (
    <div
      role="dialog"
      aria-label={readOnly ? `Tile panel: ${draft.title}` : 'New tile'}
      style={{
        boxSizing: 'border-box',
        width: '100%',
        padding: 4,
        fontSize: 14,
        lineHeight: 1.45,
        color: TEXT,
        overflowWrap: 'anywhere',
        minWidth: 0,
      }}
    >
      <div
        style={{
          background: PANEL_BG,
          border: `3px solid ${PANEL_BG}`,
          boxShadow: `0 -4px 0 0 ${biome.frame}, 0 4px 0 0 ${biome.frame}, -4px 0 0 0 ${biome.frame}, 4px 0 0 0 ${biome.frame}, inset 0 0 0 2px ${biome.frame}`,
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            padding: '10px 12px',
            background: biome.frame,
            color: PANEL_BG,
          }}
        >
          <div style={{ flex: 1, minWidth: 0 }}>
            <div
              className="hm-mono"
              style={{ fontSize: 11, letterSpacing: '0.06em', textTransform: 'uppercase', opacity: 0.9 }}
            >
              {readOnly ? 'Tile panel' : 'New tile'}
            </div>
            <div style={{ fontWeight: 600, fontSize: 15 }}>{draft.title.trim() || 'Untitled'}</div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close the tile editor"
            style={{
              flex: 'none',
              width: 44,
              height: 44,
              margin: '-8px -8px -8px 0',
              border: 0,
              background: 'transparent',
              color: PANEL_BG,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true" style={{ shapeRendering: 'crispEdges' }}>
              <path
                d="M2 2h2v2H2zM4 4h2v2H4zM6 6h2v2H6zM8 4h2v2H8zM10 2h2v2h-2zM4 8h2v2H4zM2 10h2v2H2zM8 8h2v2H8zM10 10h2v2h-2z"
                fill="currentColor"
              />
            </svg>
          </button>
        </div>

        <div style={{ padding: '16px 18px 18px', display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div style={{ display: 'flex', justifyContent: 'center', padding: '6px 0 2px', background: PREVIEW_BG }}>
            <svg
              width="168"
              height="146"
              viewBox="0 0 168 146"
              role="img"
              aria-label="Tile preview"
              style={{ display: 'block', shapeRendering: 'crispEdges' }}
            >
              {preview.map((rect, index) => (
                <rect key={index} x={rect.x} y={rect.y} width={rect.w} height={rect.h} fill={rect.f} />
              ))}
            </svg>
          </div>

          {readOnly ? (
            <div style={{ padding: '10px 12px', background: PREVIEW_BG, fontSize: 13, color: SOFT_TEXT }}>
              Tiles cannot be changed after they are created, so the history of the board stays readable. To
              change it, delete it and create a new one: its pawns move to Other and are reclassified.
            </div>
          ) : null}

          <div>
            <label htmlFor={`${ids}-title`} style={fieldLabel}>
              Title
            </label>
            <input
              id={`${ids}-title`}
              type="text"
              value={draft.title}
              disabled={readOnly}
              placeholder="E.g. Payments"
              onChange={(event: ChangeEvent<HTMLInputElement>) => update({ title: event.target.value })}
              style={{
                boxSizing: 'border-box',
                width: '100%',
                marginTop: 4,
                minHeight: 44,
                padding: '0 10px',
                border: `2px solid ${FIELD_BORDER}`,
                background: '#FFFFFF',
                font: 'inherit',
                color: TEXT,
              }}
            />
          </div>
          <div>
            <label htmlFor={`${ids}-description`} style={fieldLabel}>
              Description
            </label>
            <textarea
              id={`${ids}-description`}
              rows={2}
              value={draft.description}
              disabled={readOnly}
              placeholder="Which part of the project is this tile about?"
              onChange={(event: ChangeEvent<HTMLTextAreaElement>) => update({ description: event.target.value })}
              style={{
                boxSizing: 'border-box',
                width: '100%',
                marginTop: 4,
                padding: '8px 10px',
                border: `2px solid ${FIELD_BORDER}`,
                background: '#FFFFFF',
                font: 'inherit',
                color: TEXT,
                resize: 'vertical',
              }}
            />
            <div style={{ ...hint, marginTop: 2 }}>The classifier uses it to decide which decisions belong here.</div>
          </div>

          <div>
            <div style={fieldLabel}>Biome</div>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
                gap: 6,
                marginTop: 6,
              }}
            >
              {BIOME_OPTIONS.map(([key, name]) => {
                const on = draft.biome === key;
                return (
                  <button
                    key={key}
                    type="button"
                    disabled={readOnly}
                    aria-pressed={on}
                    onClick={() => update({ biome: key })}
                    style={{
                      ...pickStyle(on),
                      minHeight: 52,
                      padding: 4,
                      background: '#FFFFFF',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      gap: 3,
                      font: 'inherit',
                      fontSize: 11,
                      color: TEXT,
                    }}
                  >
                    <svg width="32" height="16" viewBox="0 0 8 4" aria-hidden="true" style={{ shapeRendering: 'crispEdges' }}>
                      {biomeSwatch(BIOMES[key] ?? biome).map((cell) => (
                        <rect key={`${cell.x}-${cell.y}`} x={cell.x} y={cell.y} width={1} height={1} fill={cell.f} />
                      ))}
                    </svg>
                    <span>{name}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
            <div style={{ flex: '1 1 200px' }}>
              <div style={fieldLabel}>Pawns</div>
              <div style={{ display: 'flex', gap: 6, marginTop: 6, flexWrap: 'wrap' }}>
                {SET_OPTIONS.map(([key, name]) => {
                  const on = draft.pawnSet === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      disabled={readOnly}
                      aria-pressed={on}
                      aria-label={name}
                      title={name}
                      onClick={() => update({ pawnSet: key })}
                      style={{
                        ...pickStyle(on),
                        width: 44,
                        height: 44,
                        padding: 0,
                        background: biome.g,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}
                    >
                      <svg width="21" height="21" viewBox="0 0 21 21" aria-hidden="true" style={{ shapeRendering: 'crispEdges' }}>
                        {pawnSpriteCells(key in PAWN_SPRITES ? key : 'edifici', color.fill, color.outline).map((cell) => (
                          <rect key={`${cell.x}-${cell.y}`} x={cell.x} y={cell.y} width={3} height={3} fill={cell.f} />
                        ))}
                      </svg>
                    </button>
                  );
                })}
              </div>
              <div style={{ ...hint, marginTop: 4 }}>{`${setName} · ${colorName}`}</div>
            </div>
            <div style={{ flex: '1 1 160px' }}>
              <div style={fieldLabel}>Pawn colour</div>
              <div style={{ display: 'flex', gap: 6, marginTop: 6, flexWrap: 'wrap' }}>
                {COLOR_OPTIONS.map(([key, name]) => {
                  const on = draft.color === key;
                  const swatch = TILE_PALETTE[key];
                  return (
                    <button
                      key={key}
                      type="button"
                      disabled={readOnly}
                      aria-pressed={on}
                      aria-label={name}
                      title={name}
                      onClick={() => update({ color: key })}
                      style={{
                        ...pickStyle(on),
                        width: 44,
                        height: 44,
                        padding: 0,
                        background: '#FFFFFF',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}
                    >
                      <span
                        style={{
                          width: 22,
                          height: 22,
                          background: swatch.fill,
                          boxShadow: `inset 0 0 0 2px ${key === 'avorio' ? FIELD_BORDER : swatch.fill}`,
                        }}
                      />
                    </button>
                  );
                })}
              </div>
              <div style={{ ...hint, marginTop: 4 }}>Red stays reserved for drift.</div>
            </div>
          </div>

          <div>
            <div style={fieldLabel}>Where to find this part of the project</div>
            <div style={{ ...hint, marginTop: 2 }}>
              These are hints for the classifier: every source in the repository is read anyway.
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 10 }}>
              {SOURCE_GROUPS.map((group) => {
                const items = sourceLabels(draft.sources, group.key);
                const inputId = `${ids}-source-${group.key}`;
                return (
                  <div key={group.key}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600 }}>
                      <span style={{ width: 8, height: 8, background: group.color }} />
                      {group.title}
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
                      {items.map((item) => (
                        <span
                          key={`${item.field}-${item.index}`}
                          className="hm-mono"
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 4,
                            maxWidth: '100%',
                            boxSizing: 'border-box',
                            fontSize: 11,
                            padding: readOnly ? '2px 8px' : '2px 4px 2px 8px',
                            border: `1px solid ${IDLE_BORDER}`,
                            background: '#F6F4EF',
                            color: SOFT_TEXT,
                          }}
                        >
                          {item.label}
                          {readOnly ? null : (
                            <button
                              type="button"
                              aria-label={`Remove ${item.label}`}
                              onClick={() => removeSource(item.field, item.index)}
                              style={{
                                width: 24,
                                height: 24,
                                padding: 0,
                                border: 0,
                                background: 'transparent',
                                cursor: 'pointer',
                                color: HINT,
                                font: 'inherit',
                              }}
                            >
                              ×
                            </button>
                          )}
                        </span>
                      ))}
                      {items.length === 0 ? <span style={{ fontSize: 12, color: '#8A857C' }}>None</span> : null}
                    </div>
                    {readOnly ? null : (
                      <div style={{ display: 'flex', gap: 6, marginTop: 6 }}>
                        {group.key === 'jira' ? (
                          <>
                            <label htmlFor={`${ids}-jira-kind`} style={visuallyHidden}>
                              Jira reference type
                            </label>
                            <select
                              id={`${ids}-jira-kind`}
                              value={jiraKind}
                              onChange={(event) => setJiraKind(event.target.value as JiraKind)}
                              style={{
                                flex: 'none',
                                minHeight: 40,
                                padding: '0 6px',
                                border: `2px solid ${FIELD_BORDER}`,
                                background: '#FFFFFF',
                                font: 'inherit',
                                fontSize: 13,
                                color: TEXT,
                              }}
                            >
                              {JIRA_KINDS.map(([kind, name]) => (
                                <option key={kind} value={kind}>
                                  {name}
                                </option>
                              ))}
                            </select>
                          </>
                        ) : null}
                        <label htmlFor={inputId} style={visuallyHidden}>
                          {group.title}
                        </label>
                        <input
                          id={inputId}
                          type="text"
                          value={inputs[group.key]}
                          placeholder={group.placeholder}
                          onChange={(event) => typeSource(group.key, event.target.value)}
                          onKeyDown={(event) => {
                            if (event.key === 'Enter') {
                              event.preventDefault();
                              addSource(group.key);
                            }
                          }}
                          className="hm-mono"
                          style={{
                            flex: 1,
                            minWidth: 0,
                            minHeight: 40,
                            padding: '0 8px',
                            border: `2px solid ${FIELD_BORDER}`,
                            background: '#FFFFFF',
                            fontSize: 12,
                            color: TEXT,
                          }}
                        />
                        <button
                          type="button"
                          onClick={() => addSource(group.key)}
                          aria-label={`Add to ${group.title}`}
                          style={{
                            flex: 'none',
                            minHeight: 40,
                            minWidth: 44,
                            padding: '0 10px',
                            border: `2px solid ${TEXT}`,
                            background: PANEL_BG,
                            cursor: 'pointer',
                            font: 'inherit',
                            fontSize: 13,
                            fontWeight: 600,
                            color: TEXT,
                          }}
                        >
                          Add
                        </button>
                        <button
                          type="button"
                          onClick={() => browse(group.key)}
                          aria-label={`Browse ${group.title}`}
                          style={{
                            flex: 'none',
                            minHeight: 40,
                            padding: '0 10px',
                            border: `2px solid ${FIELD_BORDER}`,
                            background: '#FFFFFF',
                            cursor: 'pointer',
                            font: 'inherit',
                            fontSize: 13,
                            color: TEXT,
                          }}
                        >
                          Browse
                        </button>
                      </div>
                    )}
                    {!readOnly && menu && menu.group === group.key ? (
                      <SourceMenu
                        title={group.title}
                        menu={menu}
                        onPick={(item) => pick(group.key, item)}
                        onOpenFolder={(path) => browse(group.key, path)}
                        onUseFolder={(path) => {
                          addValue('repo_paths', `${path}/**`);
                          closeMenu();
                        }}
                        onClose={closeMenu}
                        parentOf={parentOf}
                      />
                    ) : null}
                  </div>
                );
              })}
            </div>
          </div>

          {error ? (
            <p role="alert" style={{ margin: 0, color: UI_COLORS.terracottaText, fontSize: 13 }}>
              {error}
            </p>
          ) : null}

          {readOnly ? (
            onDelete ? (
              <button
                type="button"
                onClick={onDelete}
                style={{
                  alignSelf: 'flex-start',
                  minHeight: 44,
                  padding: '0 16px',
                  border: '2px solid #9C3C1E',
                  background: PANEL_BG,
                  color: '#7A2E16',
                  cursor: 'pointer',
                  font: 'inherit',
                  fontWeight: 600,
                }}
              >
                Delete the tile
              </button>
            ) : null
          ) : (
            <>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', paddingTop: 4 }}>
                <button
                  type="button"
                  onClick={submit}
                  disabled={cantSave}
                  style={{
                    minHeight: 44,
                    padding: '0 16px',
                    border: `2px solid ${TEXT}`,
                    background: TEXT,
                    color: PANEL_BG,
                    cursor: cantSave ? 'default' : 'pointer',
                    font: 'inherit',
                    fontWeight: 600,
                    opacity: cantSave ? 0.5 : 1,
                  }}
                >
                  Create the tile
                </button>
                <button
                  type="button"
                  onClick={onClose}
                  style={{
                    minHeight: 44,
                    padding: '0 16px',
                    border: `2px solid ${FIELD_BORDER}`,
                    background: 'transparent',
                    color: TEXT,
                    cursor: 'pointer',
                    font: 'inherit',
                  }}
                >
                  Cancel
                </button>
              </div>
              <div style={hint}>
                From the moment you create it, new decisions can land in this tile. The ones already on the board
                stay where they are, but you can drag them here.
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

type SourceMenuProps = {
  title: string;
  menu: MenuState;
  onPick: (item: SourceItem) => void;
  onOpenFolder: (path: string) => void;
  onUseFolder: (path: string) => void;
  onClose: () => void;
  parentOf: (path: string) => string;
};

const menuButton = {
  display: 'block',
  width: '100%',
  minHeight: 36,
  padding: '6px 10px',
  border: 0,
  borderBottom: `1px solid ${IDLE_BORDER}`,
  background: '#FFFFFF',
  textAlign: 'left',
  cursor: 'pointer',
  font: 'inherit',
  fontSize: 12,
  color: TEXT,
  overflowWrap: 'anywhere',
} as const;

const menuNote = { padding: '8px 10px', fontSize: 12, color: HINT } as const;

function SourceMenu({ title, menu, onPick, onOpenFolder, onUseFolder, onClose, parentOf }: SourceMenuProps) {
  const inFolder = menu.mode === 'browse' && menu.path !== '';
  return (
    <div
      aria-label={`${title}: results`}
      style={{
        marginTop: 4,
        border: `2px solid ${FIELD_BORDER}`,
        background: '#FFFFFF',
        maxHeight: 260,
        overflowY: 'auto',
      }}
    >
      {inFolder ? (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            padding: '6px 10px',
            borderBottom: `1px solid ${IDLE_BORDER}`,
            background: '#F6F4EF',
            fontSize: 12,
          }}
        >
          <button
            type="button"
            onClick={() => onOpenFolder(parentOf(menu.path))}
            style={{ ...menuButton, width: 'auto', minHeight: 28, border: `1px solid ${IDLE_BORDER}` }}
          >
            Back
          </button>
          <span className="hm-mono" style={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>
            {`${menu.path}/`}
          </span>
          <button
            type="button"
            onClick={() => onUseFolder(menu.path)}
            style={{ ...menuButton, width: 'auto', minHeight: 28, border: `1px solid ${TEXT}`, fontWeight: 600 }}
          >
            Use this folder
          </button>
        </div>
      ) : null}
      {menu.status === 'loading' ? <div style={menuNote}>Searching…</div> : null}
      {menu.status === 'error' ? (
        <div role="alert" style={{ ...menuNote, color: UI_COLORS.terracottaText }}>
          {SEARCH_UNAVAILABLE}
        </div>
      ) : null}
      {menu.status === 'unrecognised' ? (
        <div role="alert" style={{ ...menuNote, color: UI_COLORS.terracottaText }}>
          {LINK_NOT_RECOGNISED}
        </div>
      ) : null}
      {menu.status === 'ready' && menu.items.length === 0 ? <div style={menuNote}>No results</div> : null}
      {menu.items.map((item) => (
        <button
          key={`${item.group}-${item.value}`}
          type="button"
          onClick={() => onPick(item)}
          style={menuButton}
        >
          {item.folder ? <span aria-hidden="true">▸ </span> : null}
          <span className={item.group === 'repo_paths' ? 'hm-mono' : undefined}>{item.label}</span>
        </button>
      ))}
      <button
        type="button"
        onClick={onClose}
        style={{ ...menuButton, borderBottom: 0, color: HINT, textAlign: 'center' }}
      >
        Close the list
      </button>
    </div>
  );
}
