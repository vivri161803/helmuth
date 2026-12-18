import { invokeRemote } from '@forge/bridge';
import type { components } from './schema';

type Schemas = components['schemas'];

export type HealthResponse = Schemas['HealthResponse'];
export type BoardResponse = Schemas['BoardResponse'];
export type BudgetSummary = Schemas['BudgetSummary'];
export type BoardStep = Schemas['BoardStep'];
export type Decision = Schemas['Decision'];
export type DecisionState = Schemas['DecisionState'];
export type DecisionHistoryResponse = Schemas['DecisionHistoryResponse'];
export type HistoryDecision = Schemas['HistoryDecision'];
export type HistoryFact = Schemas['HistoryFact'];
export type EvidenceItem = Schemas['EvidenceItem'];
export type RealignPreviewItem = Schemas['RealignPreviewItem'];
export type MoveDecisionRequest = Schemas['MoveDecisionRequest'];
export type Tile = Schemas['Tile'];
export type TileSpec = Schemas['TileSpec'];
export type RepositoryVerifyRequest = Schemas['RepositoryVerifyRequest'];
export type RepositoryVerifyResponse = Schemas['RepositoryVerifyResponse'];
export type BoardSetupRequest = Schemas['BoardSetupRequest'];
export type BoardSetupResponse = Schemas['BoardSetupResponse'];
export type ExtractionResponse = Schemas['ExtractionResponse'];
export type DraftItem = Schemas['DraftItem'];
export type DraftResponse = Schemas['DraftResponse'];
export type ReviewAction = Schemas['ReviewAction'];
export type BaselineReviewRequest = Schemas['BaselineReviewRequest'];
export type BaselineReviewResponse = Schemas['BaselineReviewResponse'];
export type JobResponse = Schemas['JobResponse'];
export type JobSummary = Schemas['JobSummary'];
export type DeleteTileResponse = Schemas['DeleteTileResponse'];
export type SourceItem = Schemas['SourceItem'];
export type SourceSearchResponse = Schemas['SourceSearchResponse'];
export type SourceKind = SourceItem['group'] | 'link';
export type ConfluenceSpace = Schemas['ConfluenceSpace'];
export type SuggestedPage = Schemas['SuggestedPage'];
export type DemoRequest = Schemas['DemoRequest'];
export type DemoResponse = Schemas['DemoResponse'];
export type RefreshResponse = Schemas['RefreshResponse'];
export type PendingEvidence = Schemas['PendingEvidence'];
export type PendingTransition = Schemas['PendingTransition'];
export type PendingTransitionsResponse = Schemas['PendingTransitionsResponse'];
export type TransitionReviewRequest = Schemas['TransitionReviewRequest'];
export type TransitionReviewResponse = Schemas['TransitionReviewResponse'];
export type RealignPreviewRequest = Schemas['RealignPreviewRequest'];
export type RealignPreviewResponse = Schemas['RealignPreviewResponse'];
export type RealignPreviewState = Schemas['RealignPreviewState'];
export type RealignExecuteResponse = Schemas['RealignExecuteResponse'];
export type RealignKind = RealignPreviewRequest['kind'];

type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

type ErrorBody = {
  error?: string;
  message?: string;
  detail?: unknown;
};

export class ApiError extends Error {
  readonly status: number;
  readonly error: string;
  readonly detail: unknown;

  constructor(status: number, body: ErrorBody | undefined) {
    super(body?.message ?? `Request failed with status ${status}`);
    this.name = 'ApiError';
    this.status = status;
    this.error = body?.error ?? 'internal_error';
    this.detail = body?.detail ?? null;
  }
}

async function wakeBackend(): Promise<void> {
  try {
    await invokeRemote({ path: '/health', method: 'GET', body: undefined });
  } catch {
    return;
  }
}

async function send(method: HttpMethod, path: string, body: unknown, repeat: boolean) {
  try {
    return await invokeRemote({ path, method, body });
  } catch (failure) {
    if (!repeat) throw failure;
    await wakeBackend();
    return invokeRemote({ path, method, body });
  }
}

async function request<T>(
  method: HttpMethod,
  path: string,
  body?: unknown,
  repeat = true,
): Promise<T> {
  const response = await send(method, path, body, repeat);
  if (response.status < 200 || response.status >= 300) {
    throw new ApiError(response.status, response.body as ErrorBody | undefined);
  }
  return response.body as T;
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('GET', '/health');
}

export function getBoard(projectKey: string): Promise<BoardResponse> {
  return request<BoardResponse>('GET', `/api/board?projectKey=${encodeURIComponent(projectKey)}`);
}

