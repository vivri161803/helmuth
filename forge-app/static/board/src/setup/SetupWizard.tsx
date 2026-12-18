import { useState, type FormEvent } from 'react';
import {
  ApiError,
  createBoard,
  getConfluenceSpaces,
  getSuggestedDocs,
  searchSetupSources,
  startDemo,
  startExtraction,
  verifyRepository,
  type BudgetSummary,
  type ConfluenceSpace,
  type JobSummary,
  type RepositoryVerifyResponse,
  type TileSpec,
} from '../api/client';
import { budgetErrorMessage, budgetLimitMessage, CostsInfo } from '../costs/Costs';
import { DEFAULT_TILES } from './defaultTiles';
import { DocumentStep, specDocuments, TileStep, type DocumentChoices } from './WizardSteps';
import { RepositoryGuide } from './WizardGuide';

const NO_DOCUMENTS: DocumentChoices = { suggested: [], chosen: [], pages: [], paths: [] };

type Props = {
  projectKey: string;
  onBoardCreated: () => void;
  lastJob?: JobSummary | null;
  budget?: BudgetSummary | null;
};

function DemoFailure({ job, budget }: { job: JobSummary; budget?: BudgetSummary | null }) {
  if (job.error === 'budget_exceeded') {
    return (
      <p className="demo-failure">
        The last demo load stopped at the spending limit. {budgetLimitMessage(budget)} Issues and
        pages already created stay in Jira and Confluence.
      </p>
    );
  }
  if (job.error === 'app_missing_permissions') {
    return (
      <div className="demo-failure">
        <p>Helmuth cannot create issues in this Jira project, so the demo was not loaded.</p>
        <p>
          Give the app access in the project settings (Project settings, Access), or load the demo
          into a company-managed project.
        </p>
      </div>
    );
  }
  return (
    <p className="demo-failure">
      The last demo load stopped ({job.error ?? 'unknown error'}). Issues and pages already created
      stay in Jira and Confluence: try again, preferably in an empty project.
    </p>
  );
}

function describeError(error: unknown, budget?: BudgetSummary | null): string {
  const limited = budgetErrorMessage(error, budget);
  if (limited) return limited;
  if (error instanceof ApiError) {
    if (error.error === 'invalid_repo_token') {
      return 'The token is not valid for this repository: it cannot read it.';
    }
    return error.message;
  }
  return 'Helmuth could not reach its backend. Try again.';
}

export function SetupWizard({ projectKey, onBoardCreated, lastJob, budget }: Props) {
  const [step, setStep] = useState<'choose' | 'repository' | 'demo' | 'tiles' | 'documents'>(
    'choose',
  );
  const [tiles, setTiles] = useState<TileSpec[]>(() => [...DEFAULT_TILES]);
  const [documents, setDocuments] = useState<DocumentChoices>(NO_DOCUMENTS);
  const [loadingDocuments, setLoadingDocuments] = useState(false);
  const [documentsLoaded, setDocumentsLoaded] = useState(false);
  const [spaces, setSpaces] = useState<ConfluenceSpace[]>([]);
  const [spaceKey, setSpaceKey] = useState('');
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

  async function openDemo() {
    setStep('demo');
    setError(null);
    try {
      const found = await getConfluenceSpaces();
      setSpaces(found);
      setSpaceKey(found[0]?.key ?? '');
    } catch (failure) {
      setError(describeError(failure, budget));
    }
  }

  async function loadDemo(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await startDemo({ jira_project_key: projectKey, confluence_space_key: spaceKey });
      onBoardCreated();
    } catch (failure) {
      setError(describeError(failure, budget));
    } finally {
      setBusy(false);
    }
  }

  async function verify(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setVerified(null);
    try {
      setVerified(await verifyRepository({ repository_url: repositoryUrl, token }));
    } catch (failure) {
      setError(describeError(failure, budget));
    } finally {
      setBusy(false);
    }
  }

  async function openDocuments() {
    setStep('documents');
    setError(null);
    if (documentsLoaded) return;
    setLoadingDocuments(true);
    try {
      const suggested = await getSuggestedDocs(projectKey);
      setDocuments((current) => ({
        ...current,
        suggested,
        chosen: suggested.map((page) => page.id),
      }));
    } catch {
      setDocuments((current) => ({ ...current, suggested: [], chosen: [] }));
    } finally {
      setDocumentsLoaded(true);
      setLoadingDocuments(false);
    }
  }

  async function create(chosenTiles: TileSpec[], choices: DocumentChoices) {
    setBusy(true);
    setError(null);
    try {
      await createBoard({
        jira_project_key: projectKey,
        repository_url: repositoryUrl,
        token,
        tiles: chosenTiles,
        spec_documents: specDocuments(choices),
      });
      setToken('');
      await startExtraction().catch(() => undefined);
      onBoardCreated();
    } catch (failure) {
      setError(describeError(failure, budget));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="setup">
      <h1>Set up Helmuth</h1>
      {lastJob?.type === 'load_demo' && lastJob.status === 'failed' && (
        <DemoFailure job={lastJob} budget={budget} />
      )}
      <CostsInfo budget={budget} />
      {step === 'choose' && (
        <div className="setup-choices">
          <button type="button" onClick={openDemo}>
            Load demo project
          </button>
          <button type="button" onClick={() => setStep('repository')}>
            Link a Bitbucket repository
          </button>
        </div>
      )}
      {step === 'demo' && (
        <form onSubmit={loadDemo}>
          <p>
            Helmuth creates the demo issues in this project and the demo pages in the Confluence
            space you choose, then extracts the baseline.
          </p>
          <label>
            Confluence space
            <select value={spaceKey} onChange={(event) => setSpaceKey(event.target.value)} required>
              {spaces.map((space) => (
                <option key={space.key} value={space.key}>
                  {space.name}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" disabled={busy || !spaceKey}>
            Load the demo
          </button>
        </form>
      )}
      {step === 'repository' && (
        <form onSubmit={verify}>
          <p>
            Paste the repository URL and a repository access token with the permissions
            «Repositories: Read» and «Pull requests: Read».
          </p>
          <RepositoryGuide repositoryUrl={repositoryUrl} />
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
      {verified && step === 'repository' && (
        <div>
          <p>
            Repository {verified.workspace}/{verified.slug} ({verified.name}) is readable. The board
            starts with 7 proposed tiles: you can change them and choose the specification documents
            in the next steps.
          </p>
          <div className="setup-choices">
            <button type="button" onClick={() => setStep('tiles')} disabled={busy}>
              Next: choose tiles and documents
            </button>
            <button
              type="button"
              onClick={() => create([...DEFAULT_TILES], NO_DOCUMENTS)}
              disabled={busy}
            >
              Create board with the proposed tiles
            </button>
          </div>
        </div>
      )}
      {verified && step === 'tiles' && (
        <TileStep
          tiles={tiles}
          onChange={setTiles}
          onBack={() => setStep('repository')}
          onNext={openDocuments}
          search={(kind, q, path) =>
            searchSetupSources(
              { jira_project_key: projectKey, repository_url: repositoryUrl, token },
              kind,
              q,
              path,
            )
          }
        />
      )}
      {verified && step === 'documents' && (
        <DocumentStep
          loading={loadingDocuments}
          choices={documents}
          busy={busy}
          onChange={setDocuments}
          onBack={() => setStep('tiles')}
          onCreate={() => create(tiles, documents)}
        />
      )}
    </section>
  );
}
