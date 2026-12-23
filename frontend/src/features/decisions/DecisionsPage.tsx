import { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { ArrowUpDown, Download, ExternalLink, Search } from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import type { CKEDecision, CKEState } from '../../types/mnemo';
import {
  downloadTextFile,
  formatPercent,
  formatUtcTimestamp,
  toCsv,
} from '../../utils/format';
import {
  CkeStateLabel,
  DemonstrationNotice,
  EmptyBlock,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

const PAGE_SIZE = 8;

export function DecisionsPage() {
  const [searchParams] = useSearchParams();
  const openDecisionInspector = useUiStore((s) => s.openDecisionInspector);

  const [stateFilter, setStateFilter] = useState<'all' | CKEState>('all');
  const [range, setRange] = useState<'24h' | '7d' | '30d' | 'all'>('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [sortBy, setSortBy] = useState<'timestamp' | 'confidence'>('timestamp');
  const [sortAsc, setSortAsc] = useState(false);
  const [page, setPage] = useState(1);
  const [selectedDecision, setSelectedDecision] = useState<CKEDecision | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['decisions', stateFilter, range, searchTerm],
    queryFn: ({ signal }) =>
      mnemoApi.getDecisions(
        {
          state: stateFilter,
          range,
          q: searchTerm || undefined,
        },
        signal
      ),
  });

  useEffect(() => {
    const paramId = searchParams.get('decisionId');
    if (paramId && data?.decisions) {
      const match = data.decisions.find((d) => d.id === paramId);
      if (match) setSelectedDecision(match);
    } else if (!selectedDecision && data?.decisions.length) {
      setSelectedDecision(data.decisions[0]);
    }
  }, [searchParams, data, selectedDecision]);

  const sortedDecisions = useMemo(() => {
    const list = [...(data?.decisions || [])];
    list.sort((a, b) => {
      const diff =
        sortBy === 'confidence'
          ? a.confidence - b.confidence
          : Date.parse(a.timestamp) - Date.parse(b.timestamp);
      return sortAsc ? diff : -diff;
    });
    return list;
  }, [data, sortBy, sortAsc]);

  const totalPages = Math.max(1, Math.ceil(sortedDecisions.length / PAGE_SIZE));
  const pagedDecisions = sortedDecisions.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const handleExportCsv = () => {
    const rows = sortedDecisions.map((d) => ({
      decision_id: d.id,
      incoming_fact_id: d.incomingFactId,
      incoming_statement: d.incomingStatement,
      cke_state: d.ckeState,
      confidence: d.confidence,
      semantic_similarity: d.semanticSimilarity,
      contradiction_score: d.contradictionScore,
      source: d.sourceOrigin,
      status: d.status,
      policy_rule: d.policyRule,
      timestamp: d.timestamp,
    }));
    downloadTextFile('mnemo-cke-decisions.csv', toCsv(rows), 'text/csv;charset=utf-8');
  };

  const handleExportJson = () => {
    downloadTextFile(
      'mnemo-cke-decisions.json',
      JSON.stringify(sortedDecisions, null, 2),
      'application/json'
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Cognition / CKE Decisions"
        title="CKE Decision Center"
        subtitle="Understand why knowledge changes."
        actions={
          <>
            <button
              type="button"
              onClick={handleExportCsv}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA]"
            >
              <Download className="w-3.5 h-3.5 text-[#626B78]" />
              Export CSV
            </button>
            <button
              type="button"
              onClick={handleExportJson}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA]"
            >
              <Download className="w-3.5 h-3.5 text-[#626B78]" />
              Export JSON
            </button>
          </>
        }
      />

      {data?.dataMode === 'demonstration' && <DemonstrationNotice compact />}

      {/* Distribution Strip across 4 CKE states */}
      {data && (
        <section
          aria-label="CKE classification distribution"
          className="bg-[#E6E9EF] border border-[#E6E9EF] rounded-md overflow-hidden grid grid-cols-2 lg:grid-cols-4 gap-[1px]"
        >
          {(['novel', 'reinforcing', 'superseding', 'contested'] as const).map((st) => {
            const count = data.distribution[st];
            const active = stateFilter === st;
            return (
              <button
                key={st}
                type="button"
                onClick={() => {
                  setStateFilter((prev) => (prev === st ? 'all' : st));
                  setPage(1);
                }}
                className={`p-4 text-left transition-colors ${
                  active ? 'bg-[#EAF0FC]' : 'bg-white hover:bg-[#F7F8FA]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <CkeStateLabel state={st} />
                  {active && (
                    <span className="text-[11px] font-mono text-[#315EBD]">Filtered</span>
                  )}
                </div>
                <p className="text-2xl font-mono font-semibold text-[#171A22] tabular-nums mt-2">
                  {count}
                </p>
              </button>
            );
          })}
        </section>
      )}

      {/* Filters & Search Bar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-[#929AA6] absolute left-3 top-2.5" />
          <label htmlFor="decision-search" className="sr-only">
            Search decisions by ID, fact, policy rule, or source
          </label>
          <input
            id="decision-search"
            type="text"
            value={searchTerm}
            onChange={(e) => {
              setSearchTerm(e.target.value);
              setPage(1);
            }}
            placeholder="Search decision ID, proposition, policy rule, or source..."
            className="w-full pl-9 pr-3 py-2 text-xs bg-white border border-[#E6E9EF] rounded-md text-[#171A22] focus:border-[#315EBD] focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <div role="group" aria-label="Time range filter" className="inline-flex p-0.5 bg-[#F0F2F5] rounded-md">
            {(
              [
                { id: '24h', label: '24h' },
                { id: '7d', label: '7d' },
                { id: '30d', label: '30d' },
                { id: 'all', label: 'All time' },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => {
                  setRange(opt.id);
                  setPage(1);
                }}
                className={`px-2.5 py-1 text-xs font-medium rounded transition-colors ${
                  range === opt.id
                    ? 'bg-white text-[#171A22] shadow-xs'
                    : 'text-[#626B78] hover:text-[#171A22]'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {stateFilter !== 'all' && (
            <button
              type="button"
              onClick={() => setStateFilter('all')}
              className="px-2.5 py-1.5 text-xs text-[#315EBD] hover:underline"
            >
              Clear state filter
            </button>
          )}
        </div>
      </div>

      {isLoading && <LoadingBlock rows={6} />}
      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to load CKE decisions.'}
          onRetry={() => refetch()}
        />
      )}

      {data && (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Decision History Table */}
          <div className="xl:col-span-8 bg-white border border-[#E6E9EF] rounded-md overflow-hidden">
            {pagedDecisions.length === 0 ? (
              <EmptyBlock
                title="No CKE decisions match these filters"
                description="Broaden your time range or clear the search query to inspect historical evolution decisions."
              />
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-[#E6E9EF] bg-[#F7F8FA] text-[11px] font-mono text-[#626B78]">
                        <th className="py-2.5 px-3 font-medium">Decision ID</th>
                        <th className="py-2.5 px-3 font-medium">Incoming fact</th>
                        <th className="py-2.5 px-3 font-medium">State</th>
                        <th className="py-2.5 px-3 font-medium">
                          <button
                            type="button"
                            onClick={() => {
                              if (sortBy === 'confidence') setSortAsc((v) => !v);
                              else {
                                setSortBy('confidence');
                                setSortAsc(false);
                              }
                            }}
                            className="inline-flex items-center gap-1 hover:text-[#171A22]"
                          >
                            Conf.
                            <ArrowUpDown className="w-3 h-3" />
                          </button>
                        </th>
                        <th className="py-2.5 px-3 font-medium">Status</th>
                        <th className="py-2.5 px-3 font-medium text-right">
                          <button
                            type="button"
                            onClick={() => {
                              if (sortBy === 'timestamp') setSortAsc((v) => !v);
                              else {
                                setSortBy('timestamp');
                                setSortAsc(false);
                              }
                            }}
                            className="inline-flex items-center gap-1 hover:text-[#171A22]"
                          >
                            Time
                            <ArrowUpDown className="w-3 h-3" />
                          </button>
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E6E9EF] text-xs">
                      {pagedDecisions.map((dec) => {
                        const isSelected = selectedDecision?.id === dec.id;
                        return (
                          <tr
                            key={dec.id}
                            className={`transition-colors ${
                              isSelected ? 'bg-[#EAF0FC]/50' : 'hover:bg-[#F7F8FA]'
                            }`}
                          >
                            <td className="py-3 px-3 font-mono whitespace-nowrap">
                              <button
                                type="button"
                                onClick={() => setSelectedDecision(dec)}
                                className="text-[#315EBD] font-medium hover:underline"
                              >
                                {dec.id}
                              </button>
                            </td>
                            <td className="py-3 px-3 text-[#171A22] max-w-[190px]">
                              <button
                                type="button"
                                onClick={() => setSelectedDecision(dec)}
                                className="text-left truncate block w-full"
                                title={dec.incomingStatement}
                              >
                                {dec.incomingStatement}
                              </button>
                            </td>
                            <td className="py-3 px-3 whitespace-nowrap">
                              <CkeStateLabel state={dec.ckeState} compact />
                            </td>
                            <td className="py-3 px-3 font-mono tabular-nums text-[#171A22] whitespace-nowrap">
                              {formatPercent(dec.confidence)}
                            </td>
                            <td className="py-3 px-3 capitalize text-[#626B78] whitespace-nowrap">
                              {dec.status.replace('_', ' ')}
                            </td>
                            <td className="py-3 px-3 font-mono text-[#929AA6] text-right tabular-nums whitespace-nowrap">
                              {dec.timestamp.slice(5, 16).replace('T', ' ')}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {/* Pagination */}
                <div className="px-4 py-2.5 border-t border-[#E6E9EF] bg-[#F7F8FA] flex items-center justify-between text-xs text-[#626B78]">
                  <span className="font-mono tabular-nums">
                    Page {page} of {totalPages} · {sortedDecisions.length} decisions
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      className="px-2.5 py-1 bg-white border border-[#E6E9EF] rounded disabled:opacity-50"
                    >
                      Previous
                    </button>
                    <button
                      type="button"
                      disabled={page >= totalPages}
                      onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                      className="px-2.5 py-1 bg-white border border-[#E6E9EF] rounded disabled:opacity-50"
                    >
                      Next
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Side-by-Side Decision Comparison & Inspector Preview */}
          <section
            aria-label="Selected decision comparison"
            className="xl:col-span-4 bg-white border border-[#E6E9EF] rounded-md p-5 space-y-5"
          >
            {selectedDecision ? (
              <>
                <div className="flex items-start justify-between gap-3 pb-4 border-b border-[#E6E9EF]">
                  <div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="font-mono font-medium text-[#315EBD]">
                        {selectedDecision.id}
                      </span>
                      <span aria-hidden="true" className="text-[#929AA6]">
                        ·
                      </span>
                      <CkeStateLabel state={selectedDecision.ckeState} compact />
                    </div>
                    <h2 className="text-sm font-semibold text-[#171A22] mt-1">
                      {selectedDecision.ckeState === 'superseding'
                        ? 'Supersession Comparison (Old vs New)'
                        : selectedDecision.ckeState === 'reinforcing'
                          ? 'Reinforcement Evidence Attachment'
                          : selectedDecision.ckeState === 'contested'
                            ? 'Contested Claims & Source Split'
                            : 'Novel Admission Verification'}
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => openDecisionInspector(selectedDecision.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-[#315EBD] bg-[#EAF0FC] rounded-md hover:bg-[#dce7fa] whitespace-nowrap shrink-0"
                  >
                    Full 10-part record
                    <ExternalLink className="w-3 h-3" />
                  </button>
                </div>

                {/* State-Specific Comparison Block */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="p-3.5 border border-[#E6E9EF] rounded-md bg-[#F7F8FA]">
                    <p className="text-[11px] font-mono text-[#929AA6]">
                      {selectedDecision.ckeState === 'superseding'
                        ? 'PRIOR FACT (CLOSED)'
                        : selectedDecision.ckeState === 'novel'
                          ? 'NEAREST EXISTING CANDIDATE'
                          : 'EXISTING ACTIVE FACT'}
                    </p>
                    <p className="text-xs font-medium text-[#171A22] mt-1.5 leading-relaxed">
                      {selectedDecision.existingStatement ||
                        'No sufficiently matching proposition exceeded the novelty similarity ceiling.'}
                    </p>
                  </div>
                  <div className="p-3.5 border border-[#E6E9EF] rounded-md bg-white">
                    <p className="text-[11px] font-mono text-[#315EBD]">
                      {selectedDecision.ckeState === 'reinforcing'
                        ? 'NEWLY ATTACHED EVIDENCE'
                        : 'INCOMING PROPOSITION'}
                    </p>
                    <p className="text-xs font-medium text-[#171A22] mt-1.5 leading-relaxed">
                      {selectedDecision.incomingStatement}
                    </p>
                  </div>
                </div>

                {/* Quantitative Semantic Comparison */}
                <div className="grid grid-cols-3 gap-3 p-3.5 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md text-xs">
                  <div>
                    <p className="text-[#929AA6]">Similarity</p>
                    <p className="font-mono font-semibold text-[#171A22] tabular-nums mt-0.5">
                      {selectedDecision.semanticSimilarity.toFixed(2)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[#929AA6]">Contradiction</p>
                    <p className="font-mono font-semibold text-[#171A22] tabular-nums mt-0.5">
                      {selectedDecision.contradictionScore.toFixed(2)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[#929AA6]">Policy</p>
                    <p className="font-mono font-medium text-[#171A22] mt-0.5">
                      {selectedDecision.policyRule}
                    </p>
                  </div>
                </div>

                {/* Auditable Rationale */}
                <div>
                  <h3 className="text-xs font-medium text-[#626B78] mb-1.5">
                    Structured Policy Rationale
                  </h3>
                  <p className="text-xs text-[#171A22] leading-relaxed">
                    {selectedDecision.rationale}
                  </p>
                </div>

                {/* Graph Mutation Summary */}
                <div className="pt-3 border-t border-[#E6E9EF] space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-medium text-[#171A22]">
                      {selectedDecision.proposedMutation.operation}
                    </span>
                    <span className="font-mono text-[#929AA6] tabular-nums">
                      {formatUtcTimestamp(selectedDecision.timestamp)}
                    </span>
                  </div>
                  <p className="text-xs text-[#626B78]">
                    {selectedDecision.proposedMutation.summary}
                  </p>
                </div>
              </>
            ) : (
              <EmptyBlock
                title="Select a decision"
                description="Choose any row from the decision history table to inspect semantic similarity, policy rationale, and executed mutations."
              />
            )}
          </section>
        </div>
      )}
    </div>
  );
}
