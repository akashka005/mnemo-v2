import { z } from 'zod';

export type CKEState = 'novel' | 'reinforcing' | 'superseding' | 'contested';

export type EntityCategory =
  | 'Organization'
  | 'Model'
  | 'Person'
  | 'Protocol'
  | 'Dataset'
  | 'Metric'
  | 'Location';

export type ServiceStatus = 'online' | 'degraded' | 'offline' | 'unknown';

export type FactStatus = 'active' | 'superseded' | 'contested' | 'retired' | 'invalid';

export type ConflictPriority = 'high' | 'medium' | 'low';

export type ConflictStatus = 'unresolved' | 'resolved' | 'quarantined';

export type ConflictResolutionAction =
  | 'accept_incoming'
  | 'retain_existing'
  | 'merge_evidence'
  | 'keep_contested'
  | 'mark_invalid';

export type TimelineEventType =
  | 'fact_created'
  | 'fact_reinforced'
  | 'fact_superseded'
  | 'conflict_detected'
  | 'conflict_resolved'
  | 'fact_retired'
  | 'fact_restored';

export type SourceType = 'document' | 'text' | 'conversation';

export type ExtractionStatus = 'completed' | 'processing' | 'partial' | 'failed';

export interface EntityNode {
  id: string;
  label: string;
  category: EntityCategory;
  description: string;
  degree: number;
  importance: number;
  dominantCkeState: CKEState;
  firstSeenAt: string;
  lastUpdatedAt: string;
  aliases: string[];
}

export interface FactRecord {
  id: string;
  subjectId: string;
  subjectLabel: string;
  predicate: string;
  objectId: string;
  objectLabel: string;
  statement: string;
  ckeState: CKEState;
  status: FactStatus;
  confidence: number;
  validFrom: string;
  validTo: string | null;
  recordedAt: string;
  sourceIds: string[];
  decisionId: string;
  supersedesFactId: string | null;
  supersededByFactId: string | null;
  evidenceSnippets: Array<{
    sourceId: string;
    sourceTitle: string;
    excerpt: string;
    reliability: number;
    capturedAt: string;
  }>;
}

export interface GraphMutationOp {
  operation: 'CREATE_FACT' | 'ATTACH_EVIDENCE' | 'SUPERSEDE_FACT' | 'QUARANTINE_CONFLICT' | 'RETIRE_FACT' | 'RESTORE_FACT';
  targetFactId: string;
  summary: string;
  cypherPreview: string;
  executed: boolean;
  executedAt?: string;
}

export interface CKEDecision {
  id: string;
  incomingFactId: string;
  incomingStatement: string;
  incomingTriple: {
    subject: string;
    predicate: string;
    object: string;
  };
  existingFactId: string | null;
  existingStatement: string | null;
  ckeState: CKEState;
  confidence: number;
  semanticSimilarity: number;
  contradictionScore: number;
  temporalOverlap: 'overlapping' | 'sequential' | 'disjoint' | 'none';
  sourceId: string;
  sourceOrigin: string;
  timestamp: string;
  status: 'applied' | 'quarantined' | 'pending_review' | 'reverted';
  policyRule: string;
  rationale: string;
  evidenceConsidered: Array<{
    sourceId: string;
    label: string;
    weight: number;
    excerpt: string;
  }>;
  proposedMutation: GraphMutationOp;
  executedMutation: GraphMutationOp | null;
  historicalRecord: Array<{
    timestamp: string;
    actor: string;
    action: string;
    note: string;
  }>;
}

export interface ConflictItem {
  id: string;
  existingFactId: string;
  incomingFactId: string;
  decisionId: string;
  detectedAt: string;
  priority: ConflictPriority;
  status: ConflictStatus;
  evidenceStrengthExisting: number;
  evidenceStrengthIncoming: number;
  contradictionExplanation: string;
  relatedEntityIds: string[];
  historicalContext: string;
  resolution?: {
    action: ConflictResolutionAction;
    rationale: string;
    resolvedBy: string;
    resolvedAt: string;
  };
}

