import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, ArrowUpRight, ChevronDown, ChevronRight, Search } from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import type { PlaygroundQueryResult } from '../../types/mnemo';
import { formatPercent, formatShortDate, formatUtcTimestamp } from '../../utils/format';
import {
  CkeStateLabel,
  DemonstrationNotice,
  EmptyBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

const EXAMPLE_QUERIES = [
  'What do we currently know about MNEMO v2 Engine?',
  'What changed about MNEMO observed update latency?',
  'What did MNEMO believe last month about update latency?',
  'Which sources support LongMemEval-S?',
  'Are there conflicting facts about default encoders or clusters?',
];

export function PlaygroundPage() {
  const navigate = useNavigate();
  const [queryInput, setQueryInput] = useState('');
  const [temporalContext, setTemporalContext] = useState<'current' | 'last_month'>('current');
  const [activeResult, setActiveResult] = useState<PlaygroundQueryResult | null>(null);
  const [expandedFactIds, setExpandedFactIds] = useState<string[]>([]);

  const { data: historyData, refetch: refetchHistory } = useQuery({
    queryKey: ['playground-history'],
    queryFn: ({ signal }) => mnemoApi.getPlaygroundHistory(signal),
  });

  const queryMutation = useMutation({
    mutationFn: (payload: { query: string; temporalContext: string }) =>
      mnemoApi.runPlaygroundQuery(payload),
    onSuccess: (result) => {
      setActiveResult(result);
      setExpandedFactIds(result.supportingFacts.slice(0, 2).map((f) => f.id));
      refetchHistory();
    },
  });

  const runQuery = (text: string) => {
    const trimmed = text.trim();
    if (trimmed.length < 3) return;
    setQueryInput(trimmed);
    queryMutation.mutate({ query: trimmed, temporalContext });
  };

  const toggleExpand = (factId: string) => {
    setExpandedFactIds((prev) =>
      prev.includes(factId) ? prev.filter((id) => id !== factId) : [...prev, factId]
    );
  };

  const history = historyData?.history || [];

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Workspace / Memory Playground"
        title="Memory Playground"
        subtitle="Query MNEMO's cognitive memory graph with explicit evidence, temporal context, and conflict disclosure."
      />

      <DemonstrationNotice
        compact
        message="Memory Playground runs structured graph retrieval against the local demonstration corpus without fabricating external LLM certainty."
      />

      {/* Query Composer Bar */}
      <section aria-label="Memory query composer" className="bg-white border border-[#E6E9EF] rounded-md p-5 space-y-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runQuery(queryInput);
          }}
          className="flex flex-col sm:flex-row gap-3"
        >
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-[#929AA6] absolute left-3 top-2.5" />
            <label htmlFor="playground-query" className="sr-only">
              Ask MNEMO cognitive memory a research question
            </label>
            <input
              id="playground-query"
              type="text"
              value={queryInput}
              onChange={(e) => setQueryInput(e.target.value)}
              placeholder="Ask about entities, historical changes, supporting sources, or quarantined conflicts..."
              className="w-full pl-9 pr-3 py-2 text-sm bg-[#F7F8FA] border border-[#E6E9EF] rounded-md text-[#171A22] focus:bg-white focus:border-[#315EBD] focus:outline-none"
            />
          </div>

          <select
            aria-label="Temporal retrieval context"
            value={temporalContext}
            onChange={(e) => setTemporalContext(e.target.value as 'current' | 'last_month')}
            className="px-3 py-2 text-xs font-medium bg-white border border-[#E6E9EF] rounded-md text-[#171A22]"
          >
            <option value="current">Valid Time: Current</option>
            <option value="last_month">Temporal Comparison (30d)</option>
          </select>

          <button
            type="submit"
            disabled={queryMutation.isPending || queryInput.trim().length < 3}
            className="px-4 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] disabled:opacity-50 whitespace-nowrap"
          >
            {queryMutation.isPending ? 'Retrieving...' : 'Query memory'}
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-mono text-[#929AA6]">Examples:</span>
          {EXAMPLE_QUERIES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => runQuery(example)}
              className="px-2.5 py-1 text-xs text-[#626B78] bg-[#F7F8FA] border border-[#E6E9EF] rounded hover:border-[#315EBD] hover:text-[#315EBD] transition-colors"
            >
              {example}
            </button>
          ))}
        </div>
      </section>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        {/* Left: Query History */}
        <aside
          aria-label="Recent query history"
          className="xl:col-span-3 bg-white border border-[#E6E9EF] rounded-md overflow-hidden"
        >
          <div className="px-4 py-3 border-b border-[#E6E9EF] bg-[#F7F8FA]">
            <h2 className="text-xs font-semibold text-[#171A22]">Query History ({history.length})</h2>
          </div>
          {history.length === 0 ? (
            <p className="p-4 text-xs text-[#626B78]">
              Run an example query above to inspect retrieved cognitive facts and provenance.
            </p>
          ) : (
            <ul className="divide-y divide-[#E6E9EF] max-h-[520px] overflow-y-auto">
              {history.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => setActiveResult(item)}
                    className={`w-full text-left p-3.5 text-xs transition-colors ${
                      activeResult?.id === item.id
                        ? 'bg-[#EAF0FC]/60 text-[#315EBD]'
                        : 'hover:bg-[#F7F8FA] text-[#171A22]'
                    }`}
                  >
                    <p className="font-medium line-clamp-2">{item.query}</p>
                    <p className="text-[11px] font-mono text-[#929AA6] mt-1 tabular-nums">
                      {item.supportingFacts.length} facts · {formatUtcTimestamp(item.timestamp)}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        {/* Center: Response & Unresolved Conflicts */}
        <section
          aria-label="Cognitive memory response"
          className="xl:col-span-5 bg-white border border-[#E6E9EF] rounded-md p-5 space-y-5"
        >
          {activeResult ? (
            <>
              <div className="pb-3 border-b border-[#E6E9EF]">
                <p className="text-xs font-mono text-[#929AA6]">{activeResult.id}</p>
                <h2 className="text-base font-semibold text-[#171A22] mt-0.5">
                  {activeResult.query}
                </h2>
              </div>

              <div className="space-y-2">
                <h3 className="text-xs font-medium text-[#626B78]">Grounded Response</h3>
                <p className="text-sm text-[#171A22] leading-relaxed p-4 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md">
                  {activeResult.answer}
                </p>
              </div>

              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs p-3.5 border border-[#E6E9EF] rounded-md bg-white">
                <div>
                  <dt className="text-[#929AA6]">Retrieval method</dt>
                  <dd className="font-medium text-[#171A22] mt-0.5">
                    {activeResult.retrievalMethod}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#929AA6]">Temporal context</dt>
                  <dd className="font-medium text-[#171A22] mt-0.5">
                    {activeResult.temporalContext}
                  </dd>
                </div>
                <div className="sm:col-span-2 pt-2 border-t border-[#E6E9EF]">
                  <dt className="text-[#929AA6]">Heuristic confidence indicator</dt>
                  <dd className="mt-0.5 flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-[#171A22] tabular-nums">
                      {formatPercent(activeResult.confidenceScore)} mean supporting fact score
                    </span>
                    <span className="text-[11px] font-mono text-[#626B78]">
                      {activeResult.confidenceCalibrated
                        ? 'Empirically calibrated'
                        : 'Uncalibrated heuristic (not probability)'}
                    </span>
                  </dd>
                </div>
              </dl>

              {/* Unresolved Conflicts Disclosure */}
              {activeResult.unresolvedConflicts.length > 0 && (
                <div className="p-4 bg-[#FAF0F1] border border-[#C45C62]/30 rounded-md space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-[#C45C62]">
                      <AlertTriangle className="w-4 h-4" />
                      <span>
                        {activeResult.unresolvedConflicts.length} Unresolved Conflict(s) Detected
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => navigate('/conflicts')}
                      className="text-xs font-medium text-[#C45C62] hover:underline"
                    >
                      Open Observatory
                    </button>
                  </div>
                  <ul className="space-y-1.5 text-xs text-[#171A22]">
                    {activeResult.unresolvedConflicts.map((c) => (
                      <li key={c.id}>
                        <span className="font-mono font-medium">{c.id}:</span>{' '}
                        {c.contradictionExplanation}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Source References */}
              <div className="pt-3 border-t border-[#E6E9EF] space-y-2">
                <h3 className="text-xs font-medium text-[#626B78]">
                  Source References ({activeResult.sourceReferences.length})
                </h3>
                <ul className="divide-y divide-[#E6E9EF] border border-[#E6E9EF] rounded-md">
                  {activeResult.sourceReferences.map((src) => (
                    <li
                      key={src.sourceId}
                      className="p-3 flex items-center justify-between gap-3 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="font-medium text-[#171A22] truncate">{src.title}</p>
                        <p className="font-mono text-[11px] text-[#929AA6] truncate">
                          {src.sourceId} · {src.origin} · reliability {src.reliabilityScore.toFixed(2)}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          navigate(`/sources?sourceId=${encodeURIComponent(src.sourceId)}`)
                        }
                        className="text-[#315EBD] hover:underline shrink-0 inline-flex items-center gap-0.5"
                      >
                        Source
                        <ArrowUpRight className="w-3 h-3" />
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            </>
          ) : (
            <EmptyBlock
              title="Ready to query cognitive memory"
              description="Submit a question or pick one of the research query examples to inspect retrieved structured facts, provenance, and active conflicts."
            />
          )}
        </section>

        {/* Right: Retrieved Knowledge & Expandable Evidence Panel */}
        <section
          aria-label="Retrieved supporting facts"
          className="xl:col-span-4 bg-white border border-[#E6E9EF] rounded-md p-5 space-y-3"
        >
          <div className="pb-3 border-b border-[#E6E9EF]">
            <h2 className="text-xs font-semibold text-[#171A22]">
              Retrieved Knowledge ({activeResult?.supportingFacts.length || 0})
            </h2>
            <p className="text-xs text-[#626B78] mt-0.5">
              Expand any supporting fact to verify validity bounds or jump to the graph.
            </p>
          </div>

          {!activeResult ? (
            <p className="text-xs text-[#626B78] py-4">
              Supporting facts and evidence excerpts will appear here after running a query.
            </p>
          ) : (
            <ul className="space-y-2.5">
              {activeResult.supportingFacts.map((fact) => {
                const expanded = expandedFactIds.includes(fact.id);
                return (
                  <li
                    key={fact.id}
                    className="border border-[#E6E9EF] rounded-md bg-white overflow-hidden"
                  >
                    <button
                      type="button"
                      onClick={() => toggleExpand(fact.id)}
                      aria-expanded={expanded}
                      className="w-full text-left p-3 hover:bg-[#F7F8FA] flex items-start justify-between gap-2"
                    >
                      <div className="space-y-1 min-w-0">
                        <div className="flex items-center gap-2 text-[11px]">
                          <span className="font-mono text-[#315EBD]">{fact.id}</span>
                          <CkeStateLabel state={fact.ckeState} compact />
                        </div>
                        <p className="text-xs font-medium text-[#171A22] leading-snug">
                          {fact.statement}
                        </p>
                      </div>
                      {expanded ? (
                        <ChevronDown className="w-4 h-4 text-[#929AA6] shrink-0 mt-0.5" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-[#929AA6] shrink-0 mt-0.5" />
                      )}
                    </button>

                    {expanded && (
                      <div className="px-3 pb-3 pt-2 border-t border-[#E6E9EF] bg-[#F7F8FA] space-y-2 text-xs">
                        <div className="flex items-center justify-between font-mono text-[11px] text-[#626B78] tabular-nums">
                          <span>Status: {fact.status}</span>
                          <span>Conf: {formatPercent(fact.confidence)}</span>
                        </div>
                        <p className="font-mono text-[11px] text-[#626B78] tabular-nums">
                          Valid: {formatShortDate(fact.validFrom)} → {formatShortDate(fact.validTo)}
                        </p>
                        {fact.evidenceSnippets[0] && (
                          <p className="text-[#626B78] leading-snug">
                            “{fact.evidenceSnippets[0].excerpt}”
                          </p>
                        )}
                        <button
                          type="button"
                          onClick={() => navigate(`/graph?factId=${encodeURIComponent(fact.id)}`)}
                          className="inline-flex items-center gap-1 text-[#315EBD] font-medium hover:underline"
                        >
                          Open fact in Knowledge Graph
                          <ArrowUpRight className="w-3 h-3" />
                        </button>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
