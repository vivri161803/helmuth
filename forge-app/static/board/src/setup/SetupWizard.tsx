import { useState, type FormEvent } from 'react';
import {
  ApiError,
  createBoard,
  startExtraction,
  verifyRepository,
  type RepositoryVerifyResponse,
} from '../api/client';
import { DEFAULT_TILES } from './defaultTiles';

type Props = {
  projectKey: string;
  onBoardCreated: () => void;
};

function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.error === 'invalid_repo_token') {
      return 'The token is not valid for this repository: it cannot read it.';
    }
    return error.message;
  }
  return 'Helmuth could not reach its backend. Try again.';
}

export function SetupWizard({ projectKey, onBoardCreated }: Props) {
  const [step, setStep] = useState<'choose' | 'repository'>('choose');
  const [repositoryUrl, setRepositoryUrl] = useState('');
  const [token, setToken] = useState('');
  const [verified, setVerified] = useState<RepositoryVerifyResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function editRepositoryUrl(value: string) {
    setRepositoryUrl(value);
    setVerified(null);
  }

  function editToken(value: string) {
    setToken(value);
    setVerified(null);
  }

  async function verify(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setVerified(null);
    try {
      setVerified(await verifyRepository({ repository_url: repositoryUrl, token }));
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  async function create() {
    setBusy(true);
    setError(null);
    try {
      await createBoard({
        jira_project_key: projectKey,
        repository_url: repositoryUrl,
        token,
        tiles: [...DEFAULT_TILES],
        spec_documents: [],
      });
      setToken('');
      await startExtraction().catch(() => undefined);
      onBoardCreated();
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="setup">
      <h1>Set up Helmuth</h1>
      {step === 'choose' && (
        <button type="button" onClick={() => setStep('repository')}>
          Link a Bitbucket repository
        </button>
      )}
      {step === 'repository' && (
        <form onSubmit={verify}>
          <p>
            Paste the repository URL and a repository access token with the permissions
            «Repositories: Read» and «Pull requests: Read».
          </p>
          <label>
            Repository URL
            <input
              type="url"
              value={repositoryUrl}
              onChange={(event) => editRepositoryUrl(event.target.value)}
              placeholder="https://bitbucket.org/workspace/repository"
              required
            />
          </label>
          <label>
            Access token
            <input
              type="password"
              autoComplete="off"
              value={token}
              onChange={(event) => editToken(event.target.value)}
              required
            />
          </label>
          <button type="submit" disabled={busy}>
            Verify
          </button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
      {verified && (
        <div>
          <p>
            Repository {verified.workspace}/{verified.slug} ({verified.name}) is readable. The board
            starts with 7 proposed tiles.
          </p>
          <button type="button" onClick={create} disabled={busy}>
            Create board
          </button>
        </div>
      )}
    </section>
  );
}
