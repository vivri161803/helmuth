import { useEffect, useState } from 'react';
import { ApiError, getHealth, type HealthResponse } from './api/client';
import { Probe } from './Probe';

type HealthState =
  | { kind: 'loading' }
  | { kind: 'ok'; health: HealthResponse }
  | { kind: 'error'; message: string };

export function App() {
  const [state, setState] = useState<HealthState>({ kind: 'loading' });

  useEffect(() => {
    let active = true;
    getHealth()
      .then((health) => {
        if (active) setState({ kind: 'ok', health });
      })
      .catch((error: unknown) => {
        if (!active) return;
        const message = error instanceof ApiError ? `${error.status} ${error.error}` : String(error);
        setState({ kind: 'error', message });
      });
    return () => {
      active = false;
    };
  }, []);

  if (state.kind === 'loading') return <p>Helmuth: contacting the backend…</p>;
  if (state.kind === 'error') return <p>Helmuth backend error: {state.message}</p>;
  return (
    <div>
      <p>
        Helmuth backend: {state.health.status}, invocation token {state.health.fit}
      </p>
      <Probe />
    </div>
  );
}
