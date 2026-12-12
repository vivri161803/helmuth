import { describe, expect, it, vi } from 'vitest';
import { makeDecision } from '../board/boardFixture';
import type { Decision } from '../api/client';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { realignActions } from './RealignPreview';

function supersededFromConfluence(): Decision {
  return makeDecision('d1', {
    state: 'superseded',
    open_transition_id: null,
    last_transition_id: 'tr-1',
    accepted_at: null,
    source: { kind: 'confluence', ref: '7001', version: 1 },
  }) as unknown as Decision;
}

describe('realignActions', () => {
  it('T13-A3 offers Update the spec for a Confluence decision when the spec is writable', () => {
    expect(realignActions(supersededFromConfluence(), true)).toContain('update_spec');
  });

  it('T13-A3 hides Update the spec when Confluence is read-only', () => {
    const actions = realignActions(supersededFromConfluence(), false);
    expect(actions).not.toContain('update_spec');
    expect(actions).toEqual(['open_ticket', 'accept']);
  });
});

