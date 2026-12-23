import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowUpRight, CheckCircle2, ShieldAlert, X } from 'lucide-react';
import { mnemoApi, type EnrichedConflict } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { ConflictResolutionSchema, type ConflictResolutionAction } from '../../types/mnemo';
import { formatPercent, formatShortDate, formatUtcTimestamp } from '../../utils/format';
import {
  CkeStateLabel,
  DemonstrationNotice,
  EmptyBlock,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

const RESOLUTION_ACTIONS: Array<{
  action: ConflictResolutionAction;
  label: string;
  description: string;
  tone: 'primary' | 'neutral' | 'danger';
}> = [
  {
    action: 'accept_incoming',
    label: 'Accept incoming',
    description: 'Promote the incoming fact to active and close the existing fact via temporal supersession.',
    tone: 'primary',
  },
  {
    action: 'retain_existing',
    label: 'Retain existing',
    description: 'Keep the existing active fact authoritative and retire the incoming contested claim.',
    tone: 'neutral',
  },
  {
    action: 'merge_evidence',
    label: 'Merge evidence',
    description: 'Combine provenance records from both claims into the existing fact as reinforcing support.',
    tone: 'neutral',
  },
  {
    action: 'keep_contested',
    label: 'Keep contested',
    description: 'Maintain quarantine on both claims pending additional empirical verification.',
    tone: 'neutral',
  },
  {
    action: 'mark_invalid',
    label: 'Mark invalid',
    description: 'Invalidate the incoming claim as erroneous extraction or unreliable source data.',
    tone: 'danger',
  },
];

export function ConflictsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const openDecisionInspector = useUiStore((s) => s.openDecisionInspector);
  const pushNotification = useUiStore((s) => s.pushNotification);

  const [statusFilter, setStatusFilter] = useState<'all' | 'unresolved' | 'resolved'>('all');
  const [selectedId, setSelectedId] = useState<string | null>(searchParams.get('conflictId'));
  const [pendingAction, setPendingAction] = useState<ConflictResolutionAction | null>(null);
  const [rationale, setRationale] = useState('');
  const [resolvedBy, setResolvedBy] = useState('Dr. Mei-Ling Chen');
  const [validationError, setValidationError] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['conflicts'],
    queryFn: ({ signal }) => mnemoApi.getConflicts(signal),
  });

  const filteredConflicts = (data?.conflicts || []).filter((c) => {
    if (statusFilter === 'unresolved') return c.status !== 'resolved';
    if (statusFilter === 'resolved') return c.status === 'resolved';
    return true;
  });

  useEffect(() => {
    const paramId = searchParams.get('conflictId');
    if (paramId) {
      setSelectedId(paramId);
    } else if (!selectedId && filteredConflicts.length > 0) {
      setSelectedId(filteredConflicts[0].id);
    }
  }, [searchParams, filteredConflicts, selectedId]);

  const activeConflict: EnrichedConflict | null =
    data?.conflicts.find((c) => c.id === selectedId) || filteredConflicts[0] || null;

  const resolveMutation = useMutation({
    mutationFn: (payload: {
      id: string;
      action: ConflictResolutionAction;
      rationale: string;
      resolvedBy: string;
    }) =>
      mnemoApi.resolveConflict(payload.id, {
        action: payload.action,
        rationale: payload.rationale,
        resolvedBy: payload.resolvedBy,
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['conflicts'] });
      queryClient.invalidateQueries({ queryKey: ['overview'] });
      queryClient.invalidateQueries({ queryKey: ['decisions'] });
      queryClient.invalidateQueries({ queryKey: ['graph'] });
      queryClient.invalidateQueries({ queryKey: ['timeline'] });
      pushNotification({
        title: `Conflict ${res.conflict.id} updated`,
        detail: res.event.summary,
        route: `/conflicts?conflictId=${encodeURIComponent(res.conflict.id)}`,
      });
      setPendingAction(null);
      setRationale('');
      setValidationError(null);
    },
  });

  const handleConfirmResolution = () => {
    if (!activeConflict || !pendingAction) return;
    const parsed = ConflictResolutionSchema.safeParse({
      action: pendingAction,
      rationale,
      resolvedBy,
    });
    if (!parsed.success) {
      const firstErr =
        parsed.error.issues[0]?.message || 'Please provide valid resolution details.';
      setValidationError(firstErr);
      return;
    }
    setValidationError(null);
    resolveMutation.mutate({
      id: activeConflict.id,
      action: parsed.data.action,
      rationale: parsed.data.rationale,
      resolvedBy: parsed.data.resolvedBy,
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Cognition / Conflict Observatory"
        title="Conflict Observatory"
        subtitle="Inspect uncertainty before it becomes memory."
      />

      {data?.dataMode === 'demonstration' && <DemonstrationNotice compact />}

      {/* Summary Metrics */}
      {data && (
        <section
          aria-label="Conflict overview statistics"
          className="bg-[#E6E9EF] border border-[#E6E9EF] rounded-md overflow-hidden grid grid-cols-2 lg:grid-cols-4 gap-[1px]"
        >
          <div className="p-4 bg-white">
            <p className="text-xs text-[#626B78]">Total conflicts</p>
            <p className="text-2xl font-mono font-semibold text-[#171A22] tabular-nums mt-1">
              {data.summary.total}
            </p>
          </div>
          <div className="p-4 bg-white">
            <p className="text-xs text-[#626B78]">Unresolved conflicts</p>
            <p className="text-2xl font-mono font-semibold text-[#C45C62] tabular-nums mt-1">
              {data.summary.unresolved}
            </p>
          </div>
          <div className="p-4 bg-white">
            <p className="text-xs text-[#626B78]">Resolved conflicts</p>
            <p className="text-2xl font-mono font-semibold text-[#26966D] tabular-nums mt-1">
              {data.summary.resolved}
            </p>
          </div>
          <div className="p-4 bg-white">
            <p className="text-xs text-[#626B78]">High-priority open</p>
            <p className="text-2xl font-mono font-semibold text-[#C28B36] tabular-nums mt-1">
              {data.summary.highPriority}
            </p>
          </div>
        </section>
      )}

      {isLoading && <LoadingBlock rows={5} />}
      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to load Conflict Observatory.'}
          onRetry={() => refetch()}
        />
      )}

      {data && (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Conflict Queue List */}
          <section
            aria-label="Conflict queue"
            className="xl:col-span-4 bg-white border border-[#E6E9EF] rounded-md overflow-hidden"
          >
            <div className="px-4 py-3 border-b border-[#E6E9EF] bg-[#F7F8FA] flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[#171A22]">Quarantine Queue</span>
              <div className="inline-flex p-0.5 bg-[#E6E9EF]/60 rounded">
                {(['all', 'unresolved', 'resolved'] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setStatusFilter(st)}
                    className={`px-2 py-0.5 text-[11px] font-medium rounded capitalize ${
                      statusFilter === st ? 'bg-white text-[#171A22]' : 'text-[#626B78]'
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>

            {filteredConflicts.length === 0 ? (
              <div className="p-6 text-xs text-[#626B78] text-center">
                No conflicts match the current status filter.
              </div>
            ) : (
              <ul className="divide-y divide-[#E6E9EF]">
                {filteredConflicts.map((item) => {
                  const selected = activeConflict?.id === item.id;
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedId(item.id);
                          setSearchParams({ conflictId: item.id });
                        }}
                        className={`w-full text-left p-4 transition-colors space-y-1.5 ${
                          selected ? 'bg-[#EAF0FC]/60' : 'bg-white hover:bg-[#F7F8FA]'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="font-mono font-medium text-[#315EBD]">{item.id}</span>
                          <span
                            className={`font-mono text-[11px] capitalize ${
                              item.status === 'resolved'
                                ? 'text-[#26966D]'
                                : item.priority === 'high'
                                  ? 'text-[#C45C62]'
                                  : 'text-[#C28B36]'
                            }`}
                          >
                            {item.priority} · {item.status}
                          </span>
                        </div>
                        <p className="text-xs font-medium text-[#171A22] line-clamp-2">
                          {item.existingFact?.statement || item.existingFactId} vs{' '}
                          {item.incomingFact?.objectLabel || item.incomingFactId}
                        </p>
                        <div className="flex items-center justify-between text-[11px] font-mono text-[#929AA6] tabular-nums">
                          <span>
                            Ev: {Math.round(item.evidenceStrengthExisting * 100)}% vs{' '}
                            {Math.round(item.evidenceStrengthIncoming * 100)}%
                          </span>
                          <span>{formatShortDate(item.detectedAt)}</span>
                        </div>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          {/* Conflict Detail Comparison View */}
          <section
            aria-label="Conflict detail comparison"
            className="xl:col-span-8 bg-white border border-[#E6E9EF] rounded-md p-6 space-y-6"
          >
            {activeConflict ? (
              <>
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 pb-4 border-b border-[#E6E9EF]">
                  <div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="font-mono font-semibold text-[#171A22]">
                        {activeConflict.id}
                      </span>
                      <span aria-hidden="true" className="text-[#929AA6]">
                        ·
                      </span>
                      <span className="capitalize text-[#626B78]">
                        {activeConflict.priority} priority
                      </span>
                      <span aria-hidden="true" className="text-[#929AA6]">
                        ·
                      </span>
                      <span
                        className={`font-medium capitalize ${
                          activeConflict.status === 'resolved' ? 'text-[#26966D]' : 'text-[#C45C62]'
                        }`}
                      >
                        {activeConflict.status}
                      </span>
                    </div>
                    <h2 className="text-base font-semibold text-[#171A22] mt-1">
                      Competing Knowledge Comparison
                    </h2>
                    <p className="text-xs font-mono text-[#929AA6] mt-0.5 tabular-nums">
                      Detected {formatUtcTimestamp(activeConflict.detectedAt)}
                    </p>
                  </div>

                  {activeConflict.decision && (
                    <button
                      type="button"
                      onClick={() => openDecisionInspector(activeConflict.decisionId)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium text-[#315EBD] bg-[#EAF0FC] rounded-md hover:bg-[#dce7fa] whitespace-nowrap shrink-0"
                    >
                      Inspect CKE decision ({activeConflict.decisionId})
                      <ArrowUpRight className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>

                {/* LEFT vs RIGHT Competing Claims */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* LEFT: Existing Fact */}
                  <div className="p-4 border border-[#E6E9EF] rounded-md bg-[#F7F8FA] space-y-3">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono font-medium text-[#626B78]">
                        LEFT · EXISTING FACT
                      </span>
                      <span className="font-mono text-[#315EBD]">
                        {activeConflict.existingFactId}
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-[#171A22] leading-snug">
                      {activeConflict.existingFact?.statement || 'Unavailable'}
                    </p>
                    <dl className="space-y-1.5 text-xs pt-2 border-t border-[#E6E9EF]">
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Confidence</dt>
                        <dd className="font-mono font-medium text-[#171A22] tabular-nums">
                          {activeConflict.existingFact
                            ? formatPercent(activeConflict.existingFact.confidence)
                            : '—'}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Evidence strength</dt>
                        <dd className="font-mono text-[#171A22] tabular-nums">
                          {formatPercent(activeConflict.evidenceStrengthExisting)}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Temporal validity</dt>
                        <dd className="font-mono text-[#626B78] tabular-nums">
                          {formatShortDate(activeConflict.existingFact?.validFrom)} →{' '}
                          {formatShortDate(activeConflict.existingFact?.validTo)}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Source(s)</dt>
                        <dd className="font-mono text-[#315EBD]">
                          {activeConflict.existingFact?.sourceIds.join(', ') || '—'}
                        </dd>
                      </div>
                    </dl>
                  </div>

                  {/* RIGHT: Incoming Fact */}
                  <div className="p-4 border border-[#E6E9EF] rounded-md bg-white space-y-3">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono font-medium text-[#C45C62]">
                        RIGHT · INCOMING FACT
                      </span>
                      <span className="font-mono text-[#315EBD]">
                        {activeConflict.incomingFactId}
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-[#171A22] leading-snug">
                      {activeConflict.incomingFact?.statement || 'Unavailable'}
                    </p>
                    <dl className="space-y-1.5 text-xs pt-2 border-t border-[#E6E9EF]">
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Confidence</dt>
                        <dd className="font-mono font-medium text-[#171A22] tabular-nums">
                          {activeConflict.incomingFact
                            ? formatPercent(activeConflict.incomingFact.confidence)
                            : '—'}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Evidence strength</dt>
                        <dd className="font-mono text-[#171A22] tabular-nums">
                          {formatPercent(activeConflict.evidenceStrengthIncoming)}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Temporal validity</dt>
                        <dd className="font-mono text-[#626B78] tabular-nums">
                          {formatShortDate(activeConflict.incomingFact?.validFrom)} →{' '}
                          {formatShortDate(activeConflict.incomingFact?.validTo)}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-[#929AA6]">Source(s)</dt>
                        <dd className="font-mono text-[#315EBD]">
                          {activeConflict.incomingFact?.sourceIds.join(', ') || '—'}
                        </dd>
                      </div>
                    </dl>
                  </div>
                </div>

                {/* BELOW: Contradiction Explanation, Evidence, Entities, Context */}
                <div className="space-y-4">
                  <div>
                    <h3 className="text-xs font-medium text-[#626B78] mb-1.5">
                      Contradiction Explanation
                    </h3>
                    <p className="text-sm text-[#171A22] leading-relaxed p-4 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md">
                      {activeConflict.contradictionExplanation}
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <h3 className="text-xs font-medium text-[#626B78] mb-1.5">
                        Historical Context
                      </h3>
                      <p className="text-xs text-[#626B78] leading-relaxed">
                        {activeConflict.historicalContext}
                      </p>
                    </div>
                    <div>
                      <h3 className="text-xs font-medium text-[#626B78] mb-1.5">
                        Related Entities
                      </h3>
                      <div className="flex flex-wrap gap-2">
                        {activeConflict.relatedEntities.map((ent) => (
                          <button
                            key={ent.id}
                            type="button"
                            onClick={() => navigate(`/graph?entityId=${encodeURIComponent(ent.id)}`)}
                            className="px-2.5 py-1 text-xs text-[#171A22] bg-[#F7F8FA] border border-[#E6E9EF] rounded hover:border-[#315EBD] hover:text-[#315EBD] transition-colors"
                          >
                            {ent.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Supporting Evidence Snippets */}
                  <div>
                    <h3 className="text-xs font-medium text-[#626B78] mb-2">
                      Supporting Evidence Audit
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {[
                        ...(activeConflict.existingFact?.evidenceSnippets || []),
                        ...(activeConflict.incomingFact?.evidenceSnippets || []),
                      ].map((ev, idx) => (
                        <div
                          key={`${ev.sourceId}-${idx}`}
                          className="p-3 border border-[#E6E9EF] rounded-md text-xs space-y-1 bg-white"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-[#171A22] truncate">
                              {ev.sourceTitle}
                            </span>
                            <span className="font-mono text-[#929AA6] shrink-0">
                              {ev.sourceId}
                            </span>
                          </div>
                          <p className="text-[#626B78] leading-snug">“{ev.excerpt}”</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Resolution Record OR Action Controls */}
                <div className="pt-5 border-t border-[#E6E9EF]">
                  {activeConflict.resolution ? (
                    <div className="p-4 bg-[#EBF6F1] border border-[#26966D]/25 rounded-md space-y-1.5">
                      <div className="flex items-center gap-2 text-xs font-semibold text-[#26966D]">
                        <CheckCircle2 className="w-4 h-4" />
                        <span>
                          Resolved via “{activeConflict.resolution.action.replace(/_/g, ' ')}”
                        </span>
                      </div>
                      <p className="text-xs text-[#171A22]">
                        {activeConflict.resolution.rationale}
                      </p>
                      <p className="text-[11px] font-mono text-[#626B78] tabular-nums">
                        Recorded by {activeConflict.resolution.resolvedBy} ·{' '}
                        {formatUtcTimestamp(activeConflict.resolution.resolvedAt)}
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <h3 className="text-xs font-semibold text-[#171A22]">
                          Resolution Actions
                        </h3>
                        <span className="text-[11px] text-[#929AA6]">
                          Explicit confirmation &amp; rationale required
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {RESOLUTION_ACTIONS.map((item) => (
                          <button
                            key={item.action}
                            type="button"
                            onClick={() => {
                              setPendingAction(item.action);
                              setValidationError(null);
                            }}
                            className={`px-3.5 py-2 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                              item.tone === 'primary'
                                ? 'bg-[#315EBD] text-white hover:bg-[#274ea1]'
                                : item.tone === 'danger'
                                  ? 'bg-white text-[#C45C62] border border-[#C45C62]/40 hover:bg-[#FAF0F1]'
                                  : 'bg-white text-[#171A22] border border-[#E6E9EF] hover:bg-[#F7F8FA]'
                            }`}
                          >
                            {item.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </>
            ) : (
              <EmptyBlock
                title="No conflict selected"
                description="Select a quarantined contradiction from the queue to compare competing facts and record an auditable resolution."
              />
            )}
          </section>
        </div>
      )}

      {/* Explicit Confirmation Dialog */}
      {pendingAction && activeConflict && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Confirm conflict resolution mutation"
        >
          <div
            className="fixed inset-0 bg-[#171A22]/30"
            onClick={() => setPendingAction(null)}
          />
          <div className="relative z-10 w-full max-w-lg bg-white border border-[#E6E9EF] rounded-md shadow-lg overflow-hidden">
            <div className="px-5 py-4 border-b border-[#E6E9EF] flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-[#C28B36]" />
                <h2 className="text-sm font-semibold text-[#171A22]">
                  Confirm Knowledge Mutation
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setPendingAction(null)}
                aria-label="Cancel confirmation"
                className="p-1 text-[#626B78] hover:text-[#171A22]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 space-y-4">
              <div className="p-3 bg-[#F7F8FA] border border-[#E6E9EF] rounded text-xs space-y-1">
                <p className="font-mono text-[#315EBD]">
                  {activeConflict.id} · Action: {pendingAction.replace(/_/g, ' ')}
                </p>
                <p className="text-[#626B78]">
                  {RESOLUTION_ACTIONS.find((a) => a.action === pendingAction)?.description}
                </p>
              </div>

              <div>
                <label htmlFor="resolve-operator" className="block text-xs font-medium text-[#171A22] mb-1">
                  Operator identity
                </label>
                <input
                  id="resolve-operator"
                  type="text"
                  value={resolvedBy}
                  onChange={(e) => setResolvedBy(e.target.value)}
                  className="w-full px-3 py-2 text-xs bg-white border border-[#E6E9EF] rounded-md text-[#171A22]"
                />
              </div>

              <div>
                <label htmlFor="resolve-rationale" className="block text-xs font-medium text-[#171A22] mb-1">
                  Audit rationale (required)
                </label>
                <textarea
                  id="resolve-rationale"
                  rows={3}
                  value={rationale}
                  onChange={(e) => setRationale(e.target.value)}
                  placeholder="Document why this claim takes precedence or why uncertainty remains..."
                  className="w-full px-3 py-2 text-xs bg-white border border-[#E6E9EF] rounded-md text-[#171A22] focus:border-[#315EBD] focus:outline-none"
                />
              </div>

              {(validationError || resolveMutation.isError) && (
                <p role="alert" className="text-xs text-[#C45C62]">
                  {validationError ||
                    (resolveMutation.error instanceof Error
                      ? resolveMutation.error.message
                      : 'Resolution failed.')}
                </p>
              )}

              <div className="pt-2 flex items-center justify-end gap-2 border-t border-[#E6E9EF]">
                <button
                  type="button"
                  onClick={() => setPendingAction(null)}
                  className="px-3.5 py-2 text-xs font-medium text-[#626B78] bg-white border border-[#E6E9EF] rounded-md"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={resolveMutation.isPending}
                  onClick={handleConfirmResolution}
                  className="px-4 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] disabled:opacity-60"
                >
                  {resolveMutation.isPending ? 'Recording mutation...' : 'Confirm & commit resolution'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
