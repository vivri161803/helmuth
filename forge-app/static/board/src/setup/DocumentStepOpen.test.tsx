import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';

const open = vi.fn().mockResolvedValue(undefined);
vi.mock('@forge/bridge', () => ({ router: { open: (url: string) => open(url) } }));

import { DocumentStep } from './WizardSteps';

afterEach(cleanup);

it('«Open» di una pagina proposta la apre con il router di Forge', () => {
  const url = 'https://site.atlassian.net/wiki/pages/viewpage.action?pageId=42';
  render(
    <DocumentStep
      loading={false}
      choices={{ suggested: [{ id: '42', title: 'ADR-007', url }], chosen: ['42'], pages: [], paths: [] }}
      busy={false}
      onChange={() => undefined}
      onBack={() => undefined}
      onCreate={() => undefined}
    />,
  );

  fireEvent.click(screen.getByText('Open'));

  expect(open).toHaveBeenCalledWith(url);
});
