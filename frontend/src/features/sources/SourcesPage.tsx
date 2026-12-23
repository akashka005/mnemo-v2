import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, ArrowUpRight, Plus } from 'lucide-react';
import { mnemoApi, type EnrichedSource } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { formatPercent, formatUtcTimestamp } from '../../utils/format';
import {
  CkeStateLabel,
  DemonstrationNotice,
  EmptyBlock,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

export function SourcesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const setIngestModalOpen = useUiStore((s) => s.setIngestModalOpen);
  const [selectedId, setSelectedId] = useState<string | null>(searchParams.get('sourceId'));

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['sources'],
    queryFn: ({ signal }) => mnemoApi.getSources(signal),
  });

  useEffect(() => {
    const p = searchParams.get('sourceId');
    if (p) setSelectedId(p);
    else if (!selectedId && data?.sources.length) setSelectedId(data.sources[0].id);
  }, [searchParams, data, selectedId]);

  const activeSource: EnrichedSource | null =
    data?.sources.find((s) => s.id === selectedId) || data?.sources[0] || null;

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="System / Sources"
        title="Sources & Provenance"
        subtitle="Audit source reliability, extraction status, failure diagnostics, and fact-to-source lineage."
        actions={
          <button
            type="button"
            onClick={() => setIngestModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] transition-colors whitespace-nowrap"
          >
            <Plus className="w-3.5 h-3.5" />
            Ingest source
          </button>
        }
      />

      {data?.dataMode === 'demonstration' && <DemonstrationNotice compact />}

      {isLoading && <LoadingBlock rows={5} />}
      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to load source registry.'}
          onRetry={() => refetch()}
        />
      )}

      {data && (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Source Table */}
          <section
            aria-label="Ingested sources table"
            className="xl:col-span-7 bg-white border border-[#E6E9EF] rounded-md overflow-hidden"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#E6E9EF] bg-[#F7F8FA] font-mono text-[11px] text-[#626B78]">
                    <th className="py-2.5 px-3.5 font-medium">Source ID</th>
                    <th className="py-2.5 px-3.5 font-medium">Title &amp; Origin</th>
                    <th className="py-2.5 px-3.5 font-medium">Type</th>
                    <th className="py-2.5 px-3.5 font-medium">Status</th>
                    <th className="py-2.5 px-3.5 font-medium text-right">Facts</th>
                    <th className="py-2.5 px-3.5 font-medium text-right">Reliability</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E6E9EF]">
                  {data.sources.map((src) => {
                    const selected = activeSource?.id === src.id;
                    return (
                      <tr
                        key={src.id}
                        className={`transition-colors ${
                          selected ? 'bg-[#EAF0FC]/50' : 'hover:bg-[#F7F8FA]'
                        }`}
                      >
                        <td className="py-3 px-3.5 font-mono whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedId(src.id);
                              setSearchParams({ sourceId: src.id });
                            }}
                            className="text-[#315EBD] font-medium hover:underline"
                          >
                            {src.id}
                          </button>
                        </td>
                        <td className="py-3 px-3.5 max-w-[240px]">
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedId(src.id);
                              setSearchParams({ sourceId: src.id });
                            }}
                            className="text-left block w-full"
                          >
                            <p className="font-medium text-[#171A22] truncate">{src.title}</p>
                            <p className="font-mono text-[11px] text-[#929AA6] truncate">
                              {src.origin}
                            </p>
                          </button>
                        </td>
                        <td className="py-3 px-3.5 capitalize text-[#626B78] whitespace-nowrap">
                          {src.type}
                        </td>
                        <td className="py-3 px-3.5 whitespace-nowrap">
                          <span
                            className={`font-mono text-[11px] capitalize ${
                              src.extractionStatus === 'completed'
                                ? 'text-[#26966D]'
                                : src.extractionStatus === 'failed'
                                  ? 'text-[#C45C62]'
                                  : 'text-[#C28B36]'
                            }`}
                          >
                            {src.extractionStatus}
                          </span>
                        </td>
                        <td className="py-3 px-3.5 font-mono text-right tabular-nums text-[#171A22]">
                          {src.facts.length}
                        </td>
                        <td className="py-3 px-3.5 font-mono text-right tabular-nums text-[#626B78]">
                          {formatPercent(src.reliabilityScore)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* Source Inspector */}
          <aside
            aria-label="Selected source provenance inspector"
            className="xl:col-span-5 bg-white border border-[#E6E9EF] rounded-md p-5 space-y-4"
          >
            {activeSource ? (
              <>
                <div className="pb-3 border-b border-[#E6E9EF]">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono text-[#315EBD] font-medium">
                      {activeSource.id}
                    </span>
                    <span className="font-mono text-[#929AA6] capitalize">
                      {activeSource.type} · {activeSource.reliabilityTier.replace(/_/g, ' ')}
                    </span>
                  </div>
                  <h2 className="text-base font-semibold text-[#171A22] mt-1">
                    {activeSource.title}
                  </h2>
                  <p className="text-xs font-mono text-[#626B78] mt-0.5 break-all">
                    {activeSource.origin}
                  </p>
                </div>

                <dl className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <dt className="text-[#929AA6]">Ingested timestamp</dt>
                    <dd className="font-mono text-[#171A22] tabular-nums mt-0.5">
                      {formatUtcTimestamp(activeSource.ingestedAt)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#929AA6]">Ingested by</dt>
                    <dd className="font-mono text-[#171A22] mt-0.5 truncate">
                      {activeSource.ingestedBy}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#929AA6]">Reliability score</dt>
                    <dd className="font-mono text-[#171A22] tabular-nums mt-0.5">
                      {formatPercent(activeSource.reliabilityScore)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#929AA6]">Extraction status</dt>
                    <dd className="font-mono capitalize text-[#171A22] mt-0.5">
                      {activeSource.extractionStatus}
                    </dd>
                  </div>
                </dl>

                {activeSource.failureDetail && (
                  <div
                    role="alert"
                    className="p-3.5 bg-[#FAF0F1] border border-[#C45C62]/30 rounded-md flex items-start gap-2.5 text-xs"
                  >
                    <AlertCircle className="w-4 h-4 text-[#C45C62] shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-[#C45C62]">Extraction failure detail</p>
                      <p className="text-[#171A22] mt-1 font-mono leading-relaxed">
                        {activeSource.failureDetail}
                      </p>
                    </div>
                  </div>
                )}

                <div>
                  <h3 className="text-xs font-medium text-[#626B78] mb-1.5">Source Excerpt</h3>
                  <p className="text-xs text-[#171A22] p-3 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md leading-relaxed">
                    {activeSource.rawPreview}
                  </p>
                </div>

                <div className="pt-3 border-t border-[#E6E9EF] space-y-2">
                  <h3 className="text-xs font-medium text-[#626B78]">
                    Associated Facts ({activeSource.facts.length})
                  </h3>
                  {activeSource.facts.length === 0 ? (
                    <p className="text-xs text-[#929AA6]">
                      No facts were extracted from this source.
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {activeSource.facts.map((fact) => (
                        <li key={fact.id}>
                          <button
                            type="button"
                            onClick={() =>
                              navigate(`/graph?factId=${encodeURIComponent(fact.id)}`)
                            }
                            className="w-full text-left p-2.5 border border-[#E6E9EF] rounded-md hover:border-[#315EBD] transition-colors space-y-1"
                          >
                            <div className="flex items-center justify-between text-[11px]">
                              <span className="font-mono text-[#315EBD]">{fact.id}</span>
                              <CkeStateLabel state={fact.ckeState} compact />
                            </div>
                            <p className="text-xs text-[#171A22]">{fact.statement}</p>
                            <span className="inline-flex items-center gap-1 text-[11px] text-[#315EBD]">
                              Inspect in graph
                              <ArrowUpRight className="w-3 h-3" />
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </>
            ) : (
              <EmptyBlock
                title="Select a source"
                description="Choose a source record to inspect provenance metadata and associated facts."
              />
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
