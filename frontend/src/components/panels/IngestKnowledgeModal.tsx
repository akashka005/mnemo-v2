import { useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { X } from 'lucide-react';
import { z } from 'zod';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { SourceIngestionSchema } from '../../types/mnemo';

type IngestionFormValues = z.infer<typeof SourceIngestionSchema>;

export function IngestKnowledgeModal() {
  const open = useUiStore((s) => s.ingestModalOpen);
  const setOpen = useUiStore((s) => s.setIngestModalOpen);
  const pushNotification = useUiStore((s) => s.pushNotification);
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<IngestionFormValues>({
    resolver: zodResolver(SourceIngestionSchema),
    defaultValues: {
      title: '',
      type: 'text',
      origin: '',
      reliabilityTier: 'verified_internal',
      content: '',
      validFrom: new Date().toISOString().slice(0, 10),
    },
  });

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, setOpen]);

  const mutation = useMutation({
    mutationFn: (values: IngestionFormValues) => mnemoApi.ingestSource(values),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['overview'] });
      queryClient.invalidateQueries({ queryKey: ['graph'] });
      queryClient.invalidateQueries({ queryKey: ['decisions'] });
      queryClient.invalidateQueries({ queryKey: ['conflicts'] });
      queryClient.invalidateQueries({ queryKey: ['timeline'] });
      queryClient.invalidateQueries({ queryKey: ['sources'] });

      pushNotification({
        title: `Source ingested: ${res.source.id}`,
        detail: `${res.createdDecisions.length} CKE decision(s) recorded, ${res.createdConflicts.length} conflict(s) detected.`,
        route: `/sources?sourceId=${encodeURIComponent(res.source.id)}`,
      });
      reset();
      setOpen(false);
    },
  });

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Ingest knowledge into MNEMO"
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setOpen(false)}
            className="fixed inset-0 bg-[#171A22]/30"
          />
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 6 }}
            transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
            className="relative z-10 w-full max-w-xl bg-white border border-[#E6E9EF] rounded-md overflow-hidden shadow-lg"
          >
            <div className="px-6 py-4 border-b border-[#E6E9EF] flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-[#171A22]">Ingest Knowledge</h2>
                <p className="text-xs text-[#626B78] mt-0.5">
                  Extract structured claims and evaluate them through the CKE classifier.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close ingest modal"
                className="p-1.5 text-[#626B78] hover:text-[#171A22] rounded"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form
              onSubmit={handleSubmit((values) => mutation.mutate(values))}
              className="p-6 space-y-4"
              noValidate
            >
              <div>
                <label htmlFor="ingest-title" className="block text-xs font-medium text-[#171A22] mb-1">
                  Source title
                </label>
                <input
                  id="ingest-title"
                  type="text"
                  {...register('title')}
                  placeholder="e.g. Retrieval Benchmark Update #52"
                  className="w-full px-3 py-2 text-sm bg-white border border-[#E6E9EF] rounded-md text-[#171A22] focus:border-[#315EBD] focus:outline-none"
                />
                {errors.title && (
                  <p className="text-xs text-[#C45C62] mt-1">{errors.title.message}</p>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label htmlFor="ingest-type" className="block text-xs font-medium text-[#171A22] mb-1">
                    Source type
                  </label>
                  <select
                    id="ingest-type"
                    {...register('type')}
                    className="w-full px-3 py-2 text-sm bg-white border border-[#E6E9EF] rounded-md text-[#171A22]"
                  >
                    <option value="text">Text</option>
                    <option value="document">Document</option>
                    <option value="conversation">Conversation</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="ingest-reliability" className="block text-xs font-medium text-[#171A22] mb-1">
                    Reliability tier
                  </label>
                  <select
                    id="ingest-reliability"
                    {...register('reliabilityTier')}
                    className="w-full px-3 py-2 text-sm bg-white border border-[#E6E9EF] rounded-md text-[#171A22]"
                  >
                    <option value="primary_peer_reviewed">Primary peer-reviewed</option>
                    <option value="verified_internal">Verified internal</option>
                    <option value="external_report">External report</option>
                    <option value="unverified_transcript">Unverified transcript</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="ingest-valid-from" className="block text-xs font-medium text-[#171A22] mb-1">
                    Valid from date
                  </label>
                  <input
                    id="ingest-valid-from"
                    type="date"
                    {...register('validFrom')}
                    className="w-full px-3 py-2 text-sm bg-white border border-[#E6E9EF] rounded-md text-[#171A22] font-mono"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="ingest-origin" className="block text-xs font-medium text-[#171A22] mb-1">
                  Origin reference / URI
                </label>
                <input
                  id="ingest-origin"
                  type="text"
                  {...register('origin')}
                  placeholder="e.g. reports/2026-12/encoder-audit.md"
                  className="w-full px-3 py-2 text-sm bg-white border border-[#E6E9EF] rounded-md text-[#171A22] font-mono focus:border-[#315EBD] focus:outline-none"
                />
                {errors.origin && (
                  <p className="text-xs text-[#C45C62] mt-1">{errors.origin.message}</p>
                )}
              </div>

              <div>
                <label htmlFor="ingest-content" className="block text-xs font-medium text-[#171A22] mb-1">
                  Claims or source text
                </label>
                <textarea
                  id="ingest-content"
                  rows={4}
                  {...register('content')}
                  placeholder={'Use natural sentences or explicit triples:\nMNEMO v2 Engine | observed_update_latency | 74ms p95 CKE Latency'}
                  className="w-full px-3 py-2 text-sm bg-white border border-[#E6E9EF] rounded-md text-[#171A22] font-mono focus:border-[#315EBD] focus:outline-none"
                />
                {errors.content && (
                  <p className="text-xs text-[#C45C62] mt-1">{errors.content.message}</p>
                )}
              </div>

              {mutation.isError && (
                <p role="alert" className="text-xs text-[#C45C62]">
                  {mutation.error instanceof Error
                    ? mutation.error.message
                    : 'Ingestion failed.'}
                </p>
              )}

              <div className="pt-2 flex items-center justify-end gap-2.5 border-t border-[#E6E9EF]">
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  className="px-4 py-2 text-xs font-medium text-[#626B78] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={mutation.isPending}
                  className="px-4 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] disabled:opacity-60 transition-colors"
                >
                  {mutation.isPending ? 'Classifying & ingesting...' : 'Run CKE ingestion'}
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
