import { vi } from 'vitest';

export type Call = { path: string; method?: string; body?: unknown };

export const invokeRemote = vi.fn();

const TILE_DEFS = [
  ['t-arch', 'Architecture', 0, 0],
  ['t-api', 'API & contracts', 1, -1],
  ['t-data', 'Data model', 1, 0],
] as const;

export type FixtureTile = {
  id: string;
  title: string;
  description: string;
  biome: string;
  pawn_set: string;
  color: string;
  q: number;
  r: number;
  sources: Record<string, string[]>;
  deleted_at: string | null;
};

export function makeTiles(): FixtureTile[] {
  return TILE_DEFS.map(([id, title, q, r]) => ({
    id,
    title,
    description: `${title} description`,
    biome: 'montagna',
    pawn_set: 'torri',
    color: 'inchiostro',
    q,
    r,
    sources: {},
    deleted_at: null,
  }));
}

export function makeDecision(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    statement: `Statement ${id}`,
    spec_statement: null,
    tile_id: 't-arch',
    slot: 0,
    ruin_tile_id: null,
    ruin_slot: null,
    state: 'confirmed',
    origin: 'baseline',
    quote: null,
    merged_quotes: [],
    source: null,
    entities: [],
    open_transition_id: null,
    last_transition_id: null,
    pending_state: null,
    pending_tile_id: null,
    needs_reassign: false,
    accepted_at: '2026-01-01T00:00:00Z',
    dismissed_at: null,
    first_contact_at: null,
    ...overrides,
  };
}

export type World = {
  decisions: ReturnType<typeof makeDecision>[];
  history?: unknown;
};

export function install(world: World) {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return {
        status: 200,
        body: {
          status: 'active',
          board_project_key: 'HELM',
          job: null,
          board: {
            id: 'b-1',
            status: 'active',
            is_demo: false,
            jira_project_key: 'HELM',
            repository: null,
            time_zero: '2026-01-01T00:00:00Z',
            last_refresh_at: null,
            budget_exceeded: false,
          },
          tiles: makeTiles(),
          decisions: world.decisions,
          pending_count: 0,
          steps: [],
        },
      };
    }
    const move = call.path.match(/^\/api\/decisions\/([^/]+)\/move$/);
    if (move && method === 'POST') {
      const body = call.body as { tile_id: string | null };
      const found = world.decisions.find((d) => d.id === move[1]);
      if (found) {
        found.tile_id = body.tile_id as never;
        found.slot = (body.tile_id === null ? null : 0) as never;
      }
      return {
        status: 200,
        body: { seq: 99, type: 'decision_moved', occurred_at: '2026-02-01T00:00:00Z', changed_decisions: [], changed_tiles: [] },
      };
    }
    if (call.path.match(/^\/api\/decisions\/[^/]+\/history$/) && method === 'GET') {
      return { status: 200, body: world.history ?? { decision: {}, facts: [], pending: [] } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

export function moveCalls(): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => /^\/api\/decisions\/[^/]+\/move$/.test(c.path) && c.method === 'POST');
}

export function bridgeMock() {
  return {
    invokeRemote: (...args: unknown[]) => invokeRemote(...args),
    view: {
      getContext: vi.fn().mockResolvedValue({
        extension: {
          project: { key: 'HELM' },
          location: 'https://site.atlassian.net/jira/software/projects/HELM/apps/a/e',
        },
      }),
    },
  };
}