export interface TimelineEvent {
  id: string;
  type: TimelineEventType;
  validTime: string;
  transactionTime: string;
  summary: string;
  description: string;
  affectedFactIds: string[];
  affectedEntityIds: string[];
  decisionId?: string;
  conflictId?: string;
  sourceId?: string;
  ckeState?: CKEState;
  beforeSnapshot?: {
    statement: string;
    status: FactStatus;
    confidence: number;
  } | null;
  afterSnapshot?: {
    statement: string;
    status: FactStatus;
    confidence: number;
  } | null;
}

export interface SourceRecord {
  id: string;
  title: string;
  type: SourceType;
  origin: string;
  ingestedAt: string;
  extractionStatus: ExtractionStatus;
  associatedFactIds: string[];
  reliabilityScore: number;
  reliabilityTier: 'primary_peer_reviewed' | 'verified_internal' | 'external_report' | 'unverified_transcript';
  rawPreview: string;
  failureDetail?: string;
  ingestedBy: string;
}

export interface EvolutionTimePoint {
  bucket: string;
  label: string;
  novel: number;
  reinforcing: number;
  superseding: number;
  contested: number;
}

export interface SystemHealthService {
  id: 'fastapi' | 'neo4j' | 'groq' | 'embeddings';
  name: string;
  status: ServiceStatus;
  detail: string;
  endpointLabel: string;
  lastCheckedAt: string;
}

export interface OverviewResponse {
  dataMode: 'live' | 'demonstration';
  workspaceName: string;
  stats: {
    totalFacts: number;
    activeFacts: number;
    retiredFacts: number;
    activeEntities: number;
    evolutionDecisions: number;
    quarantinedConflicts: number;
    sourcesTracked: number;
    graphHealthScore: number;
    provenanceCoveragePct: number;
    recentIngestionFailures: number;
  };
  evolutionSeries: EvolutionTimePoint[];
  recentActivity: Array<{
    id: string;
    decisionId: string;
    factId: string;
    ckeState: CKEState;
    description: string;
    timestamp: string;
    source: string;
    status: CKEDecision['status'];
  }>;
  systemHealth: SystemHealthService[];
}

export interface GraphResponse {
  dataMode: 'live' | 'demonstration';
  nodes: EntityNode[];
  edges: FactRecord[];
  totalNodesAvailable: number;
  totalEdgesAvailable: number;
  truncated: boolean;
}

export interface PlaygroundQueryResult {
  id: string;
  query: string;
  timestamp: string;
  answer: string;
  retrievalMethod: string;
  temporalContext: string;
  confidenceScore: number;
  confidenceCalibrated: boolean;
  supportingFacts: FactRecord[];
  unresolvedConflicts: ConflictItem[];
  sourceReferences: Array<{
    sourceId: string;
    title: string;
    origin: string;
    reliabilityScore: number;
  }>;
}

export interface BenchmarkBaselineRow {
  system: string;
  answerAccuracy: number;
  ckeAccuracy: number | null;
  staleFactErrorRate: number;
  temporalRetrievalAccuracy: number;
  conflictResolutionAccuracy: number | null;
  memoryConsistency: number;
  updateLatencyMs: number;
  tokenCostUsdPer1k: number;
  runtimeSec: number;
}

export interface AblationRow {
  configuration: string;
  disabledModule: string;
  answerAccuracy: number;
  staleFactErrorRate: number;
  temporalRetrievalAccuracy: number;
  memoryConsistency: number;
  deltaFromFullMnemo: number;
}

export interface ExperimentRun {
  id: string;
  name: string;
  dataset: 'LongMemEval' | 'LoCoMo' | 'Custom CKE Dataset' | 'Internal Evaluation Dataset';
  datasetVersion: string;
  baseline: string;
  modelProvider: string;
  modelVersion: string;
  embeddingModel: string;
  evaluationSplit: 'validation' | 'test' | 'temporal-holdout';
  status: 'completed' | 'running' | 'failed';
  startedAt: string;
  completedAt: string | null;
  parameters: {
    ckeThreshold: number;
    quarantineEnabled: boolean;
    temporalReasoning: boolean;
    provenanceWeighting: boolean;
  };
  metrics: {
    answerAccuracy: number;
    ckeClassificationAccuracy: number;
    staleFactErrorRate: number;
    temporalRetrievalAccuracy: number;
    conflictResolutionAccuracy: number;
    memoryConsistency: number;
    updateLatencyMs: number;
    tokenCostUsd: number;
  } | null;
  isDemonstrationFixture: boolean;
}

