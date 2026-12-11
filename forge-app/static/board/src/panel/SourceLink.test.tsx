import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

const open = vi.fn().mockResolvedValue(undefined);

vi.mock('@forge/bridge', () => ({ router: { open: (url: string) => open(url) } }));

import { SourceLink } from './SourceLink';

describe('SourceLink', () => {
  afterEach(() => {
    cleanup();
    open.mockClear();
  });

  it('apre un link assoluto con router.open', () => {
    render(<SourceLink url="https://site.atlassian.net/browse/HELM-1">HELM-1</SourceLink>);
    fireEvent.click(screen.getByRole('link', { name: 'HELM-1' }));
    expect(open).toHaveBeenCalledWith('https://site.atlassian.net/browse/HELM-1');
  });

  it('apre un percorso relativo del sito senza cambiarlo', () => {
    render(<SourceLink url="/wiki/pages/viewpage.action?pageId=42">Spec</SourceLink>);
    fireEvent.click(screen.getByRole('link', { name: 'Spec' }));
    expect(open).toHaveBeenCalledWith('/wiki/pages/viewpage.action?pageId=42');
  });

  it('aggiunge https a un indirizzo senza schema', () => {
    render(<SourceLink url="site.atlassian.net/browse/HELM-2">HELM-2</SourceLink>);
    const link = screen.getByRole('link', { name: 'HELM-2' });
    expect(link.getAttribute('href')).toBe('https://site.atlassian.net/browse/HELM-2');
    fireEvent.click(link);
    expect(open).toHaveBeenCalledWith('https://site.atlassian.net/browse/HELM-2');
  });

  it('con ctrl o cmd lascia al browser l apertura', () => {
    render(<SourceLink url="https://bitbucket.org/acme/repo/commits/abc">abc</SourceLink>);
    fireEvent.click(screen.getByRole('link', { name: 'abc' }), { metaKey: true });
    expect(open).not.toHaveBeenCalled();
  });
});
