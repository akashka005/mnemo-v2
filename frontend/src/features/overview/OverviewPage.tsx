import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ArrowUpRight, FlaskConical, Network, Plus } from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { CKE_META, formatUtcTimestamp } from '../../utils/format';
import {
  CkeStateLabel,
  DemonstrationNotice,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
  ServiceStatusLabel,
} from '../../components/ui/CkePrimitives';

type TimeRange = '24h' | '7d' | '30d' | 'custom';

export function OverviewPage() {
  const [range, setRange] = useState<TimeRange>('30d');
  const [customStart, setCustomStart] = useState('2026-11-24');
  const [customEnd, setCustomEnd] = useState('2026-12-23');
  const navigate = useNavigate();
  const openDecisionInspector = useUiStore((s) => s.openDecisionInspector);
  const setIngestModalOpen = useUiStore((s) => s.setIngestModalOpen);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['overview', range],
    queryFn: ({ signal }) => mnemoApi.getOverview(range, signal),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Workspace / Overview"
        title="Overview"
        subtitle="Monitor how your knowledge evolves."
        actions={
          <>
            <button
              type="button"
              onClick={() => navigate('/graph')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA] transition-colors whitespace-nowrap shrink-0"
            >
              <Network className="w-3.5 h-3.5 text-[#626B78]" />
              Explore graph
            </button>
            <button
              type="button"
              onClick={() => navigate('/evaluation')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA] transition-colors whitespace-nowrap shrink-0"
            >
              <FlaskConical className="w-3.5 h-3.5 text-[#626B78]" />
              Run evaluation
            </button>
            <button
              type="button"
              onClick={() => setIngestModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] transition-colors whitespace-nowrap shrink-0"
            >
              <Plus className="w-3.5 h-3.5" />
              Ingest knowledge
            </button>
          </>
        }
      />

      {data?.dataMode === 'demonstration' && <DemonstrationNotice />}

      {isLoading && <LoadingBlock rows={6} />}

      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to fetch MNEMO overview telemetry.'}
          onRetry={() => refetch()}
        />
      )}

      {data && (
        <>
          {/* 6 Main Statistics in a clean hairline-divided grid */}
          <section
            aria-label="Key cognitive memory metrics"
            className="bg-[#E6E9EF] border border-[#E6E9EF] rounded-md overflow-hidden grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-[1px]"
          >
            {[
              {
                label: 'Total facts',
                value: data.stats.totalFacts,
                sub: `${data.stats.activeFacts} active · ${data.stats.retiredFacts} retired`,
                route: '/graph',
              },
              {
                label: 'Active entities',
                value: data.stats.activeEntities,
                sub: 'Indexed graph nodes',
                route: '/graph',
              },
              {
                label: 'Evolution decisions',
                value: data.stats.evolutionDecisions,
                sub: 'Auditable CKE records',
                route: '/decisions',
              },
              {
                label: 'Quarantined conflicts',
                value: data.stats.quarantinedConflicts,
                sub: data.stats.quarantinedConflicts > 0 ? 'Requires audit' : 'Queue clear',
                route: '/conflicts',
                emphasis: data.stats.quarantinedConflicts > 0 ? '#C45C62' : '#26966D',
              },
              {
                label: 'Sources tracked',
                value: data.stats.sourcesTracked,
                sub: `${data.stats.provenanceCoveragePct}% provenance`,
                route: '/sources',
              },
              {
                label: 'Graph health',
                value: `${data.stats.graphHealthScore}%`,
                sub: 'Derived integrity index',
                route: '/timeline',
              },
            ].map((stat) => (
              <button
                key={stat.label}
                type="button"
                onClick={() => navigate(stat.route)}
                className="text-left p-4 bg-white hover:bg-[#F7F8FA] transition-colors focus-visible:outline-none"
              >
                <p className="text-xs text-[#626B78]">{stat.label}</p>
                <p
                  className="text-2xl font-mono font-semibold text-[#171A22] tabular-nums mt-1.5"
                  style={stat.emphasis ? { color: stat.emphasis } : undefined}
                >
                  {stat.value}
                </p>
                <p className="text-[11px] text-[#929AA6] mt-1 truncate">{stat.sub}</p>
              </button>
            ))}
          </section>

          {/* Main Analytical Row: Knowledge Evolution Chart + Memory Health */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            <section
              aria-labelledby="evolution-chart-heading"
              className="xl:col-span-8 bg-white border border-[#E6E9EF] rounded-md p-5"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-[#E6E9EF]">
                <div>
                  <h2 id="evolution-chart-heading" className="text-sm font-semibold text-[#171A22]">
                    Knowledge Evolution Trajectory
                  </h2>
                  <p className="text-xs text-[#626B78] mt-0.5">
                    CKE state transitions across Novel, Reinforcing, Superseding, and Contested classifications.
                  </p>
                </div>

                <div
                  role="group"
                  aria-label="Chart time range"
                  className="inline-flex items-center p-0.5 bg-[#F0F2F5] rounded-md self-start sm:self-auto"
                >
                  {(
                    [
                      { id: '24h', label: '24h' },
                      { id: '7d', label: '7d' },
                      { id: '30d', label: '30d' },
                      { id: 'custom', label: 'Custom' },
                    ] as const
                  ).map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setRange(item.id)}
                      className={`px-2.5 py-1 text-xs font-medium rounded transition-colors whitespace-nowrap ${
                        range === item.id
                          ? 'bg-white text-[#171A22] shadow-xs'
                          : 'text-[#626B78] hover:text-[#171A22]'
                      }`}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>

              {range === 'custom' && (
                <div className="flex flex-wrap items-center gap-3 pt-3 text-xs text-[#626B78]">
                  <label className="flex items-center gap-1.5">
                    <span>From</span>
                    <input
                      type="date"
                      value={customStart}
                      onChange={(e) => setCustomStart(e.target.value)}
                      className="px-2 py-1 border border-[#E6E9EF] rounded font-mono text-xs text-[#171A22]"
                    />
                  </label>
                  <label className="flex items-center gap-1.5">
                    <span>To</span>
                    <input
                      type="date"
                      value={customEnd}
                      onChange={(e) => setCustomEnd(e.target.value)}
                      className="px-2 py-1 border border-[#E6E9EF] rounded font-mono text-xs text-[#171A22]"
                    />
                  </label>
                </div>
              )}

              {/* Explicit non-hue legend */}
              <div className="flex flex-wrap items-center gap-4 pt-4 pb-2 text-xs">
                <CkeStateLabel state="novel" compact />
                <CkeStateLabel state="reinforcing" compact />
                <CkeStateLabel state="superseding" compact />
                <CkeStateLabel state="contested" compact />
              </div>

              <div className="h-[260px] w-full mt-1" aria-label="Knowledge evolution time-series chart">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={data.evolutionSeries}
                    margin={{ top: 10, right: 24, left: -16, bottom: 4 }}
                  >
                    <CartesianGrid stroke="#E6E9EF" strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11, fill: '#626B78', fontFamily: 'IBM Plex Mono' }}
                      axisLine={{ stroke: '#E6E9EF' }}
                      tickLine={false}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: '#626B78', fontFamily: 'IBM Plex Mono' }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        border: '1px solid #E6E9EF',
                        borderRadius: '6px',
                        fontSize: '12px',
                        fontFamily: 'IBM Plex Mono',
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="novel"
                      name="Novel"
                      stroke={CKE_META.novel.color}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="reinforcing"
                      name="Reinforcing"
                      stroke={CKE_META.reinforcing.color}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="superseding"
                      name="Superseding"
                      stroke={CKE_META.superseding.color}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="contested"
                      name="Contested"
                      stroke={CKE_META.contested.color}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* Memory Health Section */}
            <section
              aria-labelledby="memory-health-heading"
              className="xl:col-span-4 bg-white border border-[#E6E9EF] rounded-md p-5 flex flex-col justify-between"
            >
              <div>
                <h2 id="memory-health-heading" className="text-sm font-semibold text-[#171A22]">
                  Memory Health
                </h2>
                <p className="text-xs text-[#626B78] mt-0.5">
                  Structural integrity, provenance coverage, and extraction reliability.
                </p>

                <dl className="mt-5 divide-y divide-[#E6E9EF] text-sm">
                  <div className="py-3 flex items-center justify-between gap-2">
                    <dt className="text-xs text-[#626B78]">Current graph size</dt>
                    <dd className="font-mono text-xs font-medium text-[#171A22] tabular-nums">
                      {data.stats.activeEntities} entities · {data.stats.totalFacts} facts
                    </dd>
                  </div>
                  <div className="py-3 space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <dt className="text-[#626B78]">Active vs retired facts</dt>
                      <dd className="font-mono font-medium text-[#171A22] tabular-nums">
                        {data.stats.activeFacts} / {data.stats.retiredFacts}
                      </dd>
                    </div>
                    <div className="h-1.5 w-full bg-[#F0F2F5] rounded-full overflow-hidden flex">
                      <div
                        className="bg-[#26966D] h-full"
                        style={{
                          width: `${
                            data.stats.totalFacts > 0
                              ? (data.stats.activeFacts / data.stats.totalFacts) * 100
                              : 0
                          }%`,
                        }}
                      />
                      <div
                        className="bg-[#C28B36] h-full"
                        style={{
                          width: `${
                            data.stats.totalFacts > 0
                              ? (data.stats.retiredFacts / data.stats.totalFacts) * 100
                              : 0
                          }%`,
                        }}
                      />
                    </div>
                  </div>
                  <div className="py-3 flex items-center justify-between gap-2">
                    <dt className="text-xs text-[#626B78]">Unresolved conflicts</dt>
                    <dd className="font-mono text-xs font-medium text-[#C45C62] tabular-nums">
                      {data.stats.quarantinedConflicts} quarantined
                    </dd>
                  </div>
                  <div className="py-3 flex items-center justify-between gap-2">
                    <dt className="text-xs text-[#626B78]">Provenance coverage</dt>
                    <dd className="font-mono text-xs font-medium text-[#26966D] tabular-nums">
                      {data.stats.provenanceCoveragePct}%
                    </dd>
                  </div>
                  <div className="py-3 flex items-center justify-between gap-2">
                    <dt className="text-xs text-[#626B78]">Recent ingestion failures</dt>
                    <dd className="font-mono text-xs font-medium text-[#171A22] tabular-nums">
                      {data.stats.recentIngestionFailures} source(s)
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="pt-4 border-t border-[#E6E9EF] flex items-center justify-between text-xs">
                <button
                  type="button"
                  onClick={() => navigate('/conflicts')}
                  className="text-[#315EBD] font-medium hover:underline inline-flex items-center gap-1"
                >
                  Review conflicts
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => navigate('/sources')}
                  className="text-[#626B78] hover:text-[#171A22]"
                >
                  Inspect failures
                </button>
              </div>
            </section>
          </div>

          {/* Bottom Row: Recent Evolution Activity + System Health */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            <section
              aria-labelledby="recent-activity-heading"
              className="xl:col-span-8 bg-white border border-[#E6E9EF] rounded-md overflow-hidden"
            >
              <div className="px-5 py-4 border-b border-[#E6E9EF] flex items-center justify-between">
                <div>
                  <h2 id="recent-activity-heading" className="text-sm font-semibold text-[#171A22]">
                    Recent Evolution Activity
                  </h2>
                  <p className="text-xs text-[#626B78] mt-0.5">
                    Select any record to open its full CKE decision inspection panel.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => navigate('/decisions')}
                  className="text-xs font-medium text-[#315EBD] hover:underline whitespace-nowrap"
                >
                  View all decisions
                </button>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-[#E6E9EF] bg-[#F7F8FA] text-[11px] font-mono text-[#626B78]">
                      <th className="py-2.5 px-4 font-medium">Fact ID</th>
                      <th className="py-2.5 px-4 font-medium">State</th>
                      <th className="py-2.5 px-4 font-medium">Proposition</th>
                      <th className="py-2.5 px-4 font-medium">Source</th>
                      <th className="py-2.5 px-4 font-medium">Status</th>
                      <th className="py-2.5 px-4 font-medium text-right">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E6E9EF] text-xs">
                    {data.recentActivity.map((item) => (
                      <tr
                        key={item.id}
                        className="hover:bg-[#F7F8FA] transition-colors"
                      >
                        <td className="py-3 px-4 font-mono text-[#315EBD] whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => openDecisionInspector(item.decisionId)}
                            className="hover:underline font-medium text-left"
                          >
                            {item.factId}
                          </button>
                        </td>
                        <td className="py-3 px-4 whitespace-nowrap">
                          <CkeStateLabel state={item.ckeState} compact />
                        </td>
                        <td className="py-3 px-4 text-[#171A22] max-w-[260px]">
                          <button
                            type="button"
                            onClick={() => openDecisionInspector(item.decisionId)}
                            className="text-left truncate block w-full hover:text-[#315EBD]"
                            title={item.description}
                          >
                            {item.description}
                          </button>
                        </td>
                        <td className="py-3 px-4 font-mono text-[#626B78] max-w-[160px] truncate">
                          {item.source}
                        </td>
                        <td className="py-3 px-4 capitalize text-[#626B78] whitespace-nowrap">
                          {item.status.replace('_', ' ')}
                        </td>
                        <td className="py-3 px-4 font-mono text-[#929AA6] text-right tabular-nums whitespace-nowrap">
                          {formatUtcTimestamp(item.timestamp)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* System Health */}
            <section
              aria-labelledby="system-health-heading"
              className="xl:col-span-4 bg-white border border-[#E6E9EF] rounded-md p-5"
            >
              <div className="pb-3 border-b border-[#E6E9EF]">
                <h2 id="system-health-heading" className="text-sm font-semibold text-[#171A22]">
                  System Health
                </h2>
                <p className="text-xs text-[#626B78] mt-0.5">
                  Explicit runtime connectivity without fabricated operational status.
                </p>
              </div>

              <ul className="divide-y divide-[#E6E9EF] mt-1">
                {data.systemHealth.map((svc) => (
                  <li key={svc.id} className="py-3.5 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-[#171A22]">{svc.name}</span>
                      <ServiceStatusLabel status={svc.status} compact />
                    </div>
                    <p className="text-[11px] font-mono text-[#929AA6] truncate">
                      {svc.endpointLabel}
                    </p>
                    <p className="text-xs text-[#626B78] leading-snug">{svc.detail}</p>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
