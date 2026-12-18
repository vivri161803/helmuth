import { useState, type FormEvent } from 'react';
import type { SuggestedPage, TileSpec } from '../api/client';
import { TileEditor, type SourceSearch } from './TileEditor';
import { SourceLink } from '../panel/SourceLink';
import { DocumentsGuide, TilesGuide } from './WizardGuide';

const GRID_RADIUS = 12;
const PAGE_ID = /(?:\/pages\/|[?&]pageId=)(\d+)/;
const PAGE_TITLE = /\/pages\/\d+\/([^/?#]+)/;

export type SpecDocument = { kind: 'confluence' | 'repo_file'; ref: string };

export type ManualPage = { id: string; label: string };

export type DocumentChoices = {
  suggested: SuggestedPage[];
  chosen: string[];
  pages: ManualPage[];
  paths: string[];
};

function hexDistance(q: number, r: number): number {
  return (Math.abs(q) + Math.abs(r) + Math.abs(q + r)) / 2;
}

export function freePosition(tiles: readonly TileSpec[]): { q: number; r: number } | null {
  const taken = new Set(tiles.map((tile) => `${tile.q},${tile.r}`));
  const free: { q: number; r: number; distance: number }[] = [];
  for (let q = -GRID_RADIUS; q <= GRID_RADIUS; q += 1) {
    for (let r = -GRID_RADIUS; r <= GRID_RADIUS; r += 1) {
      const distance = hexDistance(q, r);
      if (distance <= GRID_RADIUS && !taken.has(`${q},${r}`)) free.push({ q, r, distance });
    }
  }
  free.sort((a, b) => a.distance - b.distance || a.r - b.r || a.q - b.q);
  return free[0] ? { q: free[0].q, r: free[0].r } : null;
}

export function specDocuments(choices: DocumentChoices): SpecDocument[] {
  const documents: SpecDocument[] = [];
  const seen = new Set<string>();
  const add = (document: SpecDocument) => {
    const key = `${document.kind}:${document.ref}`;
    if (seen.has(key)) return;
    seen.add(key);
    documents.push(document);
  };
  for (const page of choices.suggested) {
    if (choices.chosen.includes(page.id)) add({ kind: 'confluence', ref: page.id });
  }
  for (const page of choices.pages) add({ kind: 'confluence', ref: page.id });
  for (const path of choices.paths) add({ kind: 'repo_file', ref: path });
  return documents;
}

function readableSlug(slug: string): string {
  const spaced = slug.replace(/\+/g, ' ');
  try {
    return decodeURIComponent(spaced);
  } catch {
    return spaced;
  }
}

function manualPage(url: string): ManualPage | null {
  const id = url.match(PAGE_ID)?.[1];
  if (!id) return null;
  const slug = url.match(PAGE_TITLE)?.[1];
  const title = slug ? readableSlug(slug) : null;
  return { id, label: title ? `${title} (page ${id})` : `Page ${id}` };
}

const listStyle = { margin: '12px 0', padding: 0, listStyle: 'none' } as const;
const rowStyle = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: 12,
  padding: '10px 0',
  borderTop: '1px solid var(--hm-line)',
} as const;
const mutedStyle = { margin: '2px 0 0', fontSize: 12, color: 'var(--hm-muted)' } as const;

type TileStepProps = {
  tiles: TileSpec[];
  onChange: (tiles: TileSpec[]) => void;
  onBack: () => void;
  onNext: () => void;
  search?: SourceSearch;
};

export function TileStep({ tiles, onChange, onBack, onNext, search }: TileStepProps) {
  const [adding, setAdding] = useState<{ q: number; r: number } | null>(null);
  const position = freePosition(tiles);

  return (
    <section aria-label="Tiles">
      <h2>Tiles</h2>
      <p>
        Each tile is a part of the project. Keep the proposed tiles, remove the ones you do not need
        or add your own. Sources are hints: every specification document is read anyway.
      </p>
      <TilesGuide />
      <ul style={listStyle}>
        {tiles.map((tile) => (
          <li key={`${tile.q},${tile.r}`} style={rowStyle}>
            <div style={{ minWidth: 0 }}>
              <strong>{tile.title}</strong>
              <p style={mutedStyle}>{tile.description}</p>
            </div>
            <button
              type="button"
              aria-label={`Remove ${tile.title}`}
              onClick={() => onChange(tiles.filter((other) => other !== tile))}
            >
              Remove
            </button>
          </li>
        ))}
      </ul>
      {adding ? (
        <TileEditor
          mode="new"
          q={adding.q}
          r={adding.r}
          onCreate={(spec) => {
            onChange([...tiles, spec]);
            setAdding(null);
          }}
          onClose={() => setAdding(null)}
          search={search}
        />
      ) : (
        <div className="draft-controls">
          <button type="button" onClick={() => setAdding(position)} disabled={!position}>
            Add a tile
          </button>
        </div>
      )}
      {tiles.length === 0 ? <p>Keep or add at least one tile to continue.</p> : null}
      <div className="draft-controls">
        <button type="button" onClick={onBack}>
          Back
        </button>
        <button type="button" onClick={onNext} disabled={tiles.length === 0 || adding !== null}>
          Next: specification documents
        </button>
      </div>
    </section>
  );
}

type DocumentStepProps = {
  loading: boolean;
  choices: DocumentChoices;
  busy: boolean;
  onChange: (choices: DocumentChoices) => void;
  onBack: () => void;
  onCreate: () => void;
};

export function DocumentStep({
  loading,
  choices,
  busy,
  onChange,
  onBack,
  onCreate,
}: DocumentStepProps) {
  const [pageUrl, setPageUrl] = useState('');
  const [path, setPath] = useState('');
  const [pageError, setPageError] = useState<string | null>(null);

  function toggle(id: string, checked: boolean) {
    const chosen = checked
      ? [...choices.chosen.filter((other) => other !== id), id]
      : choices.chosen.filter((other) => other !== id);
    onChange({ ...choices, chosen });
  }

  function addPage(event: FormEvent) {
    event.preventDefault();
    const page = manualPage(pageUrl.trim());
    if (!page) {
      setPageError('This is not a link to a Confluence page.');
      return;
    }
    setPageError(null);
    setPageUrl('');
    if (choices.pages.some((other) => other.id === page.id)) return;
    onChange({ ...choices, pages: [...choices.pages, page] });
  }

  function addPath(event: FormEvent) {
    event.preventDefault();
    const value = path.trim().replace(/^\/+/, '');
    if (!value) return;
    setPath('');
    if (choices.paths.includes(value)) return;
    onChange({ ...choices, paths: [...choices.paths, value] });
  }

  return (
    <section aria-label="Specification documents">
      <h2>Specification documents</h2>
      <p>
        Helmuth extracts the baseline decisions from these documents. The pages below are linked to
        the epics of this project in the Teamwork Graph.
      </p>
      <DocumentsGuide />
      {loading ? <p>Looking for linked pages…</p> : null}
      {!loading && choices.suggested.length === 0 ? (
        <p>No linked pages found. Add pages or repository files below.</p>
      ) : null}
      {choices.suggested.length > 0 ? (
        <ul style={listStyle}>
          {choices.suggested.map((page) => (
            <li key={page.id} style={rowStyle}>
              <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <input
                  type="checkbox"
                  checked={choices.chosen.includes(page.id)}
                  onChange={(event) => toggle(page.id, event.target.checked)}
                />
                {page.title}
              </label>
              <SourceLink url={page.url} className="setup-open-link">
                Open
              </SourceLink>
            </li>
          ))}
        </ul>
      ) : null}
      <form onSubmit={addPage} className="draft-controls">
        <label>
          Confluence page URL{' '}
          <input
            type="url"
            value={pageUrl}
            onChange={(event) => setPageUrl(event.target.value)}
            placeholder="https://your-site.atlassian.net/wiki/spaces/…/pages/…"
          />
        </label>
        <button type="submit">Add page</button>
      </form>
      {pageError ? <p role="alert">{pageError}</p> : null}
      <form onSubmit={addPath} className="draft-controls">
        <label>
          Repository path{' '}
          <input
            type="text"
            value={path}
            onChange={(event) => setPath(event.target.value)}
            placeholder="docs/architecture.md"
          />
        </label>
        <button type="submit">Add path</button>
      </form>
      {choices.pages.length + choices.paths.length > 0 ? (
        <ul style={listStyle}>
          {choices.pages.map((page) => (
            <li key={`page-${page.id}`} style={rowStyle}>
              <span>{page.label}</span>
              <button
                type="button"
                aria-label={`Remove ${page.label}`}
                onClick={() =>
                  onChange({ ...choices, pages: choices.pages.filter((other) => other !== page) })
                }
              >
                Remove
              </button>
            </li>
          ))}
          {choices.paths.map((entry) => (
            <li key={`path-${entry}`} style={rowStyle}>
              <span className="hm-mono">{entry}</span>
              <button
                type="button"
                aria-label={`Remove ${entry}`}
                onClick={() =>
                  onChange({ ...choices, paths: choices.paths.filter((other) => other !== entry) })
                }
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      <div className="draft-controls">
        <button type="button" onClick={onBack} disabled={busy}>
          Back
        </button>
        <button type="button" onClick={onCreate} disabled={busy}>
          Create board
        </button>
      </div>
    </section>
  );
}