export interface EvaluationResponse {
  dataMode: 'live' | 'demonstration';
  isDemonstrationFixture: boolean;
  fixtureNotice: string;
  dataset: string;
  baselines: BenchmarkBaselineRow[];
  ablations: AblationRow[];
  runs: ExperimentRun[];
}

export interface MnemoSettings {
  general: {
    workspaceName: string;
    researchGroup: string;
    timezone: string;
    defaultTimeAxis: 'valid' | 'transaction';
    apiBaseUrl: string;
  };
  llmProvider: {
    provider: string;
    model: string;
    temperature: number;
    maxTokens: number;
    apiKeyConfigured: boolean;
    health: ServiceStatus;
  };
  embeddings: {
    provider: string;
    model: string;
    dimensions: number;
    normalizeVectors: boolean;
    health: ServiceStatus;
  };
  neo4j: {
    connectionStatus: ServiceStatus;
    databaseName: string;
    maxSubgraphNodes: number;
    indexMode: 'vector_and_fulltext' | 'fulltext_only';
    uriConfigured: boolean;
  };
  memoryPolicies: {
    noveltySimilarityCeiling: number;
    reinforcementSimilarityFloor: number;
    supersessionConfidenceDelta: number;
    conflictContradictionThreshold: number;
    quarantineContestedFacts: boolean;
    retentionDays: number;
    requireRationaleOnResolution: boolean;
  };
  security: {
    authMode: 'local_research_session' | 'bearer_token' | 'oidc';
    currentOperator: string;
    operatorRole: 'Research Lead' | 'Memory Auditor' | 'Read-Only Observer';
    sessionTimeoutMinutes: number;
    auditMutations: boolean;
  };
}

export interface SearchResultItem {
  id: string;
  kind: 'entity' | 'fact' | 'decision' | 'source' | 'conflict' | 'event';
  title: string;
  subtitle: string;
  route: string;
  ckeState?: CKEState;
  timestamp?: string;
  score: number;
}

export const ConflictResolutionSchema = z.object({
  action: z.enum([
    'accept_incoming',
    'retain_existing',
    'merge_evidence',
    'keep_contested',
    'mark_invalid',
  ]),
  rationale: z.string().trim().min(8, 'Please provide a clear rationale of at least 8 characters.'),
  resolvedBy: z.string().trim().min(2, 'Operator identity is required.'),
});

export const SourceIngestionSchema = z.object({
  title: z.string().trim().min(3, 'Source title must be at least 3 characters.'),
  type: z.enum(['document', 'text', 'conversation']),
  origin: z.string().trim().min(2, 'Origin reference or URI is required.'),
  reliabilityTier: z.enum([
    'primary_peer_reviewed',
    'verified_internal',
    'external_report',
    'unverified_transcript',
  ]),
  content: z.string().trim().min(12, 'Provide at least one structured statement or paragraph to extract.'),
  validFrom: z.string().optional(),
});

export const ExperimentConfigSchema = z.object({
  name: z.string().trim().min(3, 'Experiment name is required.'),
  dataset: z.enum(['LongMemEval', 'LoCoMo', 'Custom CKE Dataset', 'Internal Evaluation Dataset']),
  baseline: z.enum([
    'MNEMO v2',
    'MNEMO without CKE',
    'Graphiti',
    'Mem0',
    'Graph RAG',
    'Vector RAG',
  ]),
  modelProvider: z.enum(['Groq (GPT OSS 120B)', 'Groq (GPT OSS 20B)', 'Groq (Qwen 3.8 27B)']),
  embeddingModel: z.enum(['BAAI/bge-small-en-v1.5', 'BAAI/bge-large-en-v1.5', 'sentence-transformers/all-mpnet-base-v2']),
  evaluationSplit: z.enum(['validation', 'test', 'temporal-holdout']),
  ckeThreshold: z.number().min(0.4).max(0.95),
  quarantineEnabled: z.boolean(),
  temporalReasoning: z.boolean(),
  provenanceWeighting: z.boolean(),
});
