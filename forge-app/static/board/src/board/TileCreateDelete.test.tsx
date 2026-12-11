import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote, makeDecision, makeTiles, type Call } from './boardFixture';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

type Tile = ReturnType<typeof makeTiles>[number];
type Decision = ReturnType<typeof makeDecision>;

type World = {
  tiles: Tile[];
  decisions: Decision[];
  steps: Record<string, unknown>[];
  proposals: Record<string, string>;
  createStatus: number;
};

function stepOf(seq: number, type: string, occurred_at: string, tiles: Tile[]) {
  return { seq, type, occurred_at, changed_decisions: [], changed_tiles: tiles };
}

function newWorld(withHistory = false): World {
  const steps = [stepOf(1, 'baseline_confirmed', '2026-01-01T00:00:00Z', makeTiles())];
  const tiles = makeTiles();
  if (withHistory) {
    const created = { ...makeTiles()[0], id: 't-late', title: 'Late', q: 2, r: -2 };
    tiles.push(created);
    steps.push(stepOf(2, 'tile_created', new Date().toISOString(), [created]));
  }
  return {
    tiles,
    decisions: [
      makeDecision('d-1', { tile_id: 't-arch', slot: 0 }),
      makeDecision('d-2', { tile_id: 't-arch', slot: 1 }),
      makeDecision('d-3', { tile_id: 't-api', slot: 0 }),
    ],
    steps,
    proposals: {},
    createStatus: 200,
  };
}

