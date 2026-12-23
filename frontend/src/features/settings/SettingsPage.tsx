import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Save, Shield } from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import type { MnemoSettings } from '../../types/mnemo';
import {
  DemonstrationNotice,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
  ServiceStatusLabel,
} from '../../components/ui/CkePrimitives';

type SettingsTab = 'general' | 'llm' | 'embeddings' | 'neo4j' | 'policies' | 'security';

const TABS: Array<{ id: SettingsTab; label: string }> = [
  { id: 'general', label: 'General' },
  { id: 'llm', label: 'LLM providers' },
  { id: 'embeddings', label: 'Embeddings' },
  { id: 'neo4j', label: 'Neo4j' },
  { id: 'policies', label: 'Memory policies' },
  { id: 'security', label: 'Security' },
];

export function SettingsPage() {
  const [activeTab, setActiveTab] = useState<SettingsTab>('general');
  const [draft, setDraft] = useState<MnemoSettings | null>(null);
  const [savedBanner, setSavedBanner] = useState(false);
  const queryClient = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['settings'],
    queryFn: ({ signal }) => mnemoApi.getSettings(signal),
  });

  useEffect(() => {
    if (data?.settings && !draft) {
      setDraft(data.settings);
    }
  }, [data, draft]);

  const saveMutation = useMutation({
    mutationFn: (payload: MnemoSettings) => mnemoApi.updateSettings(payload),
    onSuccess: (res) => {
      setDraft(res.settings);
      queryClient.invalidateQueries({ queryKey: ['settings'] });
      queryClient.invalidateQueries({ queryKey: ['overview'] });
      setSavedBanner(true);
      window.setTimeout(() => setSavedBanner(false), 3000);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="System / Settings"
        title="Settings"
        subtitle="Configure workspace preferences, provider telemetry, Neo4j graph bounds, and CKE memory policies."
        actions={
          <button
            type="button"
            disabled={!draft || saveMutation.isPending}
            onClick={() => draft && saveMutation.mutate(draft)}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] disabled:opacity-50"
          >
            {savedBanner ? <Check className="w-3.5 h-3.5" /> : <Save className="w-3.5 h-3.5" />}
            {saveMutation.isPending ? 'Saving...' : savedBanner ? 'Saved' : 'Save changes'}
          </button>
        }
      />

      {data?.dataMode === 'demonstration' && (
        <DemonstrationNotice
          compact
          message="API keys and database credentials are managed server-side via environment variables and are never exposed to the browser."
        />
      )}

      {isLoading && <LoadingBlock rows={5} />}
      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to load MNEMO settings.'}
          onRetry={() => refetch()}
        />
      )}

      {draft && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Section Navigation */}
          <nav
            aria-label="Settings sections"
            className="lg:col-span-3 bg-white border border-[#E6E9EF] rounded-md p-2 flex lg:flex-col gap-1 overflow-x-auto"
          >
            {TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`px-3 py-2 text-left text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                  activeTab === tab.id
                    ? 'bg-[#EAF0FC] text-[#315EBD]'
                    : 'text-[#626B78] hover:bg-[#F7F8FA] hover:text-[#171A22]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </nav>

          {/* Settings Panel */}
          <section className="lg:col-span-9 bg-white border border-[#E6E9EF] rounded-md p-6 space-y-5">
            {activeTab === 'general' && (
              <div className="space-y-4">
                <div className="pb-3 border-b border-[#E6E9EF]">
                  <h2 className="text-sm font-semibold text-[#171A22]">General Workspace</h2>
                  <p className="text-xs text-[#626B78] mt-0.5">
                    Workspace identity, default bi-temporal axis, and backend API base endpoint.
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label htmlFor="set-ws-name" className="block font-medium text-[#171A22] mb-1">
                      Workspace name
                    </label>
                    <input
                      id="set-ws-name"
                      type="text"
                      value={draft.general.workspaceName}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          general: { ...draft.general, workspaceName: e.target.value },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md"
                    />
                  </div>
                  <div>
                    <label htmlFor="set-group" className="block font-medium text-[#171A22] mb-1">
                      Research group
                    </label>
                    <input
                      id="set-group"
                      type="text"
                      value={draft.general.researchGroup}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          general: { ...draft.general, researchGroup: e.target.value },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md"
                    />
                  </div>
                  <div>
                    <label htmlFor="set-tz" className="block font-medium text-[#171A22] mb-1">
                      Display timezone
                    </label>
                    <select
                      id="set-tz"
                      value={draft.general.timezone}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          general: { ...draft.general, timezone: e.target.value },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md bg-white"
                    >
                      <option value="UTC">UTC (Recommended for bi-temporal audit)</option>
                      <option value="Europe/Zurich">Europe/Zurich</option>
                      <option value="America/Los_Angeles">America/Los_Angeles</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="set-api-url" className="block font-medium text-[#171A22] mb-1">
                      Active API Base URL
                    </label>
                    <input
                      id="set-api-url"
                      type="text"
                      readOnly
                      value={mnemoApi.getApiBaseUrl()}
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md bg-[#F7F8FA] font-mono text-[#626B78]"
                    />
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'llm' && (
              <div className="space-y-4">
                <div className="pb-3 border-b border-[#E6E9EF] flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-semibold text-[#171A22]">LLM Providers (Groq)</h2>
                    <p className="text-xs text-[#626B78] mt-0.5">
                      Configure extraction and CKE reasoning model parameters. Secrets stay strictly server-side.
                    </p>
                  </div>
                  <ServiceStatusLabel status={draft.llmProvider.health} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label htmlFor="set-llm-model" className="block font-medium text-[#171A22] mb-1">
                      Model selection
                    </label>
                    <select
                      id="set-llm-model"
                      value={draft.llmProvider.model}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          llmProvider: { ...draft.llmProvider, model: e.target.value },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md bg-white font-mono"
                    >
                      <option value="llama-3.3-70b-versatile">llama-3.3-70b-versatile</option>
                      <option value="qwen-2.5-72b-instruct">qwen-2.5-72b-instruct</option>
                      <option value="mixtral-8x7b-32768">mixtral-8x7b-32768</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="set-llm-temp" className="block font-medium text-[#171A22] mb-1">
                      Sampling temperature
                    </label>
                    <input
                      id="set-llm-temp"
                      type="number"
                      step="0.05"
                      min="0"
                      max="1"
                      value={draft.llmProvider.temperature}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          llmProvider: {
                            ...draft.llmProvider,
                            temperature: Number(e.target.value),
                          },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                </div>
                <p className="text-xs text-[#626B78] p-3 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md">
                  Server-side secret status:{' '}
                  <span className="font-mono font-medium text-[#171A22]">
                    {draft.llmProvider.apiKeyConfigured
                      ? 'GROQ_API_KEY configured in server environment'
                      : 'GROQ_API_KEY not set — configure via server environment variables'}
                  </span>
                </p>
              </div>
            )}

            {activeTab === 'embeddings' && (
              <div className="space-y-4">
                <div className="pb-3 border-b border-[#E6E9EF] flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-semibold text-[#171A22]">
                      Sentence Transformer Embeddings
                    </h2>
                    <p className="text-xs text-[#626B78] mt-0.5">
                      Dense vector representation settings for candidate fact alignment.
                    </p>
                  </div>
                  <ServiceStatusLabel status={draft.embeddings.health} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label htmlFor="set-emb-model" className="block font-medium text-[#171A22] mb-1">
                      Embedding model
                    </label>
                    <select
                      id="set-emb-model"
                      value={draft.embeddings.model}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          embeddings: { ...draft.embeddings, model: e.target.value },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md bg-white font-mono"
                    >
                      <option value="BAAI/bge-large-en-v1.5">BAAI/bge-large-en-v1.5</option>
                      <option value="intfloat/e5-large-v2">intfloat/e5-large-v2</option>
                      <option value="sentence-transformers/all-mpnet-base-v2">
                        sentence-transformers/all-mpnet-base-v2
                      </option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="set-emb-dim" className="block font-medium text-[#171A22] mb-1">
                      Vector dimensions
                    </label>
                    <input
                      id="set-emb-dim"
                      type="number"
                      value={draft.embeddings.dimensions}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          embeddings: { ...draft.embeddings, dimensions: Number(e.target.value) },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                </div>
                <label className="flex items-center gap-2 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={draft.embeddings.normalizeVectors}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        embeddings: { ...draft.embeddings, normalizeVectors: e.target.checked },
                      })
                    }
                    className="accent-[#315EBD]"
                  />
                  <span>L2-normalize embedding vectors prior to cosine similarity indexing</span>
                </label>
              </div>
            )}

            {activeTab === 'neo4j' && (
              <div className="space-y-4">
                <div className="pb-3 border-b border-[#E6E9EF] flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-semibold text-[#171A22]">Neo4j Graph Store</h2>
                    <p className="text-xs text-[#626B78] mt-0.5">
                      Bi-temporal database configuration and explorer subgraph performance limits.
                    </p>
                  </div>
                  <ServiceStatusLabel status={draft.neo4j.connectionStatus} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label htmlFor="set-neo-db" className="block font-medium text-[#171A22] mb-1">
                      Database name
                    </label>
                    <input
                      id="set-neo-db"
                      type="text"
                      value={draft.neo4j.databaseName}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          neo4j: { ...draft.neo4j, databaseName: e.target.value },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                  <div>
                    <label htmlFor="set-neo-limit" className="block font-medium text-[#171A22] mb-1">
                      Max subgraph nodes per query
                    </label>
                    <input
                      id="set-neo-limit"
                      type="number"
                      min={20}
                      max={500}
                      value={draft.neo4j.maxSubgraphNodes}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          neo4j: { ...draft.neo4j, maxSubgraphNodes: Number(e.target.value) },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'policies' && (
              <div className="space-y-4">
                <div className="pb-3 border-b border-[#E6E9EF]">
                  <h2 className="text-sm font-semibold text-[#171A22]">
                    CKE Memory Evolution Policies
                  </h2>
                  <p className="text-xs text-[#626B78] mt-0.5">
                    Adjust classification thresholds, conflict quarantine gates, and bi-temporal retention.
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label htmlFor="pol-novelty" className="block font-medium text-[#171A22] mb-1">
                      Novelty similarity ceiling
                    </label>
                    <input
                      id="pol-novelty"
                      type="number"
                      step="0.01"
                      min={0.1}
                      max={0.8}
                      value={draft.memoryPolicies.noveltySimilarityCeiling}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          memoryPolicies: {
                            ...draft.memoryPolicies,
                            noveltySimilarityCeiling: Number(e.target.value),
                          },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                  <div>
                    <label htmlFor="pol-reinforce" className="block font-medium text-[#171A22] mb-1">
                      Reinforcement similarity floor
                    </label>
                    <input
                      id="pol-reinforce"
                      type="number"
                      step="0.01"
                      min={0.5}
                      max={0.99}
                      value={draft.memoryPolicies.reinforcementSimilarityFloor}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          memoryPolicies: {
                            ...draft.memoryPolicies,
                            reinforcementSimilarityFloor: Number(e.target.value),
                          },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                  <div>
                    <label htmlFor="pol-conflict" className="block font-medium text-[#171A22] mb-1">
                      Conflict contradiction threshold
                    </label>
                    <input
                      id="pol-conflict"
                      type="number"
                      step="0.01"
                      min={0.3}
                      max={0.95}
                      value={draft.memoryPolicies.conflictContradictionThreshold}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          memoryPolicies: {
                            ...draft.memoryPolicies,
                            conflictContradictionThreshold: Number(e.target.value),
                          },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                  <div>
                    <label htmlFor="pol-retention" className="block font-medium text-[#171A22] mb-1">
                      Historical retention (days)
                    </label>
                    <input
                      id="pol-retention"
                      type="number"
                      min={30}
                      max={3650}
                      value={draft.memoryPolicies.retentionDays}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          memoryPolicies: {
                            ...draft.memoryPolicies,
                            retentionDays: Number(e.target.value),
                          },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                </div>
                <div className="space-y-2 pt-2">
                  <label className="flex items-center gap-2 text-xs cursor-pointer">
                    <input
                      type="checkbox"
                      checked={draft.memoryPolicies.quarantineContestedFacts}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          memoryPolicies: {
                            ...draft.memoryPolicies,
                            quarantineContestedFacts: e.target.checked,
                          },
                        })
                      }
                      className="accent-[#315EBD]"
                    />
                    <span>Automatically quarantine contested claims in Conflict Observatory</span>
                  </label>
                  <label className="flex items-center gap-2 text-xs cursor-pointer">
                    <input
                      type="checkbox"
                      checked={draft.memoryPolicies.requireRationaleOnResolution}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          memoryPolicies: {
                            ...draft.memoryPolicies,
                            requireRationaleOnResolution: e.target.checked,
                          },
                        })
                      }
                      className="accent-[#315EBD]"
                    />
                    <span>Require auditable rationale before committing conflict resolutions</span>
                  </label>
                </div>
              </div>
            )}

            {activeTab === 'security' && (
              <div className="space-y-4">
                <div className="pb-3 border-b border-[#E6E9EF] flex items-center gap-2">
                  <Shield className="w-4 h-4 text-[#315EBD]" />
                  <div>
                    <h2 className="text-sm font-semibold text-[#171A22]">Security &amp; Audit</h2>
                    <p className="text-xs text-[#626B78] mt-0.5">
                      Operator identity attribution, session timeout, and mutation auditing.
                    </p>
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label htmlFor="sec-operator" className="block font-medium text-[#171A22] mb-1">
                      Active operator name
                    </label>
                    <input
                      id="sec-operator"
                      type="text"
                      value={draft.security.currentOperator}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          security: { ...draft.security, currentOperator: e.target.value },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md"
                    />
                  </div>
                  <div>
                    <label htmlFor="sec-role" className="block font-medium text-[#171A22] mb-1">
                      Workspace role
                    </label>
                    <select
                      id="sec-role"
                      value={draft.security.operatorRole}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          security: {
                            ...draft.security,
                            operatorRole: e.target.value as MnemoSettings['security']['operatorRole'],
                          },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md bg-white"
                    >
                      <option value="Research Lead">Research Lead</option>
                      <option value="Memory Auditor">Memory Auditor</option>
                      <option value="Read-Only Observer">Read-Only Observer</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="sec-timeout" className="block font-medium text-[#171A22] mb-1">
                      Session timeout (minutes)
                    </label>
                    <input
                      id="sec-timeout"
                      type="number"
                      min={15}
                      max={480}
                      value={draft.security.sessionTimeoutMinutes}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          security: {
                            ...draft.security,
                            sessionTimeoutMinutes: Number(e.target.value),
                          },
                        })
                      }
                      className="w-full px-3 py-2 border border-[#E6E9EF] rounded-md font-mono"
                    />
                  </div>
                </div>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
