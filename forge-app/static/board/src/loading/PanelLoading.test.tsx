import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote, install, makeDecision, type Call } from '../board/boardFixture';
import { deferred, setReducedMotion } from './loadingHelpers';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

describe('Barra nel pannello della pedina', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
    setReducedMotion(false);
  });
  afterEach(() => {
    cleanup();
  });

  it('T23-A2 il pannello mostra la barra Reading the history mentre attende la storia', async () => {
    install({ decisions: [makeDecision('d-1')] });
    const base = invokeRemote.getMockImplementation()!;
    const history = deferred<{ status: number; body: unknown }>();
    invokeRemote.mockImplementation(async (call: Call) =>
      /^\/api\/decisions\/[^/]+\/history$/.test(call.path) ? history.promise : base(call),
    );
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.click(screen.getAllByTestId('pawn')[0]);
    const bar = await screen.findByRole('progressbar', { name: 'Reading the history' });
    expect(bar.hasAttribute('aria-valuenow')).toBe(false);
  });
});
