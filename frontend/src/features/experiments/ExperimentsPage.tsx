import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Copy, GitCompare } from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import type { ExperimentRun } from '../../types/mnemo';
import { formatUtcTimestamp } from '../../utils/format';
import {
  DemonstrationNotice,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

export function ExperimentsPage() {
  const queryClient = useQueryClient();
  const pushNotification = useUiStore((s) => s.pushNotification);
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['experiments'],
    queryFn: ({ signal }) => mnemoApi.getExperiments(signal),
  });

  const reproduceMutation = useMutation({
    mutationFn: (exp: ExperimentRun) =>
      mnemoApi.createExperiment({
        name: `Reproduced: ${exp.name}`,
        dataset: exp.dataset,
        baseline: exp.baseline,
        modelProvider: exp.modelProvider,
        embeddingModel: exp.embeddingModel,
        evaluationSplit: exp.evaluationSplit,
        ckeThreshold: exp.parameters.ckeThreshold,
        quarantineEnabled: exp.parameters.quarantineEnabled,
        temporalReasoning: exp.parameters.temporalReasoning,
        provenanceWeighting: exp.parameters.provenanceWeighting,
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['experiments'] });
      queryClient.invalidateQueries({ queryKey: ['evaluation'] });
      pushNotification({
        title: `Experiment reproduced: ${res.experiment.id}`,
        detail: `Cloned parameters on ${res.experiment.dataset} (${res.experiment.evaluationSplit}).`,
        route: '/experiments',
      });
    },
  });

  const toggleCompare = (id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((item) => item !== id);
      if (prev.length >= 2) return [prev[1], id];
      return [...prev, id];
    });
  };

  const comparedRuns = (data?.experiments || []).filter((e) => compareIds.includes(e.id));

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Research / Experiments"
        title="Experiments"
        subtitle="Inspect, compare, and reproduce versioned MNEMO evaluation runs."
      />

      {data?.isDemonstrationFixture && (
        <DemonstrationNotice
          compact
          message="Displaying demonstration experiment runs. Reproducing an experiment logs a tracked run in the local session store."
        />
      )}

      {isLoading && <LoadingBlock rows={5} />}
      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to load experiments.'}
          onRetry={() => refetch()}
        />
      )}

      {/* Side-by-Side Run Comparison Panel */}
      {comparedRuns.length === 2 && comparedRuns[0].metrics && comparedRuns[1].metrics && (
        <section
          aria-label="Experiment comparison matrix"
          className="bg-white border border-[#E6E9EF] rounded-md p-5 space-y-4"
        >
          <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#E6E9EF]">
            <div className="flex items-center gap-2">
              <GitCompare className="w-4 h-4 text-[#315EBD]" />
              <h2 className="text-sm font-semibold text-[#171A22]">
                Side-by-Side Comparison: {comparedRuns[0].id} vs {comparedRuns[1].id}
              </h2>
            </div>
            <button
              type="button"
              onClick={() => setCompareIds([])}
              className="text-xs text-[#315EBD] hover:underline"
            >
              Clear comparison
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E6E9EF] bg-[#F7F8FA] font-mono text-[11px] text-[#626B78]">
                  <th className="py-2 px-3 font-medium">Metric</th>
                  <th className="py-2 px-3 font-medium text-right">{comparedRuns[0].id}</th>
                  <th className="py-2 px-3 font-medium text-right">{comparedRuns[1].id}</th>
                  <th className="py-2 px-3 font-medium text-right">Delta (A − B)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E6E9EF] font-mono tabular-nums">
                {(
                  [
                    ['Answer accuracy (%)', 'answerAccuracy'],
                    ['CKE classification (%)', 'ckeClassificationAccuracy'],
                    ['Stale-fact error (%)', 'staleFactErrorRate'],
                    ['Temporal retrieval (%)', 'temporalRetrievalAccuracy'],
                    ['Memory consistency (%)', 'memoryConsistency'],
                    ['Update latency (ms)', 'updateLatencyMs'],
                  ] as const
                ).map(([label, key]) => {
                  const a = comparedRuns[0].metrics![key];
                  const b = comparedRuns[1].metrics![key];
                  const delta = Number((a - b).toFixed(1));
                  return (
                    <tr key={key}>
                      <td className="py-2 px-3 font-sans text-[#171A22]">{label}</td>
                      <td className="py-2 px-3 text-right">{a}</td>
                      <td className="py-2 px-3 text-right">{b}</td>
                      <td
                        className={`py-2 px-3 text-right font-medium ${
                          delta === 0
                            ? 'text-[#929AA6]'
                            : key === 'staleFactErrorRate' || key === 'updateLatencyMs'
                              ? delta < 0
                                ? 'text-[#26966D]'
                                : 'text-[#C45C62]'
                              : delta > 0
                                ? 'text-[#26966D]'
                                : 'text-[#C45C62]'
                        }`}
                      >
                        {delta > 0 ? `+${delta}` : delta}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Experiments Ledger */}
      {data && (
        <section
          aria-label="Experiment runs ledger"
          className="bg-white border border-[#E6E9EF] rounded-md overflow-hidden"
        >
          <div className="px-4 py-3 border-b border-[#E6E9EF] bg-[#F7F8FA] flex items-center justify-between text-xs text-[#626B78]">
            <span>Select any two experiments to compare metrics side by side.</span>
            <span className="font-mono">{data.experiments.length} runs</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E6E9EF] bg-[#F7F8FA] font-mono text-[11px] text-[#626B78]">
                  <th className="py-2.5 px-3 font-medium">Cmp</th>
                  <th className="py-2.5 px-3 font-medium">Experiment ID</th>
                  <th className="py-2.5 px-3 font-medium">Configuration</th>
                  <th className="py-2.5 px-3 font-medium">Dataset &amp; Model</th>
                  <th className="py-2.5 px-3 font-medium">Status</th>
                  <th className="py-2.5 px-3 font-medium text-right">Summary</th>
                  <th className="py-2.5 px-3 font-medium text-right">Started</th>
                  <th className="py-2.5 px-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E6E9EF]">
                {data.experiments.map((exp) => {
                  const checked = compareIds.includes(exp.id);
                  return (
                    <tr key={exp.id} className="hover:bg-[#F7F8FA]">
                      <td className="py-3 px-3">
                        <input
                          type="checkbox"
                          checked={checked}
                          aria-label={`Select ${exp.id} for comparison`}
                          onChange={() => toggleCompare(exp.id)}
                          className="accent-[#315EBD]"
                        />
                      </td>
                      <td className="py-3 px-3 font-mono font-medium text-[#315EBD] whitespace-nowrap">
                        {exp.id}
                      </td>
                      <td className="py-3 px-3 max-w-[260px]">
                        <p className="font-medium text-[#171A22] truncate">{exp.name}</p>
                        <p className="text-[11px] font-mono text-[#929AA6] mt-0.5">
                          τ={exp.parameters.ckeThreshold} ·{' '}
                          {exp.parameters.quarantineEnabled ? 'quarantine on' : 'quarantine off'} ·{' '}
                          {exp.parameters.temporalReasoning ? 'bi-temporal' : 'atemporal'}
                        </p>
                      </td>
                      <td className="py-3 px-3">
                        <p className="text-[#171A22]">
                          {exp.dataset} <span className="font-mono text-[#929AA6]">{exp.datasetVersion}</span>
                        </p>
                        <p className="text-[11px] font-mono text-[#626B78]">{exp.modelVersion}</p>
                      </td>
                      <td className="py-3 px-3 capitalize font-mono text-[#26966D] whitespace-nowrap">
                        {exp.status}
                      </td>
                      <td className="py-3 px-3 font-mono text-right tabular-nums whitespace-nowrap">
                        {exp.metrics
                          ? `${exp.metrics.answerAccuracy}% acc · ${exp.metrics.staleFactErrorRate}% stale`
                          : '—'}
                      </td>
                      <td className="py-3 px-3 font-mono text-[#929AA6] text-right tabular-nums whitespace-nowrap">
                        {formatUtcTimestamp(exp.startedAt)}
                      </td>
                      <td className="py-3 px-3 text-right whitespace-nowrap">
                        <button
                          type="button"
                          disabled={reproduceMutation.isPending}
                          onClick={() => reproduceMutation.mutate(exp)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded hover:bg-[#EAF0FC] hover:text-[#315EBD] transition-colors"
                        >
                          <Copy className="w-3 h-3" />
                          Reproduce
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
