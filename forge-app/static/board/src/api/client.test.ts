import { afterEach, describe, expect, it, vi } from 'vitest';

const invokeRemote = vi.fn();

vi.mock('@forge/bridge', () => ({
  invokeRemote: (...args: unknown[]) => invokeRemote(...args),
}));

import { ApiError, startExtraction } from './client';

describe('request when the backend is asleep', () => {
  afterEach(() => {
    invokeRemote.mockReset();
  });

  it('wakes the backend and repeats a call that got no answer', async () => {
    invokeRemote
      .mockRejectedValueOnce(new Error('timeout'))
      .mockResolvedValueOnce({ status: 200, body: { status: 'ok' } })
      .mockResolvedValueOnce({ status: 200, body: { job_id: 'job-1' } });

    await expect(startExtraction()).resolves.toEqual({ job_id: 'job-1' });

    const paths = invokeRemote.mock.calls.map((call) => (call[0] as { path: string }).path);
    expect(paths).toEqual(['/api/baseline/extract', '/health', '/api/baseline/extract']);
  });

  it('does not repeat a call that got an error answer', async () => {
    invokeRemote.mockResolvedValueOnce({
      status: 409,
      body: { error: 'invalid_state', message: 'Already confirmed', detail: null },
    });

    await expect(startExtraction()).rejects.toBeInstanceOf(ApiError);
    expect(invokeRemote).toHaveBeenCalledTimes(1);
  });

  it('gives up after one repeat', async () => {
    invokeRemote.mockRejectedValue(new Error('down'));

    await expect(startExtraction()).rejects.toThrow('down');
    expect(invokeRemote).toHaveBeenCalledTimes(3);
  });
});
