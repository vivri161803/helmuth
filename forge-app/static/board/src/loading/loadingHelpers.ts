import { vi } from 'vitest';
import { invokeRemote, install, type Call, type World } from '../board/boardFixture';

export function setReducedMotion(reduced: boolean) {
  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    writable: true,
    value: (query: string) => ({
      matches: reduced && query.includes('prefers-reduced-motion'),
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
      onchange: null,
    }),
  });
}

export function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

export function installWithHealth(health: Promise<{ status: number; body: unknown }> | null) {
  install({ decisions: [] } as World);
  const base = invokeRemote.getMockImplementation()!;
  invokeRemote.mockImplementation(async (call: Call) => {
    if (call.path === '/health' && health) return health;
    return base(call);
  });
}

export function installJob(progress: number | null) {
  invokeRemote.mockImplementation(async (call: Call) => {
    if (call.path === '/api/jobs/job-1') {
      return {
        status: 200,
        body: {
          id: 'job-1',
          type: 'replay',
          status: 'running',
          phase: null,
          ...(progress === null ? {} : { progress }),
          error: null,
          result: null,
        },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}
