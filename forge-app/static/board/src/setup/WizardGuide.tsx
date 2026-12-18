import type { ReactNode } from 'react';
import { SourceLink } from '../panel/SourceLink';

const REPOSITORY_URL = /^https:\/\/bitbucket\.org\/([^/\s]+)\/([^/\s?#]+)/;
const TOKEN_HELP =
  'https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/';

export function accessTokensUrl(repositoryUrl: string): string | null {
  const match = REPOSITORY_URL.exec(repositoryUrl.trim());
  if (!match) return null;
  return `https://bitbucket.org/${match[1]}/${match[2].replace(/\.git$/, '')}/admin/access-tokens`;
}

function Guide({ open, children }: { open?: boolean; children: ReactNode }) {
  return (
    <details className="setup-guide" open={open}>
      <summary>How to fill this step</summary>
      {children}
    </details>
  );
}

export function RepositoryGuide({ repositoryUrl }: { repositoryUrl: string }) {
  const tokens = accessTokensUrl(repositoryUrl);
  return (
    <Guide open>
      <ol>
        <li>
          <strong>Repository URL.</strong> Open the repository in Bitbucket and copy the address
          from the browser, for example <code>https://bitbucket.org/workspace/repository</code>.
        </li>
        <li>
          <strong>Access token.</strong> Helmuth needs a repository access token, created in
          Bitbucket by a repository admin:
          <ol>
            <li>
              In the repository open <em>Repository settings › Security › Access tokens</em>
              {tokens ? (
                <>
                  {' '}
                  (<SourceLink url={tokens}>open it for this repository</SourceLink>)
                </>
              ) : null}
              .
            </li>
            <li>
              Choose <em>Create Repository Access Token</em> and give it a name, such as
              «Helmuth».
            </li>
            <li>
              Tick only <em>Repositories: Read</em> and <em>Pull requests: Read</em>, then create
              it.
            </li>
            <li>Copy the token right away: Bitbucket shows it only once.</li>
          </ol>
        </li>
        <li>
          Paste the token and choose <em>Verify</em>. Helmuth stores it encrypted and only reads
          the repository; you can revoke it from the same Bitbucket page at any time.
        </li>
      </ol>
      <p className="setup-guide-note">
        An Atlassian API token or a Bitbucket app password does not work here.{' '}
        <SourceLink url={TOKEN_HELP}>Bitbucket guide to access tokens</SourceLink>
      </p>
    </Guide>
  );
}

export function TilesGuide() {
  return (
    <Guide>
      <ol>
        <li>
          <strong>Remove</strong> the proposed tiles that do not match a part of your project.
        </li>
        <li>
          <strong>Add a tile</strong> for a part that is missing. The <em>title</em> names it; the{' '}
          <em>description</em> is required because Helmuth reads it to decide which decisions land
          in the tile, so say what belongs there (for example «payments, invoices and refunds»).
        </li>
        <li>
          <em>Biome</em>, <em>pawns</em> and <em>colour</em> only change how the tile looks.
        </li>
        <li>
          <em>Sources</em> are optional hints: Confluence pages, Jira epics, components or labels,
          and repository paths such as <code>src/payments/**</code>. Everything in the documents
          is read anyway.
        </li>
      </ol>
    </Guide>
  );
}

export function DocumentsGuide() {
  return (
    <Guide>
      <ol>
        <li>
          Helmuth extracts the baseline decisions from the documents you keep here: choose the ones
          that state decisions, such as the technical specification or architecture records.
        </li>
        <li>
          The proposed pages are linked from the epics of this project (or from its recent issues
          when it has no epics) in the Teamwork Graph. Untick the ones you do not want.
        </li>
        <li>
          <strong>Confluence page URL:</strong> open the page in Confluence and paste the address
          from the browser.
        </li>
        <li>
          <strong>Repository path:</strong> a file in the repository, such as{' '}
          <code>docs/decisions.md</code> or <code>SPEC.md</code>.
        </li>
      </ol>
    </Guide>
  );
}