export function verifyRepository(body: RepositoryVerifyRequest): Promise<RepositoryVerifyResponse> {
  return request<RepositoryVerifyResponse>('POST', '/api/setup/repository/verify', body);
}

export function createBoard(body: BoardSetupRequest): Promise<BoardSetupResponse> {
  return request<BoardSetupResponse>('POST', '/api/setup/board', body);
}

export function startExtraction(): Promise<ExtractionResponse> {
  return request<ExtractionResponse>('POST', '/api/baseline/extract');
}

export function getDraft(): Promise<DraftResponse> {
  return request<DraftResponse>('GET', '/api/baseline/draft');
}

export function reviewBaseline(body: BaselineReviewRequest): Promise<BaselineReviewResponse> {
  return request<BaselineReviewResponse>('POST', '/api/baseline/review', body);
}

export function getJob(jobId: string): Promise<JobResponse> {
  return request<JobResponse>('GET', `/api/jobs/${encodeURIComponent(jobId)}`, undefined, false);
}

export function createTile(spec: TileSpec): Promise<Tile> {
  return request<Tile>('POST', '/api/tiles', spec);
}

export function deleteTile(tileId: string): Promise<DeleteTileResponse> {
  return request<DeleteTileResponse>('DELETE', `/api/tiles/${encodeURIComponent(tileId)}`);
}

export function searchSources(
  kind: SourceKind,
  q: string,
  path = '',
): Promise<SourceSearchResponse> {
  const params = new URLSearchParams({ kind, q });
  if (path) params.set('path', path);
  return request<SourceSearchResponse>('GET', `/api/sources/search?${params.toString()}`);
}

export type SetupSourceSearch = {
  jira_project_key: string;
  repository_url: string;
  token: string;
};

export function searchSetupSources(
  setup: SetupSourceSearch,
  kind: SourceKind,
  q: string,
  path = '',
): Promise<SourceSearchResponse> {
  return request<SourceSearchResponse>('POST', '/api/setup/sources/search', {
    ...setup,
    kind,
    q,
    path,
  });
}

export function moveTile(tileId: string, q: number, r: number): Promise<BoardStep> {
  return request<BoardStep>('POST', `/api/tiles/${encodeURIComponent(tileId)}/move`, { q, r });
}

export function moveDecision(decisionId: string, tileId: string | null): Promise<BoardStep> {
  const body: MoveDecisionRequest = { tile_id: tileId };
  return request<BoardStep>('POST', `/api/decisions/${encodeURIComponent(decisionId)}/move`, body);
}

export function getDecisionHistory(decisionId: string): Promise<DecisionHistoryResponse> {
  return request<DecisionHistoryResponse>(
    'GET',
    `/api/decisions/${encodeURIComponent(decisionId)}/history`,
  );
}

export function getConfluenceSpaces(): Promise<ConfluenceSpace[]> {
  return request<{ spaces: ConfluenceSpace[] }>('GET', '/api/setup/confluence-spaces').then(
    (body) => body.spaces,
  );
}

export function getSuggestedDocs(jiraProjectKey: string): Promise<SuggestedPage[]> {
  return request<{ pages: SuggestedPage[] }>(
    'GET',
    `/api/setup/suggested-docs?jira_project_key=${encodeURIComponent(jiraProjectKey)}`,
  ).then((body) => body.pages ?? []);
}

export function startDemo(body: DemoRequest): Promise<DemoResponse> {
  return request<DemoResponse>('POST', '/api/setup/demo', body);
}

export function deleteBoard(): Promise<void> {
  return request<void>('DELETE', '/api/board');
}

export function startRefresh(): Promise<RefreshResponse> {
  return request<RefreshResponse>('POST', '/api/refresh');
}

export function getPendingTransitions(): Promise<PendingTransitionsResponse> {
  return request<PendingTransitionsResponse>('GET', '/api/transitions/pending');
}

export function reviewTransition(
  transitionId: string,
  body: TransitionReviewRequest,
): Promise<TransitionReviewResponse> {
  return request<TransitionReviewResponse>(
    'POST',
    `/api/transitions/${encodeURIComponent(transitionId)}/review`,
    body,
  );
}

export function previewRealignment(body: RealignPreviewRequest): Promise<RealignPreviewResponse> {
  return request<RealignPreviewResponse>('POST', '/api/realign/preview', body);
}

export function executeRealignment(previewId: string): Promise<RealignExecuteResponse> {
  return request<RealignExecuteResponse>(
    'POST',
    `/api/realign/${encodeURIComponent(previewId)}/execute`,
  );
}
