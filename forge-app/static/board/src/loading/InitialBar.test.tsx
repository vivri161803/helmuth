import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import indexHtml from '../../index.html?raw';
import { invokeRemote } from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

const cssFiles = import.meta.glob('/src/**/*.css', { eager: true, query: '?raw', import: 'default' }) as Record<
  string,
  string
>;
const fontFiles = Object.keys(import.meta.glob('/src/fonts/*.woff2'));
const licenses = import.meta.glob('/src/fonts/*.txt', { eager: true, query: '?raw', import: 'default' }) as Record<
  string,
  string
>;
const componentFiles = Object.keys(import.meta.glob('/src/loading/PixelProgress.tsx'));

function rootMarkup(): string {
  const doc = new DOMParser().parseFromString(indexHtml, 'text/html');
  return doc.getElementById('root')!.innerHTML;
}

afterEach(() => {
  cleanup();
});

describe('Barra iniziale in index.html e carattere pixel', () => {
  it('T23-A1 dentro #root c e una barra con role progressbar e nome Loading Helmuth', () => {
    const doc = new DOMParser().parseFromString(indexHtml, 'text/html');
    const bar = doc.querySelector('#root [role="progressbar"]');
    expect(bar).not.toBeNull();
    expect(bar!.getAttribute('aria-label')).toBe('Loading Helmuth');
  });

  it('T23-A1 la barra iniziale e solo HTML e CSS: stile nella pagina e nessuno script dentro #root', () => {
    const doc = new DOMParser().parseFromString(indexHtml, 'text/html');
    expect(doc.querySelector('#root script')).toBeNull();
    expect(doc.querySelectorAll('#root *').length).toBeGreaterThan(3);
    expect(doc.querySelector('style')?.textContent ?? '').not.toBe('');
    const scripts = Array.from(doc.querySelectorAll('script'));
    expect(scripts.filter((s) => !s.getAttribute('src'))).toHaveLength(0);
  });

  it('T23-A1 la barra iniziale sparisce quando l app si monta', () => {
    document.body.innerHTML = '<div id="host"></div>';
    const host = document.getElementById('host')!;
    host.innerHTML = rootMarkup();
    expect(screen.getByRole('progressbar', { name: 'Loading Helmuth' })).toBeTruthy();
    invokeRemote.mockReset();
    invokeRemote.mockImplementation(() => new Promise(() => {}));
    render(<App />, { container: host });
    expect(screen.queryByRole('progressbar', { name: 'Loading Helmuth' })).toBeNull();
  });

  it('T23-A7 esistono il componente unico, il carattere Press Start 2P e la licenza OFL nel pacchetto', () => {
    expect(componentFiles).toHaveLength(1);
    expect(fontFiles).toContain('/src/fonts/PressStart2P-latin.woff2');
    const license = licenses['/src/fonts/PressStart2P-OFL.txt'];
    expect(license).toBeTruthy();
    expect(license).toMatch(/SIL OPEN FONT LICENSE/i);
  });

  it('T23-A7 Press Start 2P e dichiarato con @font-face verso il file locale', () => {
    const css = Object.values(cssFiles).join('\n');
    const block = (css.match(/@font-face\s*{[^}]*}/g) ?? []).find((b) => /Press Start 2P/.test(b));
    expect(block).toBeTruthy();
    expect(block).toMatch(/font-family:\s*["']Press Start 2P["']/);
    expect(block).toMatch(/PressStart2P-latin\.woff2/);
    expect(block).not.toMatch(/url\(\s*["']?(https?:)?\/\//);
  });

  it('T23-A7 nessun riferimento a domini esterni negli stili e in index.html', () => {
    const all = [indexHtml, ...Object.values(cssFiles)].join('\n');
    expect(all).not.toMatch(/url\(\s*["']?(https?:)?\/\//);
    expect(all).not.toMatch(/@import\s+(url\()?["']?(https?:)?\/\//);
    expect(all).not.toMatch(/fonts\.googleapis|fonts\.gstatic/);
  });
});
