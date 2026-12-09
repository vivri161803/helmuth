import { useEffect, useState } from 'react';
import { invokeRemote, requestTeamworkGraph, view } from '@forge/bridge';

type Line = { name: string; value: unknown };

async function timed(name: string, run: () => Promise<unknown>): Promise<Line> {
  const start = Date.now();
  try {
    const value = await run();
    return { name, value: { ok: true, ms: Date.now() - start, value } };
  } catch (error) {
    return { name, value: { ok: false, ms: Date.now() - start, error: String(error) } };
  }
}

async function runProbes(onLine: (line: Line) => void): Promise<Line[]> {
  const lines: Line[] = [];
  const push = (line: Line) => {
    lines.push(line);
    onLine(line);
  };
  push(
    await timed('context', async () => {
      const context = await view.getContext();
      return { extension: context.extension, moduleKey: context.moduleKey };
    }),
  );
  push(await timed('backend', () => invokeRemote({ path: '/probe/run', method: 'POST', body: {} })));
  push(await timed('twg_echo', () => requestTeamworkGraph('query { echo(myString: "Hello World!") }')));
  for (const seconds of [10, 20, 24, 27]) {
    push(
      await timed(`sleep_${seconds}`, () =>
        invokeRemote({ path: `/probe/sleep?seconds=${seconds}`, method: 'GET' }),
      ),
    );
  }
  await invokeRemote({ path: '/probe/log', method: 'POST', body: { lines } });
  return lines;
}

export function Probe() {
  const [lines, setLines] = useState<Line[]>([]);
  const [done, setDone] = useState(false);

  useEffect(() => {
    let active = true;
    runProbes((line) => {
      if (active) setLines((current) => [...current, line]);
    }).finally(() => {
      if (active) setDone(true);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div>
      <p>Helmuth day-1 probes: {done ? 'done' : 'running…'}</p>
      <pre style={{ whiteSpace: 'pre-wrap', fontSize: 12 }}>
        {lines.map((line) => `${line.name}: ${JSON.stringify(line.value, null, 1)}`).join('\n')}
      </pre>
    </div>
  );
}
