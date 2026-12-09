import { invokeRemote } from '@forge/bridge';
import type { components } from './schema';

export type HealthResponse = components['schemas']['HealthResponse'];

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

async function request<T>(method: HttpMethod, path: string, body?: unknown): Promise<T> {
  const response = await invokeRemote({ path, method, body });
  if (response.status < 200 || response.status >= 300) {
    throw new ApiError(response.status, response.body as ErrorBody | undefined);
  }
  return response.body as T;
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('GET', '/health');
}
