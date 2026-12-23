import type {
  CKEDecision,
  ConflictItem,
  ConflictResolutionAction,
  EntityNode,
  EvaluationResponse,
  ExperimentRun,
  FactRecord,
  GraphResponse,
  MnemoSettings,
  OverviewResponse,
  PlaygroundQueryResult,
  SearchResultItem,
  SourceRecord,
  SystemHealthService,
  TimelineEvent,
} from '../types/mnemo';

const API_BASE =
  (import.meta.env.VITE_MNEMO_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ||
  '/api/v1/studio';

export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit & { signal?: AbortSignal } = {}
): Promise<T> {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let details: unknown;
    try {
      const payload = await res.json();
      if (payload?.error) message = payload.error;
      details = payload?.details;
    } catch {
      // ignore non-json errors
    }
    throw new ApiError(message, res.status, details);
  }

  return res.json() as Promise<T>;
}

export interface EnrichedConflict extends ConflictItem {
  existingFact: FactRecord | null;
  incomingFact: FactRecord | null;
  decision: CKEDecision | null;
  relatedEntities: EntityNode[];
}

export interface EnrichedSource extends SourceRecord {
  facts: FactRecord[];
}

export interface ReconstructedTimelineResponse {
  targetTimestamp: string;
  timeAxis: 'valid' | 'transaction';
  hasSufficientHistory: boolean;
  earliestRecordedAt: string | null;
  activeFacts: FactRecord[];
  contestedFacts: FactRecord[];
  supersededFacts: FactRecord[];
  activeEntityIds: string[];
  entities: EntityNode[];
}

export const mnemoApi = {
  getApiBaseUrl: () => API_BASE,

  getHealth: (signal?: AbortSignal) =>
    requestJson<{ dataMode: 'live' | 'demonstration'; services: SystemHealthService[] }>(
      '/health',
      { signal }
    ),

  getOverview: (range: string, signal?: AbortSignal) =>
    requestJson<OverviewResponse>(`/overview?range=${encodeURIComponent(range)}`, { signal }),

  getGraph: (
    params: {
      limit?: number;
      categories?: string[];
      states?: string[];
      predicates?: string[];
      q?: string;
      asOf?: string;
    },
    signal?: AbortSignal
  ) => {
    const query = new URLSearchParams();
    if (params.limit) query.set('limit', String(params.limit));
    if (params.categories?.length) query.set('categories', params.categories.join(','));
    if (params.states?.length) query.set('states', params.states.join(','));
    if (params.predicates?.length) query.set('predicates', params.predicates.join(','));
    if (params.q) query.set('q', params.q);
    if (params.asOf) query.set('asOf', params.asOf);
    return requestJson<GraphResponse>(`/graph?${query.toString()}`, { signal });
  },

  getDecisions: (
    params: { state?: string; status?: string; q?: string; range?: string },
    signal?: AbortSignal
  ) => {
    const query = new URLSearchParams();
    if (params.state) query.set('state', params.state);
    if (params.status) query.set('status', params.status);
    if (params.q) query.set('q', params.q);
    if (params.range) query.set('range', params.range);
    return requestJson<{
      dataMode: 'live' | 'demonstration';
      distribution: Record<'novel' | 'reinforcing' | 'superseding' | 'contested', number>;
      decisions: CKEDecision[];
    }>(`/decisions?${query.toString()}`, { signal });
  },

  getDecisionById: (id: string, signal?: AbortSignal) =>
    requestJson<{
      decision: CKEDecision;
      incomingFact: FactRecord | null;
      existingFact: FactRecord | null;
      source: SourceRecord | null;
    }>(`/decisions/${encodeURIComponent(id)}`, { signal }),

  getConflicts: (signal?: AbortSignal) =>
    requestJson<{
      dataMode: 'live' | 'demonstration';
      summary: { total: number; unresolved: number; resolved: number; highPriority: number };
      conflicts: EnrichedConflict[];
    }>('/conflicts', { signal }),

  resolveConflict: (
    id: string,
    payload: { action: ConflictResolutionAction; rationale: string; resolvedBy: string }
  ) =>
    requestJson<{ conflict: ConflictItem; event: TimelineEvent }>(
      `/conflicts/${encodeURIComponent(id)}/resolve`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    ),

  getTimeline: (axis: 'valid' | 'transaction', signal?: AbortSignal) =>
    requestJson<{
      dataMode: 'live' | 'demonstration';
      axis: 'valid' | 'transaction';
      events: TimelineEvent[];
    }>(`/timeline?axis=${axis}`, { signal }),

  reconstructTimeline: (at: string, axis: 'valid' | 'transaction', signal?: AbortSignal) =>
    requestJson<ReconstructedTimelineResponse>(
      `/timeline/reconstruct?at=${encodeURIComponent(at)}&axis=${axis}`,
      { signal }
    ),

  getPlaygroundHistory: (signal?: AbortSignal) =>
    requestJson<{ history: PlaygroundQueryResult[] }>('/playground/history', { signal }),

  runPlaygroundQuery: (payload: { query: string; temporalContext: string }) =>
    requestJson<PlaygroundQueryResult>('/playground/query', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getEvaluation: (dataset: string, signal?: AbortSignal) =>
    requestJson<EvaluationResponse>(`/evaluation?dataset=${encodeURIComponent(dataset)}`, {
      signal,
    }),

  getExperiments: (signal?: AbortSignal) =>
    requestJson<{
      dataMode: 'live' | 'demonstration';
      isDemonstrationFixture: boolean;
      experiments: ExperimentRun[];
    }>('/experiments', { signal }),

  createExperiment: (payload: {
    name: string;
    dataset: ExperimentRun['dataset'];
    baseline: string;
    modelProvider: string;
    embeddingModel: string;
    evaluationSplit: ExperimentRun['evaluationSplit'];
    ckeThreshold: number;
    quarantineEnabled: boolean;
    temporalReasoning: boolean;
    provenanceWeighting: boolean;
  }) =>
    requestJson<{ experiment: ExperimentRun }>('/experiments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getSources: (signal?: AbortSignal) =>
    requestJson<{ dataMode: 'live' | 'demonstration'; sources: EnrichedSource[] }>('/sources', {
      signal,
    }),

  ingestSource: (payload: {
    title: string;
    type: SourceRecord['type'];
    origin: string;
    reliabilityTier: SourceRecord['reliabilityTier'];
    content: string;
    validFrom?: string;
  }) =>
    requestJson<{
      source: SourceRecord;
      createdDecisions: CKEDecision[];
      createdConflicts: ConflictItem[];
    }>('/sources/ingest', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getSettings: (signal?: AbortSignal) =>
    requestJson<{ dataMode: 'live' | 'demonstration'; settings: MnemoSettings }>('/settings', {
      signal,
    }),

  updateSettings: (payload: Partial<MnemoSettings>) =>
    requestJson<{ settings: MnemoSettings }>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  search: (q: string, signal?: AbortSignal) =>
    requestJson<{ query: string; results: SearchResultItem[] }>(
      `/search?q=${encodeURIComponent(q)}`,
      { signal }
    ),
};
