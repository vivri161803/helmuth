import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { view } from '@forge/bridge';
import { invokeRemote } from '../board/boardFixture';
import { deferred, installWithHealth, setReducedMotion } from './loadingHelpers';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

const CONTEXT = {
  extension: { project: { key: 'HELM' }, location: 'https://site.atlassian.net/jira/software/projects/HELM/apps/a/e' },
};

function filled() {
  return screen.getAllByTestId('progress-block').filter((b) => b.getAttribute('data-filled') === 'true').length;
}

async function flush() {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });
}

describe('Barra di caricamento all apertura della board', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
    setReducedMotion(false);
    vi.useFakeTimers();
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it('T23-A2 mostra in ordine le tre fasi con etichetta e contatore, senza percentuale', async () => {
    const context = deferred<unknown>();
    const health = deferred<{ status: number; body: unknown }>();
    const board = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    const base = invokeRemote.getMockImplementation()!;
    invokeRemote.mockImplementation(async (call: { path: string }) =>
      call.path.startsWith('/api/board') ? board.promise : base(call),
    );
    vi.mocked(view.getContext).mockReturnValue(context.promise as never);
    render(<App />);
    await flush();

    let bar = screen.getByRole('progressbar', { name: 'Connecting to Jira' });
    expect(screen.getByText('1/3')).toBeTruthy();
    expect(bar.hasAttribute('aria-valuenow')).toBe(false);
    expect(filled()).toBe(4);
    expect(document.body.textContent).not.toMatch(/\d\s*%/);

    await act(async () => {
      context.resolve(CONTEXT);
    });
    await flush();
    bar = screen.getByRole('progressbar', { name: 'Reaching the backend' });
    expect(screen.getByText('2/3')).toBeTruthy();
    expect(bar.hasAttribute('aria-valuenow')).toBe(false);
    expect(filled()).toBe(8);
    expect(document.body.textContent).not.toMatch(/\d\s*%/);

    await act(async () => {
      health.resolve({ status: 200, body: {} });
    });
    await flush();
    expect(screen.getByRole('progressbar', { name: 'Reading the board' })).toBeTruthy();
    expect(screen.getByText('3/3')).toBeTruthy();
    expect(filled()).toBe(12);
  });

  it('T23-A2 un errore di health non ferma il caricamento e passa alla terza fase', async () => {
    const board = deferred<{ status: number; body: unknown }>();
    installWithHealth(null);
    const base = invokeRemote.getMockImplementation()!;
    invokeRemote.mockImplementation(async (call: { path: string }) => {
      if (call.path === '/health') throw new Error('down');
      if (call.path.startsWith('/api/board')) return board.promise;
      return base(call);
    });
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    expect(screen.getByRole('progressbar', { name: 'Reading the board' })).toBeTruthy();
    expect(screen.getByText('3/3')).toBeTruthy();
  });

  it('T23-A3 dopo 2 secondi nella fase Reaching the backend l etichetta diventa Still waking the backend', async () => {
    const health = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    expect(screen.getByRole('progressbar', { name: 'Reaching the backend' })).toBeTruthy();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1900);
    });
    expect(screen.getByRole('progressbar', { name: 'Reaching the backend' })).toBeTruthy();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(200);
    });
    expect(screen.getByRole('progressbar', { name: 'Still waking the backend…' })).toBeTruthy();
    expect(screen.queryByRole('progressbar', { name: 'Reaching the backend' })).toBeNull();
    expect(screen.getByText('2/3')).toBeTruthy();
  });

  it('T23-A3 se la risposta arriva prima di 2 secondi l etichetta non cambia', async () => {
    const health = deferred<{ status: number; body: unknown }>();
    const board = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    const base = invokeRemote.getMockImplementation()!;
    invokeRemote.mockImplementation(async (call: { path: string }) =>
      call.path.startsWith('/api/board') ? board.promise : base(call),
    );
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    await act(async () => {
      health.resolve({ status: 200, body: {} });
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(screen.queryByRole('progressbar', { name: 'Still waking the backend…' })).toBeNull();
    expect(screen.getByRole('progressbar', { name: 'Reading the board' })).toBeTruthy();
  });

  it('T23-A5 la pedina sta sopra l ultimo blocco pieno della fase corrente', async () => {
    const health = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    expect(screen.getByTestId('progress-pawn').getAttribute('data-block')).toBe('7');
  });

  it('T23-A5 con movimento ridotto la barra lo dichiara e la pedina non ha transizione', async () => {
    setReducedMotion(true);
    const health = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    const bar = screen.getByRole('progressbar');
    expect(bar.getAttribute('data-motion')).toBe('reduced');
    const transition = screen.getByTestId('progress-pawn').style.transition;
    expect(transition === '' || transition === 'none').toBe(true);
  });

  it('T23-A5 con movimento normale la barra dichiara data-motion full', async () => {
    const health = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    expect(screen.getByRole('progressbar').getAttribute('data-motion')).toBe('full');
  });

  it('T23-A5 i blocchi sono pieni o vuoti e non usano transizioni', async () => {
    const health = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    const blocks = screen.getAllByTestId('progress-block');
    expect(blocks).toHaveLength(12);
    for (const block of blocks) {
      expect(['true', 'false']).toContain(block.getAttribute('data-filled'));
      expect(block.style.transition === '' || block.style.transition === 'none').toBe(true);
    }
  });

  it('T23-A6 la barra ha role progressbar, nome accessibile della fase e nessun aria-valuenow', async () => {
    const health = deferred<{ status: number; body: unknown }>();
    installWithHealth(health.promise);
    vi.mocked(view.getContext).mockResolvedValue(CONTEXT as never);
    render(<App />);
    await flush();
    const bar = screen.getByRole('progressbar', { name: 'Reaching the backend' });
    expect(bar.getAttribute('aria-label')).toBe('Reaching the backend');
    expect(bar.hasAttribute('aria-valuenow')).toBe(false);
  });
});
