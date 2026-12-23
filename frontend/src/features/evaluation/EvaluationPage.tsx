import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Code2, Download, FileText, Play } from 'lucide-react';
import { z } from 'zod';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { ExperimentConfigSchema } from '../../types/mnemo';
import { downloadTextFile, toCsv } from '../../utils/format';
import {
  DemonstrationNotice,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

type ExperimentFormValues = z.infer<typeof ExperimentConfigSchema>;

const DATASETS = [
  'LongMemEval',
  'LoCoMo',
  'Custom CKE Dataset',
  'Internal Evaluation Dataset',
] as const;

export function EvaluationPage() {
  const [selectedDataset, setSelectedDataset] = useState<string>('LongMemEval');
  const [showRawJson, setShowRawJson] = useState(false);
  const queryClient = useQueryClient();
  const pushNotification = useUiStore((s) => s.pushNotification);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['evaluation', selectedDataset],
    queryFn: ({ signal }) => mnemoApi.getEvaluation(selectedDataset, signal),
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ExperimentFormValues>({
    resolver: zodResolver(ExperimentConfigSchema),
    defaultValues: {
      name: 'MNEMO v2 — LongMemEval Temporal Verification',
      dataset: 'LongMemEval',
      baseline: 'MNEMO v2',
      modelProvider: 'Groq (GPT OSS 120B)',
      embeddingModel: 'BAAI/bge-small-en-v1.5',
      evaluationSplit: 'temporal-holdout',
      ckeThreshold: 0.65,
      quarantineEnabled: true,
      temporalReasoning: true,
      provenanceWeighting: true,
    },
  });

  const runMutation = useMutation({
    mutationFn: (values: ExperimentFormValues) => mnemoApi.createExperiment(values),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['evaluation'] });
      queryClient.invalidateQueries({ queryKey: ['experiments'] });
      pushNotification({
        title: `Evaluation run recorded: ${res.experiment.id}`,
        detail: `${res.experiment.name} (${res.experiment.dataset})`,
        route: '/experiments',
      });
      reset();
    },
  });

  const mnemoRow = data?.baselines.find((b) => b.system === 'MNEMO v2');

  const handleExportCsv = () => {
    if (!data) return;
    const rows = data.baselines.map((b) => ({
      system: b.system,
      answer_accuracy_pct: b.answerAccuracy,
      cke_accuracy_pct: b.ckeAccuracy ?? '',
      stale_fact_error_rate_pct: b.staleFactErrorRate,
      temporal_retrieval_accuracy_pct: b.temporalRetrievalAccuracy,
      conflict_resolution_accuracy_pct: b.conflictResolutionAccuracy ?? '',
      memory_consistency_pct: b.memoryConsistency,
      update_latency_ms: b.updateLatencyMs,
      token_cost_usd_per_1k: b.tokenCostUsdPer1k,
      runtime_sec: b.runtimeSec,
    }));
    downloadTextFile(`mnemo-eval-${selectedDataset}.csv`, toCsv(rows), 'text/csv;charset=utf-8');
  };

  const handleExportJson = () => {
    if (!data) return;
    downloadTextFile(
      `mnemo-eval-${selectedDataset}.json`,
      JSON.stringify(data, null, 2),
      'application/json'
    );
  };

  const handleGenerateReport = () => {
    if (!data) return;
    const report = [
      `# MNEMO Studio Evaluation Report — ${selectedDataset}`,
      `Notice: ${data.fixtureNotice}`,
      '',
      '## Baseline Comparison',
      ...data.baselines.map(
        (b) =>
          `- ${b.system}: Answer Acc ${b.answerAccuracy}%, Stale-Fact Error ${b.staleFactErrorRate}%, Temporal Acc ${b.temporalRetrievalAccuracy}%, Consistency ${b.memoryConsistency}%, Latency ${b.updateLatencyMs}ms`
      ),
      '',
      '## Ablation Studies',
      ...data.ablations.map(
        (a) =>
          `- ${a.configuration} (Disabled: ${a.disabledModule}): Answer Acc ${a.answerAccuracy}% (${a.deltaFromFullMnemo >= 0 ? '+' : ''}${a.deltaFromFullMnemo}% delta)`
      ),
    ].join('\n');
    downloadTextFile(`mnemo-report-${selectedDataset}.md`, report, 'text/markdown;charset=utf-8');
  };

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Research / Evaluation Lab"
        title="Evaluation Lab"
        subtitle="Measure answer accuracy, CKE classification fidelity, stale-fact reduction, and ablation impacts."
        actions={
          <>
            <button
              type="button"
              onClick={handleExportCsv}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA]"
            >
              <Download className="w-3.5 h-3.5 text-[#626B78]" />
              CSV
            </button>
            <button
              type="button"
              onClick={handleExportJson}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA]"
            >
              <Download className="w-3.5 h-3.5 text-[#626B78]" />
              JSON
            </button>
            <button
              type="button"
              onClick={handleGenerateReport}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA]"
            >
              <FileText className="w-3.5 h-3.5 text-[#626B78]" />
              Generate report
            </button>
            <button
              type="button"
              onClick={() => setShowRawJson((v) => !v)}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-[#315EBD] bg-[#EAF0FC] rounded-md hover:bg-[#dce7fa]"
            >
              <Code2 className="w-3.5 h-3.5" />
              {showRawJson ? 'Hide raw JSON' : 'Raw results'}
            </button>
          </>
        }
      />

      {data && <DemonstrationNotice message={data.fixtureNotice} />}

      {/* Benchmark Dataset Selector */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Benchmark dataset selector" className="inline-flex flex-wrap p-0.5 bg-[#F0F2F5] rounded-md">
          {DATASETS.map((ds) => (
            <button
              key={ds}
              type="button"
              onClick={() => setSelectedDataset(ds)}
              className={`px-3 py-1.5 text-xs font-medium rounded transition-colors ${
                selectedDataset === ds
                  ? 'bg-white text-[#171A22] shadow-xs'
                  : 'text-[#626B78] hover:text-[#171A22]'
              }`}
            >
              {ds}
            </button>
          ))}
        </div>
        <span className="text-xs font-mono text-[#929AA6]">
          Reference fixture suite · {selectedDataset}
        </span>
      </div>

      {isLoading && <LoadingBlock rows={6} />}
      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to fetch evaluation benchmarks.'}
          onRetry={() => refetch()}
        />
      )}

      {data && mnemoRow && (
        <>
          {/* 8 Overview Research Metrics */}
          <section
            aria-label="MNEMO v2 benchmark metrics"
            className="bg-[#E6E9EF] border border-[#E6E9EF] rounded-md overflow-hidden grid grid-cols-2 md:grid-cols-4 gap-[1px]"
          >
            {[
              { label: 'Answer accuracy', value: `${mnemoRow.answerAccuracy}%` },
              { label: 'CKE classification acc.', value: `${mnemoRow.ckeAccuracy}%` },
              { label: 'Stale-fact error rate', value: `${mnemoRow.staleFactErrorRate}%` },
              { label: 'Temporal retrieval acc.', value: `${mnemoRow.temporalRetrievalAccuracy}%` },
              { label: 'Conflict-resolution acc.', value: `${mnemoRow.conflictResolutionAccuracy}%` },
              { label: 'Memory consistency', value: `${mnemoRow.memoryConsistency}%` },
              { label: 'Update latency (p95)', value: `${mnemoRow.updateLatencyMs} ms` },
              { label: 'Token cost / 1k ops', value: `$${mnemoRow.tokenCostUsdPer1k.toFixed(2)}` },
            ].map((m) => (
              <div key={m.label} className="p-4 bg-white">
                <p className="text-xs text-[#626B78]">{m.label}</p>
                <p className="text-xl font-mono font-semibold text-[#171A22] tabular-nums mt-1">
                  {m.value}
                </p>
                <p className="text-[10px] font-mono text-[#929AA6] mt-0.5">Demo fixture</p>
              </div>
            ))}
          </section>

          {/* Baseline Comparison Chart + Experiment Config Form */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
            <section
              aria-labelledby="baseline-chart-heading"
              className="xl:col-span-8 bg-white border border-[#E6E9EF] rounded-md p-5 space-y-5"
            >
              <div>
                <h2 id="baseline-chart-heading" className="text-sm font-semibold text-[#171A22]">
                  Baseline Comparison ({selectedDataset})
                </h2>
                <p className="text-xs text-[#626B78] mt-0.5">
                  Comparing Vector RAG, Graph RAG, Mem0, Graphiti, MNEMO without CKE, and MNEMO v2.
                </p>
              </div>

              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.baselines}
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid stroke="#E6E9EF" strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="system"
                      tick={{ fontSize: 11, fill: '#626B78' }}
                      axisLine={{ stroke: '#E6E9EF' }}
                      tickLine={false}
                    />
                    <YAxis
                      domain={[0, 100]}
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
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Bar
                      dataKey="answerAccuracy"
                      name="Answer Acc. (%)"
                      fill="#315EBD"
                      radius={[2, 2, 0, 0]}
                      isAnimationActive={false}
                    />
                    <Bar
                      dataKey="temporalRetrievalAccuracy"
                      name="Temporal Acc. (%)"
                      fill="#26966D"
                      radius={[2, 2, 0, 0]}
                      isAnimationActive={false}
                    />
                    <Bar
                      dataKey="staleFactErrorRate"
                      name="Stale-Fact Error (%)"
                      fill="#C45C62"
                      radius={[2, 2, 0, 0]}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Baseline Table */}
              <div className="overflow-x-auto border border-[#E6E9EF] rounded-md">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-[#F7F8FA] border-b border-[#E6E9EF] font-mono text-[11px] text-[#626B78]">
                      <th className="py-2.5 px-3 font-medium">System</th>
                      <th className="py-2.5 px-3 font-medium text-right">Ans. Acc</th>
                      <th className="py-2.5 px-3 font-medium text-right">Stale Err</th>
                      <th className="py-2.5 px-3 font-medium text-right">Temporal</th>
                      <th className="py-2.5 px-3 font-medium text-right">Consist.</th>
                      <th className="py-2.5 px-3 font-medium text-right">Latency</th>
                      <th className="py-2.5 px-3 font-medium text-right">Cost/1k</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E6E9EF] font-mono tabular-nums">
                    {data.baselines.map((b) => (
                      <tr
                        key={b.system}
                        className={b.system === 'MNEMO v2' ? 'bg-[#EAF0FC]/40 font-semibold' : ''}
                      >
                        <td className="py-2.5 px-3 font-sans text-[#171A22]">{b.system}</td>
                        <td className="py-2.5 px-3 text-right">{b.answerAccuracy.toFixed(1)}%</td>
                        <td className="py-2.5 px-3 text-right text-[#C45C62]">
                          {b.staleFactErrorRate.toFixed(1)}%
                        </td>
                        <td className="py-2.5 px-3 text-right">
                          {b.temporalRetrievalAccuracy.toFixed(1)}%
                        </td>
                        <td className="py-2.5 px-3 text-right">
                          {b.memoryConsistency.toFixed(1)}%
                        </td>
                        <td className="py-2.5 px-3 text-right">{b.updateLatencyMs}ms</td>
                        <td className="py-2.5 px-3 text-right">
                          ${b.tokenCostUsdPer1k.toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Experiment Configuration Form */}
            <section
              aria-labelledby="exp-config-heading"
              className="xl:col-span-4 bg-white border border-[#E6E9EF] rounded-md p-5"
            >
              <h2 id="exp-config-heading" className="text-sm font-semibold text-[#171A22]">
                Configure Benchmark Run
              </h2>
              <p className="text-xs text-[#626B78] mt-0.5 mb-4">
                Launch a reproducible demonstration evaluation run with explicit ablation parameters.
              </p>

              <form
                onSubmit={handleSubmit((values) => runMutation.mutate(values))}
                className="space-y-3.5 text-xs"
                noValidate
              >
                <div>
                  <label htmlFor="exp-name" className="block font-medium text-[#171A22] mb-1">
                    Run name
                  </label>
                  <input
                    id="exp-name"
                    type="text"
                    {...register('name')}
                    className="w-full px-3 py-1.5 border border-[#E6E9EF] rounded-md text-[#171A22]"
                  />
                  {errors.name && (
                    <p className="text-[#C45C62] mt-1">{errors.name.message}</p>
                  )}
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label htmlFor="exp-dataset" className="block font-medium text-[#171A22] mb-1">
                      Dataset
                    </label>
                    <select
                      id="exp-dataset"
                      {...register('dataset')}
                      className="w-full px-2.5 py-1.5 border border-[#E6E9EF] rounded-md bg-white"
                    >
                      {DATASETS.map((ds) => (
                        <option key={ds} value={ds}>
                          {ds}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="exp-baseline" className="block font-medium text-[#171A22] mb-1">
                      Baseline
                    </label>
                    <select
                      id="exp-baseline"
                      {...register('baseline')}
                      className="w-full px-2.5 py-1.5 border border-[#E6E9EF] rounded-md bg-white"
                    >
                      <option value="MNEMO v2">MNEMO v2</option>
                      <option value="MNEMO without CKE">MNEMO without CKE</option>
                      <option value="Graphiti">Graphiti</option>
                      <option value="Mem0">Mem0</option>
                      <option value="Graph RAG">Graph RAG</option>
                      <option value="Vector RAG">Vector RAG</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label htmlFor="exp-provider" className="block font-medium text-[#171A22] mb-1">
                      Model provider
                    </label>
                    <select
                      id="exp-provider"
                      {...register('modelProvider')}
                      className="w-full px-2.5 py-1.5 border border-[#E6E9EF] rounded-md bg-white"
                    >
                      <option value="Groq (GPT OSS 120B)">Groq (GPT OSS 120B)</option>
                      <option value="Groq (GPT OSS 20B)">Groq (GPT OSS 20B)</option>
                      <option value="Groq (Qwen 3.8 27B)">Groq (Qwen 3.8 27B)</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="exp-split" className="block font-medium text-[#171A22] mb-1">
                      Split
                    </label>
                    <select
                      id="exp-split"
                      {...register('evaluationSplit')}
                      className="w-full px-2.5 py-1.5 border border-[#E6E9EF] rounded-md bg-white"
                    >
                      <option value="temporal-holdout">temporal-holdout</option>
                      <option value="validation">validation</option>
                      <option value="test">test</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label htmlFor="exp-embedding" className="block font-medium text-[#171A22] mb-1">
                    Embedding model
                  </label>
                  <select
                    id="exp-embedding"
                    {...register('embeddingModel')}
                    className="w-full px-2.5 py-1.5 border border-[#E6E9EF] rounded-md bg-white font-mono"
                  >
                    <option value="BAAI/bge-large-en-v1.5">BAAI/bge-large-en-v1.5</option>
                    <option value="sentence-transformers/all-mpnet-base-v2">
                      sentence-transformers/all-mpnet-base-v2
                    </option>
                    <option value="intfloat/e5-large-v2">intfloat/e5-large-v2</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="exp-threshold" className="block font-medium text-[#171A22] mb-1">
                    CKE conflict threshold (0.40 – 0.95)
                  </label>
                  <input
                    id="exp-threshold"
                    type="number"
                    step="0.01"
                    {...register('ckeThreshold', { valueAsNumber: true })}
                    className="w-full px-3 py-1.5 border border-[#E6E9EF] rounded-md font-mono"
                  />
                </div>

                <div className="space-y-2 pt-1">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      {...register('quarantineEnabled')}
                      className="accent-[#315EBD]"
                    />
                    <span>Enable conflict quarantine gate</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      {...register('temporalReasoning')}
                      className="accent-[#315EBD]"
                    />
                    <span>Enable bi-temporal reasoning</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      {...register('provenanceWeighting')}
                      className="accent-[#315EBD]"
                    />
                    <span>Enable source provenance weighting</span>
                  </label>
                </div>

                <button
                  type="submit"
                  disabled={runMutation.isPending}
                  className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5" />
                  {runMutation.isPending ? 'Executing run...' : 'Run configured benchmark'}
                </button>
              </form>
            </section>
          </div>

          {/* Ablation Studies Table */}
          <section
            aria-labelledby="ablation-heading"
            className="bg-white border border-[#E6E9EF] rounded-md p-5 space-y-4"
          >
            <div>
              <h2 id="ablation-heading" className="text-sm font-semibold text-[#171A22]">
                Ablation Studies
              </h2>
              <p className="text-xs text-[#626B78] mt-0.5">
                Controlled component removal isolating the contribution of CKE, bi-temporal tracking, provenance, quarantine, and confidence evaluation.
              </p>
            </div>
            <div className="overflow-x-auto border border-[#E6E9EF] rounded-md">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-[#F7F8FA] border-b border-[#E6E9EF] font-mono text-[11px] text-[#626B78]">
                    <th className="py-2.5 px-4 font-medium">Configuration</th>
                    <th className="py-2.5 px-4 font-medium">Disabled Component</th>
                    <th className="py-2.5 px-4 font-medium text-right">Answer Acc.</th>
                    <th className="py-2.5 px-4 font-medium text-right">Stale-Fact Err.</th>
                    <th className="py-2.5 px-4 font-medium text-right">Temporal Acc.</th>
                    <th className="py-2.5 px-4 font-medium text-right">Consistency</th>
                    <th className="py-2.5 px-4 font-medium text-right">Delta vs Full</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E6E9EF]">
                  {data.ablations.map((row) => (
                    <tr
                      key={row.configuration}
                      className={row.deltaFromFullMnemo === 0 ? 'bg-[#EAF0FC]/35' : ''}
                    >
                      <td className="py-2.5 px-4 font-medium text-[#171A22]">
                        {row.configuration}
                      </td>
                      <td className="py-2.5 px-4 text-[#626B78]">{row.disabledModule}</td>
                      <td className="py-2.5 px-4 font-mono text-right tabular-nums">
                        {row.answerAccuracy.toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-4 font-mono text-right tabular-nums text-[#C45C62]">
                        {row.staleFactErrorRate.toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-4 font-mono text-right tabular-nums">
                        {row.temporalRetrievalAccuracy.toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-4 font-mono text-right tabular-nums">
                        {row.memoryConsistency.toFixed(1)}%
                      </td>
                      <td
                        className={`py-2.5 px-4 font-mono text-right tabular-nums font-medium ${
                          row.deltaFromFullMnemo < 0 ? 'text-[#C45C62]' : 'text-[#26966D]'
                        }`}
                      >
                        {row.deltaFromFullMnemo === 0
                          ? 'Ref'
                          : `${row.deltaFromFullMnemo.toFixed(1)}%`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {showRawJson && (
            <section aria-label="Raw evaluation results JSON" className="bg-white border border-[#E6E9EF] rounded-md p-5">
              <h2 className="text-xs font-semibold text-[#171A22] mb-2">Raw Evaluation Payload</h2>
              <pre className="p-4 bg-[#F7F8FA] border border-[#E6E9EF] rounded text-[11px] font-mono text-[#171A22] overflow-x-auto max-h-96">
                {JSON.stringify(data, null, 2)}
              </pre>
            </section>
          )}
        </>
      )}
    </div>
  );
}
