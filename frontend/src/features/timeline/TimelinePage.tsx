import { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
} from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { CKE_META, formatPercent, formatShortDate, formatUtcTimestamp } from '../../utils/format';
import {
  CkeStateLabel,
  DemonstrationNotice,
  EmptyBlock,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

const EVENT_TYPE_LABELS: Record<string, string> = {
  fact_created: 'Fact created',
  fact_reinforced: 'Fact reinforced',
  fact_superseded: 'Fact superseded',
  conflict_detected: 'Conflict detected',
  conflict_resolved: 'Conflict resolved',
  fact_retired: 'Fact retired',
  fact_restored: 'Fact restored',
};

export function TimelinePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const openDecisionInspector = useUiStore((s) => s.openDecisionInspector);

  const [axis, setAxis] = useState<'valid' | 'transaction'>('valid');
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState<number>(1);
  const [jumpTimestamp, setJumpTimestamp] = useState(searchParams.get('at') || '');
  const [rangeStart, setRangeStart] = useState('');
  const [rangeEnd, setRangeEnd] = useState('');

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['timeline', axis],
    queryFn: ({ signal }) => mnemoApi.getTimeline(axis, signal),
  });

  const filteredEvents = useMemo(() => {
    const events = data?.events || [];
    return events.filter((ev) => {
      const ts = Date.parse(axis === 'valid' ? ev.validTime : ev.transactionTime);
      if (rangeStart && ts < Date.parse(`${rangeStart}T00:00:00Z`)) return false;
      if (rangeEnd && ts > Date.parse(`${rangeEnd}T23:59:59Z`)) return false;
      return true;
    });
  }, [data, axis, rangeStart, rangeEnd]);

  useEffect(() => {
    const paramEventId = searchParams.get('eventId');
    if (paramEventId && filteredEvents.length > 0) {
      const idx = filteredEvents.findIndex((e) => e.id === paramEventId);
      if (idx !== -1) {
        setActiveIndex(idx);
        return;
      }
    }
    if (filteredEvents.length > 0 && activeIndex >= filteredEvents.length) {
      setActiveIndex(filteredEvents.length - 1);
    }
  }, [filteredEvents, searchParams, activeIndex]);

  useEffect(() => {
    if (!isPlaying || filteredEvents.length <= 1) return;
    const intervalMs = Math.round(1800 / playbackSpeed);
    const id = window.setInterval(() => {
      setActiveIndex((prev) => {
        if (prev >= filteredEvents.length - 1) {
          setIsPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, intervalMs);
    return () => window.clearInterval(id);
  }, [isPlaying, playbackSpeed, filteredEvents.length]);

  const activeEvent = filteredEvents[activeIndex] || null;

  const targetTimestamp = useMemo(() => {
    if (jumpTimestamp) {
      return jumpTimestamp.includes('T') ? jumpTimestamp : `${jumpTimestamp}T23:59:59Z`;
    }
    if (!activeEvent) return '2026-12-23T00:00:00Z';
    return axis === 'valid' ? activeEvent.validTime : activeEvent.transactionTime;
  }, [jumpTimestamp, activeEvent, axis]);

  const { data: reconstruction, isLoading: reconstructing } = useQuery({
    queryKey: ['timeline-reconstruct', targetTimestamp, axis],
    queryFn: ({ signal }) => mnemoApi.reconstructTimeline(targetTimestamp, axis, signal),
    enabled: Boolean(targetTimestamp),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Cognition / Temporal Explorer"
        title="Temporal Explorer"
        subtitle="Replay knowledge evolution across bi-temporal Valid Time and Transaction Time axes."
        actions={
          <div
            role="group"
            aria-label="Bi-temporal axis selector"
            className="inline-flex p-0.5 bg-[#F0F2F5] rounded-md border border-[#E6E9EF]"
          >
            <button
              type="button"
              onClick={() => {
                setAxis('valid');
                setJumpTimestamp('');
              }}
              className={`px-3 py-1.5 text-xs font-medium rounded transition-colors whitespace-nowrap ${
                axis === 'valid'
                  ? 'bg-white text-[#171A22] shadow-xs'
                  : 'text-[#626B78] hover:text-[#171A22]'
              }`}
            >
              Valid Time
            </button>
            <button
              type="button"
              onClick={() => {
                setAxis('transaction');
                setJumpTimestamp('');
              }}
              className={`px-3 py-1.5 text-xs font-medium rounded transition-colors whitespace-nowrap ${
                axis === 'transaction'
                  ? 'bg-white text-[#171A22] shadow-xs'
                  : 'text-[#626B78] hover:text-[#171A22]'
              }`}
            >
              Transaction Time
            </button>
          </div>
        }
      />

      {data?.dataMode === 'demonstration' && <DemonstrationNotice compact />}

      {/* Bi-temporal Explanation Bar & Filters */}
      <div className="bg-white border border-[#E6E9EF] rounded-md p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <p className="text-xs text-[#626B78] max-w-2xl">
          <span className="font-medium text-[#171A22]">
            {axis === 'valid' ? 'Valid Time Axis:' : 'Transaction Time Axis:'}
          </span>{' '}
          {axis === 'valid'
            ? 'Shows when propositions held true in the domain (world time), revealing backfilled measurements and superseded intervals.'
            : 'Shows when MNEMO ingested, classified, or quarantined propositions (audit time), preserving exact system belief history.'}
        </p>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <label className="flex items-center gap-1.5 text-[#626B78]">
            <span>Jump to</span>
            <input
              type="date"
              value={jumpTimestamp.slice(0, 10)}
              onChange={(e) => {
                setIsPlaying(false);
                setJumpTimestamp(e.target.value);
              }}
              className="px-2 py-1 border border-[#E6E9EF] rounded font-mono text-xs text-[#171A22]"
            />
          </label>
          {jumpTimestamp && (
            <button
              type="button"
              onClick={() => setJumpTimestamp('')}
              className="text-xs text-[#315EBD] hover:underline"
            >
              Follow event
            </button>
          )}
          <label className="flex items-center gap-1.5 text-[#626B78]">
            <span>Range</span>
            <input
              type="date"
              aria-label="Start date filter"
              value={rangeStart}
              onChange={(e) => setRangeStart(e.target.value)}
              className="px-2 py-1 border border-[#E6E9EF] rounded font-mono text-xs text-[#171A22]"
            />
            <span>–</span>
            <input
              type="date"
              aria-label="End date filter"
              value={rangeEnd}
              onChange={(e) => setRangeEnd(e.target.value)}
              className="px-2 py-1 border border-[#E6E9EF] rounded font-mono text-xs text-[#171A22]"
            />
          </label>
        </div>
      </div>

      {isLoading && <LoadingBlock rows={5} />}
      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to load temporal events.'}
          onRetry={() => refetch()}
        />
      )}

      {data && (
        <>
          {/* Horizontal Interactive Timeline & Replay Controls */}
          <section
            aria-label="Horizontal evolution timeline"
            className="bg-white border border-[#E6E9EF] rounded-md p-5 space-y-5"
          >
            {/* Playback Control Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#E6E9EF]">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setJumpTimestamp('');
                    setActiveIndex((i) => Math.max(0, i - 1));
                  }}
                  disabled={activeIndex <= 0}
                  aria-label="Previous timeline event"
                  className="p-2 border border-[#E6E9EF] rounded-md text-[#171A22] hover:bg-[#F7F8FA] disabled:opacity-40"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setJumpTimestamp('');
                    if (activeIndex >= filteredEvents.length - 1) setActiveIndex(0);
                    setIsPlaying((p) => !p);
                  }}
                  disabled={filteredEvents.length <= 1}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] disabled:opacity-50"
                >
                  {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                  {isPlaying ? 'Pause replay' : 'Play evolution'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setJumpTimestamp('');
                    setActiveIndex((i) => Math.min(filteredEvents.length - 1, i + 1));
                  }}
                  disabled={activeIndex >= filteredEvents.length - 1}
                  aria-label="Next timeline event"
                  className="p-2 border border-[#E6E9EF] rounded-md text-[#171A22] hover:bg-[#F7F8FA] disabled:opacity-40"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>

                <label className="ml-2 inline-flex items-center gap-1.5 text-xs text-[#626B78]">
                  <span>Speed</span>
                  <select
                    value={playbackSpeed}
                    onChange={(e) => setPlaybackSpeed(Number(e.target.value))}
                    className="px-2 py-1 border border-[#E6E9EF] rounded font-mono text-xs text-[#171A22] bg-white"
                  >
                    <option value={0.5}>0.5x</option>
                    <option value={1}>1x</option>
                    <option value={2}>2x</option>
                  </select>
                </label>
              </div>

              <div className="text-xs font-mono text-[#626B78] tabular-nums">
                {filteredEvents.length > 0
                  ? `Event ${activeIndex + 1} of ${filteredEvents.length} · ${formatUtcTimestamp(targetTimestamp)}`
                  : 'No events in selected window'}
              </div>
            </div>

            {/* Horizontal Scrubbable Track */}
            {filteredEvents.length === 0 ? (
              <EmptyBlock
                title="No events in date range"
                description="Clear the range filters to inspect all recorded cognitive evolution events."
              />
            ) : (
              <div className="overflow-x-auto pb-2">
                <div className="relative min-w-[680px] pt-4 pb-2 px-2">
                  <div
                    aria-hidden="true"
                    className="absolute left-4 right-4 top-[29px] h-[2px] bg-[#E6E9EF]"
                  />
                  <div className="relative grid gap-2" style={{ gridTemplateColumns: `repeat(${filteredEvents.length}, minmax(110px, 1fr))` }}>
                    {filteredEvents.map((ev, idx) => {
                      const isCurrent = idx === activeIndex && !jumpTimestamp;
                      const dotColor = ev.ckeState ? CKE_META[ev.ckeState].color : '#315EBD';
                      const ts = axis === 'valid' ? ev.validTime : ev.transactionTime;
                      return (
                        <button
                          key={ev.id}
                          type="button"
                          onClick={() => {
                            setIsPlaying(false);
                            setJumpTimestamp('');
                            setActiveIndex(idx);
                          }}
                          className="group flex flex-col items-center text-center focus-visible:outline-none"
                        >
                          <span
                            className={`w-3.5 h-3.5 rounded-full border-2 border-white transition-transform ${
                              isCurrent ? 'scale-125 ring-4 ring-[#EAF0FC]' : 'group-hover:scale-110'
                            }`}
                            style={{ backgroundColor: dotColor }}
                          />
                          <span
                            className={`mt-2.5 text-[11px] font-mono tabular-nums ${
                              isCurrent ? 'font-semibold text-[#315EBD]' : 'text-[#626B78]'
                            }`}
                          >
                            {formatShortDate(ts)}
                          </span>
                          <span className="text-[11px] text-[#171A22] font-medium mt-0.5 line-clamp-1 max-w-[130px]">
                            {EVENT_TYPE_LABELS[ev.type] || ev.type}
                          </span>
                          <span className="text-[10px] font-mono text-[#929AA6]">{ev.id}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}
          </section>

          {/* Two-column Details: Active Event Before/After + Historical Graph Reconstruction */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
            {/* Active Event & Before/After Diff */}
            <section
              aria-label="Event before and after comparison"
              className="xl:col-span-5 bg-white border border-[#E6E9EF] rounded-md p-5 space-y-4"
            >
              {activeEvent ? (
                <>
                  <div className="pb-3 border-b border-[#E6E9EF]">
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-mono font-medium text-[#315EBD]">
                        {activeEvent.id} · {EVENT_TYPE_LABELS[activeEvent.type]}
                      </span>
                      {activeEvent.ckeState && <CkeStateLabel state={activeEvent.ckeState} compact />}
                    </div>
                    <h2 className="text-sm font-semibold text-[#171A22] mt-1.5">
                      {activeEvent.summary}
                    </h2>
                    <p className="text-xs text-[#626B78] mt-1 leading-relaxed">
                      {activeEvent.description}
                    </p>
                  </div>

                  {/* Bi-temporal Timestamps */}
                  <dl className="grid grid-cols-2 gap-3 text-xs p-3 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md">
                    <div>
                      <dt className="text-[#929AA6]">Valid time</dt>
                      <dd className="font-mono text-[#171A22] tabular-nums mt-0.5">
                        {formatUtcTimestamp(activeEvent.validTime)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[#929AA6]">Transaction time</dt>
                      <dd className="font-mono text-[#171A22] tabular-nums mt-0.5">
                        {formatUtcTimestamp(activeEvent.transactionTime)}
                      </dd>
                    </div>
                  </dl>

                  {/* Before / After Comparison */}
                  <div className="space-y-2.5">
                    <h3 className="text-xs font-medium text-[#626B78]">Before / After State Diff</h3>
                    <div className="grid grid-cols-1 gap-2.5">
                      <div className="p-3 border border-[#E6E9EF] rounded-md bg-[#F7F8FA]">
                        <p className="text-[11px] font-mono text-[#929AA6]">BEFORE</p>
                        {activeEvent.beforeSnapshot ? (
                          <div className="mt-1 space-y-0.5 text-xs">
                            <p className="font-medium text-[#171A22]">
                              {activeEvent.beforeSnapshot.statement}
                            </p>
                            <p className="font-mono text-[#626B78]">
                              status: {activeEvent.beforeSnapshot.status} · conf{' '}
                              {formatPercent(activeEvent.beforeSnapshot.confidence)}
                            </p>
                          </div>
                        ) : (
                          <p className="text-xs text-[#626B78] mt-1">
                            No prior proposition existed in memory before this event.
                          </p>
                        )}
                      </div>

                      <div className="flex justify-center">
                        <ArrowRight className="w-4 h-4 text-[#929AA6] rotate-90" />
                      </div>

                      <div className="p-3 border border-[#E6E9EF] rounded-md bg-white">
                        <p className="text-[11px] font-mono text-[#315EBD]">AFTER</p>
                        {activeEvent.afterSnapshot ? (
                          <div className="mt-1 space-y-0.5 text-xs">
                            <p className="font-medium text-[#171A22]">
                              {activeEvent.afterSnapshot.statement}
                            </p>
                            <p className="font-mono text-[#626B78]">
                              status: {activeEvent.afterSnapshot.status} · conf{' '}
                              {formatPercent(activeEvent.afterSnapshot.confidence)}
                            </p>
                          </div>
                        ) : (
                          <p className="text-xs text-[#626B78] mt-1">No post-event snapshot recorded.</p>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Affected Fact IDs & Actions */}
                  <div className="pt-3 border-t border-[#E6E9EF] flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap gap-1.5">
                      {activeEvent.affectedFactIds.map((fid) => (
                        <button
                          key={fid}
                          type="button"
                          onClick={() => navigate(`/graph?factId=${encodeURIComponent(fid)}`)}
                          className="px-2 py-1 text-[11px] font-mono text-[#315EBD] bg-[#EAF0FC] rounded hover:bg-[#dce7fa]"
                        >
                          {fid}
                        </button>
                      ))}
                    </div>
                    {activeEvent.decisionId && (
                      <button
                        type="button"
                        onClick={() => openDecisionInspector(activeEvent.decisionId!)}
                        className="text-xs font-medium text-[#315EBD] hover:underline"
                      >
                        Inspect {activeEvent.decisionId}
                      </button>
                    )}
                  </div>
                </>
              ) : (
                <EmptyBlock
                  title="No event selected"
                  description="Pick an event on the horizontal timeline to view its bi-temporal before/after state diff."
                />
              )}
            </section>

            {/* Historical Graph State Reconstruction */}
            <section
              aria-label="Historical graph reconstruction"
              className="xl:col-span-7 bg-white border border-[#E6E9EF] rounded-md p-5 space-y-4"
            >
              <div className="pb-3 border-b border-[#E6E9EF] flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-[#171A22]">
                    Reconstructed Graph State
                  </h2>
                  <p className="text-xs font-mono text-[#626B78] tabular-nums mt-0.5">
                    As of {formatUtcTimestamp(targetTimestamp)} ({axis} time)
                  </p>
                </div>
                {reconstruction?.hasSufficientHistory && (
                  <div className="text-xs font-mono text-[#626B78] tabular-nums">
                    {reconstruction.entities.length} entities · {reconstruction.activeFacts.length}{' '}
                    active · {reconstruction.contestedFacts.length} contested ·{' '}
                    {reconstruction.supersededFacts.length} retired
                  </div>
                )}
              </div>

              {reconstructing && <LoadingBlock rows={4} />}

              {!reconstructing && reconstruction && !reconstruction.hasSufficientHistory && (
                <EmptyBlock
                  title="Insufficient historical event data"
                  description={`MNEMO does not fabricate historical states prior to its earliest recorded ${axis} timestamp (${formatUtcTimestamp(
                    reconstruction.earliestRecordedAt
                  )}). Select a timestamp on or after that boundary.`}
                />
              )}

              {!reconstructing && reconstruction && reconstruction.hasSufficientHistory && (
                <div className="space-y-4">
                  <div className="overflow-x-auto border border-[#E6E9EF] rounded-md">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead>
                        <tr className="bg-[#F7F8FA] border-b border-[#E6E9EF] font-mono text-[11px] text-[#626B78]">
                          <th className="py-2 px-3 font-medium">Fact ID</th>
                          <th className="py-2 px-3 font-medium">Proposition</th>
                          <th className="py-2 px-3 font-medium">State at timestamp</th>
                          <th className="py-2 px-3 font-medium text-right">Confidence</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E6E9EF]">
                        {[
                          ...reconstruction.activeFacts.map((f) => ({ ...f, bucket: 'Active' })),
                          ...reconstruction.contestedFacts.map((f) => ({ ...f, bucket: 'Contested' })),
                          ...reconstruction.supersededFacts.map((f) => ({ ...f, bucket: 'Closed' })),
                        ].map((fact) => (
                          <tr key={fact.id} className="hover:bg-[#F7F8FA]">
                            <td className="py-2.5 px-3 font-mono text-[#315EBD] whitespace-nowrap">
                              <button
                                type="button"
                                onClick={() =>
                                  navigate(`/graph?factId=${encodeURIComponent(fact.id)}`)
                                }
                                className="hover:underline"
                              >
                                {fact.id}
                              </button>
                            </td>
                            <td className="py-2.5 px-3 text-[#171A22]">{fact.statement}</td>
                            <td className="py-2.5 px-3 whitespace-nowrap">
                              <span
                                className={`font-mono text-[11px] ${
                                  fact.bucket === 'Active'
                                    ? 'text-[#26966D]'
                                    : fact.bucket === 'Contested'
                                      ? 'text-[#C45C62]'
                                      : 'text-[#929AA6]'
                                }`}
                              >
                                {fact.bucket}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 font-mono text-right tabular-nums text-[#626B78]">
                              {formatPercent(fact.confidence)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
