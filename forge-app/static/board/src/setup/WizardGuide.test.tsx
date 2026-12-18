import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@forge/bridge', () => ({ router: { open: vi.fn() } }));

import { accessTokensUrl, DocumentsGuide, RepositoryGuide, TilesGuide } from './WizardGuide';

afterEach(cleanup);

describe('guida del wizard', () => {
  it('il passo del repository spiega come creare il token, aperta di default', () => {
    render(<RepositoryGuide repositoryUrl="" />);
    const guide = screen.getByText('How to fill this step').closest('details');
    expect(guide?.open).toBe(true);
    expect(screen.getByText(/Create Repository Access Token/)).toBeTruthy();
    expect(screen.getByText(/Repositories: Read/)).toBeTruthy();
    expect(screen.queryByText('open it for this repository')).toBeNull();
  });

  it('con un URL del repository porta alla pagina dei token di quel repository', () => {
    render(<RepositoryGuide repositoryUrl="https://bitbucket.org/gr161803/ledgerly" />);
    const link = screen.getByText('open it for this repository').closest('a');
    expect(link?.getAttribute('href')).toBe(
      'https://bitbucket.org/gr161803/ledgerly/admin/access-tokens',
    );
  });

  it('riconosce solo gli URL di Bitbucket e toglie .git', () => {
    expect(accessTokensUrl('https://bitbucket.org/w/r.git')).toBe(
      'https://bitbucket.org/w/r/admin/access-tokens',
    );
    expect(accessTokensUrl('https://github.com/w/r')).toBeNull();
    expect(accessTokensUrl('not a url')).toBeNull();
  });

  it('i passi delle tile e dei documenti hanno la loro guida, chiusa di default', () => {
    render(
      <>
        <TilesGuide />
        <DocumentsGuide />
      </>,
    );
    const guides = screen.getAllByText('How to fill this step').map((s) => s.closest('details'));
    expect(guides).toHaveLength(2);
    expect(guides.every((guide) => guide && !guide.open)).toBe(true);
    expect(screen.getByText(/description/, { selector: 'em' })).toBeTruthy();
    expect(screen.getByText(/Confluence page URL:/)).toBeTruthy();
  });
});