function install(world: World) {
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
          tiles: JSON.parse(JSON.stringify(world.tiles)),
          decisions: JSON.parse(JSON.stringify(world.decisions)),
          pending_count: 0,
          steps: JSON.parse(JSON.stringify(world.steps)),
        },
      };
    }
    if (call.path === '/api/tiles' && method === 'POST') {
      if (world.createStatus !== 200) {
        return {
          status: world.createStatus,
          body: { error: 'position_taken', message: 'This position is already taken', detail: null },
        };
      }
      const body = call.body as Omit<Tile, 'id' | 'deleted_at'>;
      const tile = { ...body, id: 't-new', deleted_at: null } as Tile;
      world.tiles.push(tile);
      world.steps.push(stepOf(world.steps.length + 1, 'tile_created', new Date().toISOString(), [tile]));
      return { status: 200, body: JSON.parse(JSON.stringify(tile)) };
    }
    const del = call.path.match(/^\/api\/tiles\/([^/]+)$/);
    if (del && method === 'DELETE') {
      const gone = world.tiles.find((t) => t.id === del[1]);
      world.tiles = world.tiles.filter((t) => t.id !== del[1]);
      world.decisions.forEach((d) => {
        if (d.tile_id === del[1]) {
          d.tile_id = null as never;
          d.slot = null as never;
          d.needs_reassign = true;
        }
      });
      world.steps.push(
        stepOf(world.steps.length + 1, 'tile_deleted', new Date().toISOString(), gone ? [gone] : []),
      );
      return { status: 200, body: { job_id: 'job-1' } };
    }
    if (call.path === '/api/jobs/job-1' && method === 'GET') {
      world.decisions.forEach((d) => {
        const target = world.proposals[d.id];
        d.needs_reassign = false;
        if (target) {
          d.pending_tile_id = target as never;
          d.pending_state = 'confirmed' as never;
          d.open_transition_id = `tr-${d.id}` as never;
        }
      });
      return {
        status: 200,
        body: {
          id: 'job-1',
          type: 'reassign_tiles',
          status: 'done',
          phase: null,
          progress: 100,
          error: null,
          result: null,
        },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function callsTo(path: string | RegExp, method: string): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter(
      (c) => (c.method ?? 'GET') === method && (typeof path === 'string' ? c.path === path : path.test(c.path)),
    );
}

const createCalls = () => callsTo('/api/tiles', 'POST');
const deleteCalls = () => callsTo(/^\/api\/tiles\/[^/]+$/, 'DELETE');

function tileEl(id: string): HTMLElement {
  const found = Array.from(document.querySelectorAll<HTMLElement>('.hex-tile')).find(
    (el) => el.getAttribute('data-tile-id') === id,
  );
  if (!found) throw new Error(`tile ${id} not rendered`);
  return found;
}

function hoverTile(id: string) {
  const hex = screen.getAllByTestId('tile-hex').find((el) => el.getAttribute('data-tile-id') === id)!;
  fireEvent.mouseEnter(hex);
  fireEvent.mouseOver(hex);
  const title = within(tileEl(id)).getAllByRole('button')[0];
  fireEvent.focus(title);
}

function plusAt(q: number, r: number): HTMLElement {
  const spot = Array.from(document.querySelectorAll<HTMLElement>('.hex-empty')).find(
    (el) => el.getAttribute('data-q') === String(q) && el.getAttribute('data-r') === String(r),
  );
  if (!spot) throw new Error(`no free spot ${q},${r}`);
  return within(spot).getByRole('button', { name: /create a new tile here/i });
}

function deleteButton(title: string) {
  return screen.queryByRole('button', { name: new RegExp(`delete the tile ${title}`, 'i') });
}

function gearButton(title: string) {
  return screen.queryByRole('button', { name: new RegExp(`open the tile panel ${title}`, 'i') });
}

function toggles(dialog: HTMLElement): HTMLElement[] {
  return Array.from(dialog.querySelectorAll<HTMLElement>('button[aria-pressed]'));
}

async function renderBoard(world: World) {
  install(world);
  render(<App />);
  await screen.findAllByTestId('tile-hex');
}

async function openEditor() {
  fireEvent.click(plusAt(2, -2));
  return screen.findByRole('dialog');
}

describe('Creare e cancellare tile (T16)', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T16-A1 il plus apre l editor con titolo, descrizione, bioma, set, colore e anteprima', async () => {
    await renderBoard(newWorld());
    const dialog = await openEditor();
    expect(within(dialog).getByLabelText(/^title$/i)).toBeDefined();
    expect(within(dialog).getByLabelText(/^description$/i)).toBeDefined();
    expect(toggles(dialog).length).toBe(8 + 5 + 5);
    expect(within(dialog).getByRole('img', { name: /preview/i })).toBeDefined();
    expect(within(dialog).getByRole('button', { name: 'Create the tile' })).toBeDefined();
    expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeDefined();
  });

  it('T16-A1 finché titolo o descrizione sono vuoti Create the tile resta disabilitato', async () => {
    await renderBoard(newWorld());
    const dialog = await openEditor();
    const create = within(dialog).getByRole('button', { name: 'Create the tile' }) as HTMLButtonElement;
    expect(create.disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: 'Payments' } });
    expect(create.disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText(/^description$/i), { target: { value: '   ' } });
    expect(create.disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText(/^description$/i), { target: { value: 'Gateway and fraud checks' } });
    expect(create.disabled).toBe(false);
    fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: '' } });
    expect(create.disabled).toBe(true);
    expect(createCalls()).toHaveLength(0);
  });

  it('T16-A1 Create the tile invia titolo, descrizione, bioma, set, colore e il punto del plus', async () => {
    await renderBoard(newWorld());
    const dialog = await openEditor();
    fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: 'Payments' } });
    fireEvent.change(within(dialog).getByLabelText(/^description$/i), {
      target: { value: 'Gateway and fraud checks' },
    });
    const options = toggles(dialog);
    fireEvent.click(options[6]);
    fireEvent.click(options[8 + 3]);
    fireEvent.click(options[8 + 5 + 1]);
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create the tile' }));
    await waitFor(() => expect(createCalls()).toHaveLength(1));
    expect(createCalls()[0].body).toEqual({
      title: 'Payments',
      description: 'Gateway and fraud checks',
      biome: 'mare',
      pawn_set: 'barche',
      color: 'avorio',
      q: 2,
      r: -2,
      sources: expect.any(Object),
    });
  });

  it('T16-A1 la tile compare in quel punto con titolo, bioma, set e colore scelti', async () => {
    await renderBoard(newWorld());
    const dialog = await openEditor();
    fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: 'Payments' } });
    fireEvent.change(within(dialog).getByLabelText(/^description$/i), {
      target: { value: 'Gateway and fraud checks' },
    });
    const options = toggles(dialog);
    fireEvent.click(options[6]);
    fireEvent.click(options[8 + 3]);
    fireEvent.click(options[8 + 5 + 1]);
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create the tile' }));
    await waitFor(() => expect(tileEl('t-new')).toBeDefined());
    const el = tileEl('t-new');
    expect(el.getAttribute('data-q')).toBe('2');
    expect(el.getAttribute('data-r')).toBe('-2');
    expect(within(el).getByRole('button', { name: /^Payments:/ })).toBeDefined();
    expect(document.querySelectorAll('.hex-tile')).toHaveLength(4);
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Create the tile' })).toBeNull());
  });

  it('T16-A1 Cancel chiude l editor senza creare nulla', async () => {
    await renderBoard(newWorld());
    const dialog = await openEditor();
    fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: 'Payments' } });
    fireEvent.change(within(dialog).getByLabelText(/^description$/i), { target: { value: 'Gateway' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(createCalls()).toHaveLength(0);
    expect(document.querySelectorAll('.hex-tile')).toHaveLength(3);
  });

  it('T16-A2 la X apre il riquadro con il numero di pedine che passano in Other, senza cancellare', async () => {
    await renderBoard(newWorld());
    hoverTile('t-arch');
    fireEvent.click(deleteButton('Architecture')!);
    expect(screen.getByText(/2 pawns/i)).toBeDefined();
    expect(screen.getByRole('button', { name: /^delete$/i })).toBeDefined();
    expect(screen.getByRole('button', { name: /^cancel$/i })).toBeDefined();
    expect(deleteCalls()).toHaveLength(0);
  });

  it('T16-A2 Cancel nel riquadro non cambia nulla', async () => {
    await renderBoard(newWorld());
    hoverTile('t-arch');
    fireEvent.click(deleteButton('Architecture')!);
    fireEvent.click(screen.getByRole('button', { name: /^cancel$/i }));
    await waitFor(() => expect(screen.queryByRole('button', { name: /^delete$/i })).toBeNull());
    expect(deleteCalls()).toHaveLength(0);
    expect(tileEl('t-arch')).toBeDefined();
    expect(within(tileEl('t-arch')).getAllByTestId('pawn')).toHaveLength(2);
    expect(within(screen.getByTestId('bench')).queryAllByTestId('pawn')).toHaveLength(0);
  });

  it('T16-A2 Delete chiama DELETE sulla tile e le pedine passano in Other', async () => {
    const world = newWorld();
    await renderBoard(world);
    hoverTile('t-arch');
    fireEvent.click(deleteButton('Architecture')!);
    fireEvent.click(screen.getByRole('button', { name: /^delete$/i }));
    await waitFor(() => expect(deleteCalls()).toHaveLength(1));
    expect(deleteCalls()[0].path).toBe('/api/tiles/t-arch');
    await waitFor(() =>
      expect(document.querySelector('.hex-tile[data-tile-id="t-arch"]')).toBeNull(),
    );
    const bench = screen.getByTestId('bench');
    await waitFor(() =>
      expect(
        within(bench)
          .getAllByTestId('pawn')
          .map((p) => p.getAttribute('data-decision-id'))
          .sort(),
      ).toEqual(['d-1', 'd-2']),
    );
  });

  it('T16-A2 dopo il job di riassegnazione la pedina mostra la tile proposta e le altre restano in Other', async () => {
    const world = newWorld();
    world.proposals = { 'd-1': 't-data' };
    await renderBoard(world);
    hoverTile('t-arch');
    fireEvent.click(deleteButton('Architecture')!);
    fireEvent.click(screen.getByRole('button', { name: /^delete$/i }));
    const bench = screen.getByTestId('bench');
    await waitFor(
      () => {
        const proposed = within(bench)
          .getAllByTestId('pawn')
          .find((p) => p.getAttribute('data-decision-id') === 'd-1')!;
        expect(proposed.textContent).toContain('Data model');
        expect(proposed.getAttribute('data-provisional')).toBe('true');
      },
      { timeout: 6000 },
    );
    const other = within(bench)
      .getAllByTestId('pawn')
      .find((p) => p.getAttribute('data-decision-id') === 'd-2')!;
    expect(other.getAttribute('data-provisional')).toBe('false');
    expect(other.textContent).not.toContain('Data model');
    expect(other.textContent).not.toContain('API & contracts');
    expect(document.querySelectorAll('.hex-tile')).toHaveLength(2);
  });

  it('T16-A3 la rotellina apre a destra la scheda in sola lettura con la spiegazione', async () => {
    await renderBoard(newWorld());
    hoverTile('t-api');
    fireEvent.click(gearButton('API & contracts')!);
    const dialog = await screen.findByRole('dialog');
    expect((within(dialog).getByLabelText(/^title$/i) as HTMLInputElement).value).toBe('API & contracts');
    expect((within(dialog).getByLabelText(/^title$/i) as HTMLInputElement).disabled).toBe(true);
    expect((within(dialog).getByLabelText(/^description$/i) as HTMLTextAreaElement).disabled).toBe(true);
    expect(toggles(dialog).every((b) => (b as HTMLButtonElement).disabled)).toBe(true);
    expect(within(dialog).queryByRole('button', { name: 'Create the tile' })).toBeNull();
    expect(
      within(dialog).getByText(/not (be )?(edited|modified|changed)|can(no|')t be (edited|modified|changed)/i),
    ).toBeDefined();
    expect(createCalls()).toHaveLength(0);
  });

  it('T16-A3 la scheda ha il pulsante per cancellare la tile che porta al riquadro di conferma', async () => {
    await renderBoard(newWorld());
    hoverTile('t-api');
    fireEvent.click(gearButton('API & contracts')!);
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(within(dialog).getByRole('button', { name: /delete (the )?tile/i }));
    expect(await screen.findByText(/1 pawn/i)).toBeDefined();
    fireEvent.click(screen.getByRole('button', { name: /^delete$/i }));
    await waitFor(() => expect(deleteCalls()).toHaveLength(1));
    expect(deleteCalls()[0].path).toBe('/api/tiles/t-api');
  });

  it('T16-A4 se il backend rifiuta la creazione l editor mostra il messaggio e la tile non compare', async () => {
    const world = newWorld();
    world.createStatus = 409;
    await renderBoard(world);
    const dialog = await openEditor();
    fireEvent.change(within(dialog).getByLabelText(/^title$/i), { target: { value: 'Payments' } });
    fireEvent.change(within(dialog).getByLabelText(/^description$/i), { target: { value: 'Gateway' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create the tile' }));
    await waitFor(() => expect(createCalls()).toHaveLength(1));
    expect(await screen.findByText(/already taken/i)).toBeDefined();
    expect(document.querySelectorAll('.hex-tile')).toHaveLength(3);
  });

  it('T16-A4 sulla timeline al passato plus, X e rotellina non sono disponibili', async () => {
    const world = newWorld(true);
    await renderBoard(world);
    hoverTile('t-arch');
    expect(deleteButton('Architecture')).not.toBeNull();
    expect(gearButton('Architecture')).not.toBeNull();
    fireEvent.change(screen.getByRole('slider'), { target: { value: '0' } });
    await waitFor(() => expect(document.querySelectorAll('.hex-tile')).toHaveLength(3));
    hoverTile('t-arch');
    expect(screen.queryAllByRole('button', { name: /create a new tile here/i })).toHaveLength(0);
    expect(deleteButton('Architecture')).toBeNull();
    expect(gearButton('Architecture')).toBeNull();
    expect(createCalls()).toHaveLength(0);
    expect(deleteCalls()).toHaveLength(0);
  });

  it('T16-A4 sulla board di oggi il plus è disponibile su ogni spazio libero', async () => {
    await renderBoard(newWorld());
    expect(screen.getAllByRole('button', { name: /create a new tile here/i }).length).toBeGreaterThan(0);
  });
});
