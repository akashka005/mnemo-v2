import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, Search, X } from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { CkeStateLabel } from '../ui/CkePrimitives';

const KIND_LABELS: Record<string, string> = {
  entity: 'Entity',
  fact: 'Fact',
  decision: 'Decision',
  source: 'Source',
  conflict: 'Conflict',
  event: 'Event',
};

export function GlobalSearchModal() {
  const open = useUiStore((s) => s.globalSearchOpen);
  const setOpen = useUiStore((s) => s.setGlobalSearchOpen);
  const openDecisionInspector = useUiStore((s) => s.openDecisionInspector);
  const navigate = useNavigate();

  const [query, setQuery] = useState('');
  const [debounced, setDebounced] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onGlobalKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setOpen(!open);
      } else if (e.key === 'Escape' && open) {
        setOpen(false);
      }
    };
    window.addEventListener('keydown', onGlobalKey);
    return () => window.removeEventListener('keydown', onGlobalKey);
  }, [open, setOpen]);

  useEffect(() => {
    if (open) {
      setTimeout(() => inputRef.current?.focus(), 40);
    } else {
      setQuery('');
      setDebounced('');
      setActiveIndex(0);
    }
  }, [open]);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), 150);
    return () => window.clearTimeout(timer);
  }, [query]);

  const { data, isFetching } = useQuery({
    queryKey: ['global-search', debounced],
    queryFn: ({ signal }) => mnemoApi.search(debounced, signal),
    enabled: open && debounced.length > 0,
  });

  const results = data?.results || [];

  useEffect(() => {
    setActiveIndex(0);
  }, [debounced]);

  const selectResult = (item: (typeof results)[number]) => {
    setOpen(false);
    if (item.kind === 'decision') {
      navigate('/decisions');
      openDecisionInspector(item.id);
      return;
    }
    navigate(item.route);
  };

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] px-4"
          role="dialog"
          aria-modal="true"
          aria-label="Global MNEMO search"
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.14 }}
            onClick={() => setOpen(false)}
            className="fixed inset-0 bg-[#171A22]/30"
          />
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
            className="relative z-10 w-full max-w-2xl bg-white border border-[#E6E9EF] rounded-md overflow-hidden shadow-lg"
          >
            <div className="flex items-center gap-3 px-4 py-3 border-b border-[#E6E9EF]">
              <Search className="w-4 h-4 text-[#626B78] shrink-0" />
              <label htmlFor="global-search-input" className="sr-only">
                Search entities, facts, decisions, sources, conflicts, and historical events
              </label>
              <input
                ref={inputRef}
                id="global-search-input"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    setActiveIndex((i) => Math.min(results.length - 1, i + 1));
                  } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    setActiveIndex((i) => Math.max(0, i - 1));
                  } else if (e.key === 'Enter' && results[activeIndex]) {
                    e.preventDefault();
                    selectResult(results[activeIndex]);
                  }
                }}
                placeholder="Search entities, facts, decisions, conflicts, sources, or events..."
                className="w-full text-sm text-[#171A22] placeholder:text-[#929AA6] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close global search"
                className="p-1 text-[#626B78] hover:text-[#171A22] rounded"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="max-h-[60vh] overflow-y-auto">
              {!debounced && (
                <div className="p-5 text-xs text-[#626B78] space-y-3">
                  <p className="font-medium text-[#171A22]">Suggested cognitive lookups</p>
                  <div className="flex flex-wrap gap-2">
                    {['MNEMO v2', 'CONF-2026-01', 'LongMemEval', 'latency', 'BGE-Large', 'DEC-2026-106'].map(
                      (suggestion) => (
                        <button
                          key={suggestion}
                          type="button"
                          onClick={() => setQuery(suggestion)}
                          className="px-2.5 py-1 text-xs font-mono text-[#171A22] bg-[#F7F8FA] border border-[#E6E9EF] rounded hover:bg-[#EAF0FC] hover:text-[#315EBD] transition-colors"
                        >
                          {suggestion}
                        </button>
                      )
                    )}
                  </div>
                </div>
              )}

              {debounced && isFetching && (
                <div className="p-5 text-xs text-[#626B78]">Searching cognitive index...</div>
              )}

              {debounced && !isFetching && results.length === 0 && (
                <div className="p-6 text-center text-sm text-[#626B78]">
                  No matching entities, facts, decisions, conflicts, or sources for “{debounced}”.
                </div>
              )}

              {results.length > 0 && (
                <ul role="listbox" aria-label="Search results" className="divide-y divide-[#E6E9EF]">
                  {results.map((item, idx) => (
                    <li key={`${item.kind}-${item.id}`} role="option" aria-selected={idx === activeIndex}>
                      <button
                        type="button"
                        onClick={() => selectResult(item)}
                        onMouseEnter={() => setActiveIndex(idx)}
                        className={`w-full text-left px-4 py-3 flex items-center justify-between gap-4 transition-colors ${
                          idx === activeIndex ? 'bg-[#EAF0FC]/60' : 'bg-white hover:bg-[#F7F8FA]'
                        }`}
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-2 text-xs text-[#626B78]">
                            <span className="font-mono font-medium text-[#315EBD]">
                              {KIND_LABELS[item.kind]}
                            </span>
                            <span aria-hidden="true">·</span>
                            <span className="font-mono">{item.id}</span>
                            {item.ckeState && (
                              <>
                                <span aria-hidden="true">·</span>
                                <CkeStateLabel state={item.ckeState} compact />
                              </>
                            )}
                          </div>
                          <p className="text-sm font-medium text-[#171A22] truncate mt-0.5">
                            {item.title}
                          </p>
                          <p className="text-xs text-[#626B78] truncate mt-0.5">{item.subtitle}</p>
                        </div>
                        <ArrowRight className="w-4 h-4 text-[#929AA6] shrink-0" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="px-4 py-2 bg-[#F7F8FA] border-t border-[#E6E9EF] flex items-center justify-between text-[11px] font-mono text-[#929AA6]">
              <span>↑↓ Navigate · Enter Open · Esc Close</span>
              <span>Unified CKE Relevance Index</span>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
