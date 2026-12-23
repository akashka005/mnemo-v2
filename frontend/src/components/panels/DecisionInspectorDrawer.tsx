import { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowUpRight, X } from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { formatPercent, formatUtcTimestamp } from '../../utils/format';
import { CkeStateLabel, ErrorBlock, LoadingBlock } from '../ui/CkePrimitives';

export function DecisionInspectorDrawer() {
  const inspectedDecisionId = useUiStore((s) => s.inspectedDecisionId);
  const closeDecisionInspector = useUiStore((s) => s.closeDecisionInspector);
  const navigate = useNavigate();

  useEffect(() => {
    if (!inspectedDecisionId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeDecisionInspector();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [inspectedDecisionId, closeDecisionInspector]);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['decision', inspectedDecisionId],
    queryFn: ({ signal }) => mnemoApi.getDecisionById(inspectedDecisionId!, signal),
    enabled: Boolean(inspectedDecisionId),
  });

  return (
    <AnimatePresence>
      {inspectedDecisionId && (
        <div
          className="fixed inset-0 z-50 flex justify-end"
          role="dialog"
          aria-modal="true"
          aria-label={`Decision inspector for ${inspectedDecisionId}`}
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16 }}
            onClick={closeDecisionInspector}
            className="fixed inset-0 bg-[#171A22]/25"
          />
          <motion.aside
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="relative z-10 w-full max-w-2xl bg-white border-l border-[#E6E9EF] h-full overflow-y-auto flex flex-col"
          >
            <div className="sticky top-0 z-10 bg-white border-b border-[#E6E9EF] px-6 py-4 flex items-center justify-between gap-4">
              <div className="min-w-0">
                <p className="text-xs font-mono text-[#929AA6]">{inspectedDecisionId}</p>
                <h2 className="text-base font-semibold text-[#171A22] truncate">
                  CKE Decision Inspection Record
                </h2>
              </div>
              <button
                type="button"
                onClick={closeDecisionInspector}
                aria-label="Close decision inspector"
                className="p-2 rounded-md text-[#626B78] hover:text-[#171A22] hover:bg-[#F0F2F5] transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-6 space-y-6 flex-1">
              {isLoading && <LoadingBlock rows={6} />}
              {error && (
                <ErrorBlock
                  message={error instanceof Error ? error.message : 'Failed to load decision details.'}
                  onRetry={() => refetch()}
                />
              )}
              {data && (
                <>
                  {/* 5. CKE Classification summary strip */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pb-5 border-b border-[#E6E9EF]">
                    <div>
                      <p className="text-xs text-[#929AA6]">Classification</p>
                      <div className="mt-1">
                        <CkeStateLabel state={data.decision.ckeState} />
                      </div>
                    </div>
                    <div>
                      <p className="text-xs text-[#929AA6]">Confidence</p>
                      <p className="mt-1 text-sm font-mono font-medium text-[#171A22] tabular-nums">
                        {formatPercent(data.decision.confidence)}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs text-[#929AA6]">Policy Rule</p>
                      <p className="mt-1 text-xs font-mono text-[#171A22]">
                        {data.decision.policyRule}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs text-[#929AA6]">Status</p>
                      <p className="mt-1 text-sm font-medium text-[#171A22] capitalize">
                        {data.decision.status.replace('_', ' ')}
                      </p>
                    </div>
                  </div>

                  {/* 1 & 2. Incoming vs Existing Comparison */}
                  <section aria-labelledby="sec-comparison">
                    <h3 id="sec-comparison" className="text-xs font-medium text-[#626B78] mb-3">
                      1–2. Incoming Knowledge &amp; Existing Matching Knowledge
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <div className="p-4 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md">
                        <p className="text-xs font-mono text-[#929AA6]">
                          Incoming · {data.decision.incomingFactId}
                        </p>
                        <p className="text-sm font-medium text-[#171A22] mt-1.5">
                          {data.decision.incomingStatement}
                        </p>
                        <p className="text-xs font-mono text-[#626B78] mt-2">
                          ({data.decision.incomingTriple.subject}) —[{data.decision.incomingTriple.predicate}]→ ({data.decision.incomingTriple.object})
                        </p>
                      </div>
                      <div className="p-4 bg-white border border-[#E6E9EF] rounded-md">
                        <p className="text-xs font-mono text-[#929AA6]">
                          Existing · {data.decision.existingFactId || 'None matched'}
                        </p>
                        {data.decision.existingStatement ? (
                          <p className="text-sm font-medium text-[#171A22] mt-1.5">
                            {data.decision.existingStatement}
                          </p>
                        ) : (
                          <p className="text-sm text-[#626B78] mt-1.5">
                            No existing fact exceeded the semantic matching threshold; admitted as novel knowledge.
                          </p>
                        )}
                      </div>
                    </div>
                  </section>

                  {/* 4. Semantic Comparison */}
                  <section aria-labelledby="sec-semantic">
                    <h3 id="sec-semantic" className="text-xs font-medium text-[#626B78] mb-3">
                      3–4. Semantic &amp; Temporal Comparison
                    </h3>
                    <div className="grid grid-cols-3 gap-4 p-4 border border-[#E6E9EF] rounded-md bg-white">
                      <div>
                        <p className="text-xs text-[#929AA6]">Semantic Similarity</p>
                        <p className="text-base font-mono font-semibold text-[#171A22] tabular-nums mt-0.5">
                          {data.decision.semanticSimilarity.toFixed(2)}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-[#929AA6]">Contradiction Score</p>
                        <p className="text-base font-mono font-semibold text-[#171A22] tabular-nums mt-0.5">
                          {data.decision.contradictionScore.toFixed(2)}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-[#929AA6]">Temporal Overlap</p>
                        <p className="text-sm font-mono font-medium text-[#171A22] capitalize mt-1">
                          {data.decision.temporalOverlap}
                        </p>
                      </div>
                    </div>
                  </section>

                  {/* 6. Auditable Decision Rationale */}
                  <section aria-labelledby="sec-rationale">
                    <h3 id="sec-rationale" className="text-xs font-medium text-[#626B78] mb-2">
                      5–6. Policy Explanation &amp; Decision Rationale
                    </h3>
                    <p className="text-sm leading-relaxed text-[#171A22] p-4 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md">
                      {data.decision.rationale}
                    </p>
                  </section>

                  {/* 3. Evidence Considered */}
                  <section aria-labelledby="sec-evidence">
                    <h3 id="sec-evidence" className="text-xs font-medium text-[#626B78] mb-2">
                      Evidence Considered ({data.decision.evidenceConsidered.length})
                    </h3>
                    <div className="divide-y divide-[#E6E9EF] border border-[#E6E9EF] rounded-md">
                      {data.decision.evidenceConsidered.map((ev, idx) => (
                        <div key={`${ev.sourceId}-${idx}`} className="p-3.5 bg-white">
                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="font-medium text-[#171A22]">{ev.label}</span>
                            <span className="font-mono text-[#626B78] tabular-nums">
                              {ev.sourceId} · weight {ev.weight.toFixed(2)}
                            </span>
                          </div>
                          <p className="text-xs text-[#626B78] mt-1.5 leading-relaxed">
                            “{ev.excerpt}”
                          </p>
                        </div>
                      ))}
                    </div>
                  </section>

                  {/* 7 & 8. Proposed & Executed Graph Mutations */}
                  <section aria-labelledby="sec-mutations">
                    <h3 id="sec-mutations" className="text-xs font-medium text-[#626B78] mb-2">
                      7–8. Proposed &amp; Executed Graph Mutation
                    </h3>
                    <div className="space-y-3">
                      <div className="p-3.5 border border-[#E6E9EF] rounded-md bg-white">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-mono font-medium text-[#171A22]">
                            Proposed: {data.decision.proposedMutation.operation}
                          </span>
                          <span className="font-mono text-[#626B78]">
                            Target {data.decision.proposedMutation.targetFactId}
                          </span>
                        </div>
                        <p className="text-xs text-[#626B78] mt-1">
                          {data.decision.proposedMutation.summary}
                        </p>
                        <pre className="mt-2.5 p-2.5 bg-[#F7F8FA] border border-[#E6E9EF] rounded text-[11px] font-mono text-[#171A22] overflow-x-auto">
                          {data.decision.proposedMutation.cypherPreview}
                        </pre>
                      </div>
                      {data.decision.executedMutation && (
                        <div className="p-3.5 border border-[#E6E9EF] rounded-md bg-[#F7F8FA]">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-mono font-medium text-[#26966D]">
                              Executed: {data.decision.executedMutation.operation}
                            </span>
                            <span className="font-mono text-[#626B78] tabular-nums">
                              {formatUtcTimestamp(data.decision.executedMutation.executedAt)}
                            </span>
                          </div>
                          <p className="text-xs text-[#171A22] mt-1">
                            {data.decision.executedMutation.summary}
                          </p>
                        </div>
                      )}
                    </div>
                  </section>

                  {/* 9. Provenance & Navigation */}
                  <section aria-labelledby="sec-provenance">
                    <h3 id="sec-provenance" className="text-xs font-medium text-[#626B78] mb-2">
                      9. Provenance
                    </h3>
                    <div className="p-3.5 border border-[#E6E9EF] rounded-md bg-white flex flex-wrap items-center justify-between gap-3">
                      <div className="text-xs space-y-0.5">
                        <p className="font-medium text-[#171A22]">
                          {data.source?.title || data.decision.sourceOrigin}
                        </p>
                        <p className="font-mono text-[#626B78]">
                          {data.decision.sourceId} · {data.decision.sourceOrigin} ·{' '}
                          {formatUtcTimestamp(data.decision.timestamp)}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            closeDecisionInspector();
                            navigate(`/sources?sourceId=${encodeURIComponent(data.decision.sourceId)}`);
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium text-[#315EBD] bg-[#EAF0FC] rounded-md hover:bg-[#dce7fa] transition-colors whitespace-nowrap"
                        >
                          View provenance
                          <ArrowUpRight className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            closeDecisionInspector();
                            navigate(`/graph?factId=${encodeURIComponent(data.decision.incomingFactId)}`);
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium text-[#171A22] bg-[#F7F8FA] border border-[#E6E9EF] rounded-md hover:bg-[#F0F2F5] transition-colors whitespace-nowrap"
                        >
                          Inspect in graph
                        </button>
                      </div>
                    </div>
                  </section>

                  {/* 10. Historical Audit Record */}
                  <section aria-labelledby="sec-audit">
                    <h3 id="sec-audit" className="text-xs font-medium text-[#626B78] mb-2">
                      10. Historical Record
                    </h3>
                    <ol className="divide-y divide-[#E6E9EF] border border-[#E6E9EF] rounded-md bg-white">
                      {data.decision.historicalRecord.map((entry, idx) => (
                        <li key={idx} className="p-3 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                          <div>
                            <span className="font-mono font-medium text-[#171A22]">{entry.action}</span>
                            <span className="text-[#929AA6] mx-1.5">·</span>
                            <span className="text-[#626B78]">{entry.note}</span>
                          </div>
                          <span className="font-mono text-[#929AA6] tabular-nums shrink-0">
                            {entry.actor} · {formatUtcTimestamp(entry.timestamp)}
                          </span>
                        </li>
                      ))}
                    </ol>
                  </section>
                </>
              )}
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
