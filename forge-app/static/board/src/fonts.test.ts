import { describe, expect, it } from 'vitest';
import indexHtml from '../index.html?raw';
import mainSource from './main.tsx?raw';

const cssFiles = import.meta.glob('/src/**/*.css', {
  eager: true,
  query: '?raw',
  import: 'default',
}) as Record<string, string>;
const fontFiles = Object.keys(
  import.meta.glob(['/src/**/*.{woff2,woff}', '/public/**/*.{woff2,woff}', '/fonts/**/*.{woff2,woff}']),
);

const allCss = [indexHtml, ...Object.values(cssFiles)].join('\n');

function dirname(path: string): string {
  return path.slice(0, path.lastIndexOf('/'));
}

function resolveUrl(from: string, url: string): string {
  if (url.startsWith('/')) return url.startsWith('/public/') ? url : `/public${url}`;
  const parts = dirname(from).split('/');
  for (const segment of url.split('/')) {
    if (segment === '..') parts.pop();
    else if (segment !== '.') parts.push(segment);
  }
  return parts.join('/');
}

function fontFaceBlocks(css: string): string[] {
  return css.match(/@font-face\s*{[^}]*}/g) ?? [];
}

describe('Fonts in the app package', () => {
  it('T22-A5 the board loads a stylesheet from the package', () => {
    const linked = /<link[^>]+rel=["']stylesheet["'][^>]*href=["']\.?\.?\/?[^"']+\.css["']/.test(indexHtml);
    const imported = /import\s+['"][^'"]+\.css['"]/.test(mainSource);
    expect(Object.keys(cssFiles).length).toBeGreaterThan(0);
    expect(linked || imported).toBe(true);
  });

  it('T22-A5 the Inter and JetBrains Mono fonts are declared with @font-face', () => {
    const blocks = fontFaceBlocks(allCss).join('\n');
    expect(blocks).toMatch(/font-family:\s*["']?Inter["']?\s*;/);
    expect(blocks).toMatch(/font-family:\s*["']?JetBrains Mono["']?\s*;/);
  });

  it('T22-A5 every @font-face points to a local file in the package', () => {
    const entries: [string, string][] = [];
    for (const [path, css] of Object.entries(cssFiles)) {
      for (const block of fontFaceBlocks(css)) {
        for (const match of block.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/g)) {
          entries.push([path, match[1]]);
        }
      }
    }
    expect(entries.length).toBeGreaterThanOrEqual(2);
    for (const [path, url] of entries) {
      expect(url).not.toMatch(/^(https?:)?\/\//);
      expect(fontFiles, `${url} da ${path}`).toContain(resolveUrl(path, url));
    }
  });

  it('T22-A5 no style or font request goes to external domains', () => {
    expect(allCss).not.toMatch(/@import\s+(url\()?["']?(https?:)?\/\//);
    expect(allCss).not.toMatch(/url\(\s*["']?(https?:)?\/\//);
    expect(indexHtml).not.toMatch(/<link[^>]+href=["'](https?:)?\/\//);
    expect(allCss + indexHtml).not.toMatch(/fonts\.googleapis|fonts\.gstatic|cdn\./);
  });

  it('T22-A5 the fonts are used for the interface and the counters', () => {
    expect(allCss).toMatch(/font-family:[^;}]*Inter/);
    expect(allCss).toMatch(/font-family:[^;}]*JetBrains Mono/);
  });
});
