import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate, useSearchParams } from 'react-router-dom';
import ForceGraph2D, { type ForceGraphMethods } from 'react-force-graph-2d';
import {
  ArrowUpRight,
  Clock,
  Download,
  Eye,
  EyeOff,
  Filter,
  Focus,
  Maximize2,
  RotateCcw,
  Search,
} from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import type { CKEState, EntityCategory, EntityNode, FactRecord } from '../../types/mnemo';
import {
  CKE_META,
  ENTITY_CATEGORY_COLORS,
  formatPercent,
  formatShortDate,
  formatUtcTimestamp,
} from '../../utils/format';
import {
  CkeStateLabel,
  DemonstrationNotice,
  EmptyBlock,
  ErrorBlock,
  LoadingBlock,
  PageHeader,
} from '../../components/ui/CkePrimitives';

const ALL_CATEGORIES: EntityCategory[] = [
  'Model',
  'Organization',
  'Person',
  'Protocol',
  'Dataset',
  'Metric',
  'Location',
];

const ALL_STATES: CKEState[] = ['novel', 'reinforcing', 'superseding', 'contested'];

interface GraphNodeObject extends EntityNode {
  x?: number;
  y?: number;
}

interface GraphLinkObject {
  source: string | GraphNodeObject;
  target: string | GraphNodeObject;
  fact: FactRecord;
}

export function KnowledgeGraphPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const openDecisionInspector = useUiStore((s) => s.openDecisionInspector);

  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCategories, setSelectedCategories] = useState<EntityCategory[]>([]);
  const [selectedStates, setSelectedStates] = useState<CKEState[]>([]);
  const [selectedPredicate, setSelectedPredicate] = useState<string>('all');
  const [asOfDate, setAsOfDate] = useState<string>('');
  const [nodeLimit, setNodeLimit] = useState<number>(100);
  const [colorMode, setColorMode] = useState<'category' | 'cke'>('cke');
  const [hideUnrelated, setHideUnrelated] = useState<boolean>(false);
  const [showFiltersMobile, setShowFiltersMobile] = useState<boolean>(false);

  const [selectedEntityId, setSelectedEntityId] = useState<string | null>(
    searchParams.get('entityId')
  );
  const [selectedFactId, setSelectedFactId] = useState<string | null>(searchParams.get('factId'));
  const [hoveredLabel, setHoveredLabel] = useState<string | null>(null);

  const canvasContainerRef = useRef<HTMLDivElement>(null);
  const fgRef = useRef<ForceGraphMethods | undefined>(undefined);
  const [dimensions, setDimensions] = useState({ width: 720, height: 560 });

  useEffect(() => {
    const el = canvasContainerRef.current;
    if (!el) return;
    const updateSize = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 120 && rect.height > 120) {
        setDimensions({
          width: Math.floor(rect.width),
          height: Math.floor(rect.height),
        });
      }
    };
    updateSize();
    const observer = new ResizeObserver(updateSize);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [
      'graph',
      nodeLimit,
      selectedCategories.join(','),
      selectedStates.join(','),
      selectedPredicate,
      searchTerm,
      asOfDate,
    ],
    queryFn: ({ signal }) =>
      mnemoApi.getGraph(
        {
          limit: nodeLimit,
          categories: selectedCategories,
          states: selectedStates,
          predicates: selectedPredicate !== 'all' ? [selectedPredicate] : undefined,
          q: searchTerm || undefined,
          asOf: asOfDate ? `${asOfDate}T23:59:59Z` : undefined,
        },
        signal
      ),
  });

  // Sync URL selection changes
  useEffect(() => {
    const eId = searchParams.get('entityId');
    const fId = searchParams.get('factId');
    if (eId) setSelectedEntityId(eId);
    if (fId) setSelectedFactId(fId);
  }, [searchParams]);

  // Select default fact/entity on initial load if none selected
  useEffect(() => {
    if (!data) return;
    if (!selectedEntityId && !selectedFactId && data.nodes.length > 0) {
      setSelectedEntityId(data.nodes[0].id);
    }
  }, [data, selectedEntityId, selectedFactId]);

  const allPredicates = useMemo(() => {
    if (!data) return [];
    return Array.from(new Set(data.edges.map((e) => e.predicate))).sort();
  }, [data]);

  const selectedEntity = useMemo(
    () => data?.nodes.find((n) => n.id === selectedEntityId) || null,
    [data, selectedEntityId]
  );

  const selectedFact = useMemo(
    () => data?.edges.find((e) => e.id === selectedFactId) || null,
    [data, selectedFactId]
  );

  const neighborIds = useMemo(() => {
    const set = new Set<string>();
    if (!data) return set;
    if (selectedEntityId) {
      set.add(selectedEntityId);
      data.edges.forEach((e) => {
        if (e.subjectId === selectedEntityId) set.add(e.objectId);
        if (e.objectId === selectedEntityId) set.add(e.subjectId);
      });
    } else if (selectedFact) {
      set.add(selectedFact.subjectId);
      set.add(selectedFact.objectId);
    }
    return set;
  }, [data, selectedEntityId, selectedFact]);

  const graphData = useMemo(() => {
    if (!data) return { nodes: [] as GraphNodeObject[], links: [] as GraphLinkObject[] };
    const nodes =
      hideUnrelated && neighborIds.size > 0
        ? data.nodes.filter((n) => neighborIds.has(n.id))
        : data.nodes;
    const nodeIdSet = new Set(nodes.map((n) => n.id));
    const links: GraphLinkObject[] = data.edges
      .filter((e) => nodeIdSet.has(e.subjectId) && nodeIdSet.has(e.objectId))
      .map((fact) => ({
        source: fact.subjectId,
        target: fact.objectId,
        fact,
      }));
    return {
      nodes: nodes.map((n) => ({ ...n })),
      links,
    };
  }, [data, hideUnrelated, neighborIds]);

  // Tune D3 force layout spacing so node labels stay cleanly separated
  useEffect(() => {
    const fg = fgRef.current;
    if (!fg) return;
    const charge = fg.d3Force('charge') as { strength?: (n: number) => void } | undefined;
    if (charge?.strength) charge.strength(-380);
    const link = fg.d3Force('link') as { distance?: (n: number) => void } | undefined;
    if (link?.distance) link.distance(105);
    fg.d3ReheatSimulation();
  }, [graphData]);

  const connectedFacts = useMemo(() => {
    if (!data || !selectedEntityId) return [];
    return data.edges.filter(
      (e) => e.subjectId === selectedEntityId || e.objectId === selectedEntityId
    );
  }, [data, selectedEntityId]);

  const toggleCategory = (cat: EntityCategory) => {
    setSelectedCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  const toggleState = (st: CKEState) => {
    setSelectedStates((prev) =>
      prev.includes(st) ? prev.filter((s) => s !== st) : [...prev, st]
    );
  };

  const handleExportPng = () => {
    const canvas = canvasContainerRef.current?.querySelector('canvas');
    if (!canvas) return;
    const url = canvas.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = url;
    a.download = `mnemo-knowledge-graph-${new Date().toISOString().slice(0, 10)}.png`;
    a.click();
  };

  const handleResetLayout = () => {
    setSelectedCategories([]);
    setSelectedStates([]);
    setSelectedPredicate('all');
    setSearchTerm('');
    setAsOfDate('');
    setHideUnrelated(false);
    setTimeout(() => {
      fgRef.current?.zoomToFit(350, 48);
    }, 120);
  };

  return (
    <div className="space-y-5">
      <PageHeader
        breadcrumb="Workspace / Knowledge Graph"
        title="Knowledge Graph Explorer"
        subtitle="Inspect structured entities, bi-temporal relationships, and CKE state transitions."
        actions={
          <>
            <button
              type="button"
              onClick={() => setShowFiltersMobile((v) => !v)}
              className="lg:hidden inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md"
            >
              <Filter className="w-3.5 h-3.5" />
              Filters
            </button>
            <button
              type="button"
              onClick={() =>
                navigate(asOfDate ? `/timeline?at=${encodeURIComponent(asOfDate)}` : '/timeline')
              }
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA] transition-colors whitespace-nowrap"
            >
              <Clock className="w-3.5 h-3.5 text-[#626B78]" />
              Historical state
            </button>
            <button
              type="button"
              onClick={handleExportPng}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#171A22] bg-white border border-[#E6E9EF] rounded-md hover:bg-[#F7F8FA] transition-colors whitespace-nowrap"
            >
              <Download className="w-3.5 h-3.5 text-[#626B78]" />
              Export PNG
            </button>
          </>
        }
      />

      {data?.dataMode === 'demonstration' && <DemonstrationNotice compact />}

      {error && (
        <ErrorBlock
          message={error instanceof Error ? error.message : 'Unable to load knowledge graph.'}
          onRetry={() => refetch()}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left Filter Panel */}
        <aside
          aria-label="Graph filters"
          className={`lg:col-span-3 bg-white border border-[#E6E9EF] rounded-md p-4 space-y-5 ${
            showFiltersMobile ? 'block' : 'hidden lg:block'
          }`}
        >
          {/* Entity Search */}
          <div>
            <label htmlFor="graph-search" className="block text-xs font-medium text-[#171A22] mb-1.5">
              Search entities
            </label>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-[#929AA6] absolute left-2.5 top-2.5" />
              <input
                id="graph-search"
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Filter by name, alias, ID..."
                className="w-full pl-8 pr-3 py-1.5 text-xs bg-[#F7F8FA] border border-[#E6E9EF] rounded-md text-[#171A22] focus:bg-white focus:border-[#315EBD] focus:outline-none"
              />
            </div>
          </div>

          {/* Color Encoding Mode */}
          <div>
            <p className="text-xs font-medium text-[#171A22] mb-1.5">Node color encoding</p>
            <div className="grid grid-cols-2 p-0.5 bg-[#F0F2F5] rounded-md">
              <button
                type="button"
                onClick={() => setColorMode('cke')}
                className={`py-1 text-xs font-medium rounded transition-colors ${
                  colorMode === 'cke' ? 'bg-white text-[#171A22] shadow-xs' : 'text-[#626B78]'
                }`}
              >
                CKE State
              </button>
              <button
                type="button"
                onClick={() => setColorMode('category')}
                className={`py-1 text-xs font-medium rounded transition-colors ${
                  colorMode === 'category' ? 'bg-white text-[#171A22] shadow-xs' : 'text-[#626B78]'
                }`}
              >
                Category
              </button>
            </div>
          </div>

          {/* CKE State Filter */}
          <div>
            <p className="text-xs font-medium text-[#171A22] mb-2">CKE state filters</p>
            <div className="space-y-1.5">
              {ALL_STATES.map((state) => {
                const checked = selectedStates.includes(state);
                return (
                  <label key={state} className="flex items-center gap-2 text-xs cursor-pointer">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleState(state)}
                      className="rounded border-[#cfd5e0] accent-[#315EBD]"
                    />
                    <CkeStateLabel state={state} compact />
                  </label>
                );
              })}
            </div>
          </div>

          {/* Entity Categories */}
          <div>
            <p className="text-xs font-medium text-[#171A22] mb-2">Entity categories</p>
            <div className="grid grid-cols-2 gap-1.5">
              {ALL_CATEGORIES.map((cat) => {
                const active = selectedCategories.includes(cat);
                return (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => toggleCategory(cat)}
                    className={`px-2 py-1 text-left text-xs rounded border transition-colors truncate ${
                      active
                        ? 'bg-[#EAF0FC] border-[#315EBD] text-[#315EBD] font-medium'
                        : 'bg-white border-[#E6E9EF] text-[#626B78] hover:text-[#171A22]'
                    }`}
                  >
                    {cat}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Relationship Type Filter */}
          <div>
            <label htmlFor="graph-predicate" className="block text-xs font-medium text-[#171A22] mb-1.5">
              Relationship type
            </label>
            <select
              id="graph-predicate"
              value={selectedPredicate}
              onChange={(e) => setSelectedPredicate(e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs font-mono bg-white border border-[#E6E9EF] rounded-md text-[#171A22]"
            >
              <option value="all">All predicates ({allPredicates.length})</option>
              {allPredicates.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>

          {/* Temporal Filter & Graph Size Limit */}
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label htmlFor="graph-as-of" className="block text-xs font-medium text-[#171A22] mb-1">
                Valid as of
              </label>
              <input
                id="graph-as-of"
                type="date"
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                className="w-full px-2 py-1.5 text-xs font-mono bg-white border border-[#E6E9EF] rounded-md"
              />
            </div>
            <div>
              <label htmlFor="graph-limit" className="block text-xs font-medium text-[#171A22] mb-1">
                Node limit
              </label>
              <select
                id="graph-limit"
                value={nodeLimit}
                onChange={(e) => setNodeLimit(Number(e.target.value))}
                className="w-full px-2 py-1.5 text-xs font-mono bg-white border border-[#E6E9EF] rounded-md"
              >
                <option value={50}>50 nodes</option>
                <option value={100}>100 nodes</option>
                <option value={200}>200 nodes</option>
              </select>
            </div>
          </div>

          {/* Quick Accessible Entity Directory */}
          <div className="pt-3 border-t border-[#E6E9EF]">
            <p className="text-xs font-medium text-[#171A22] mb-2">
              Visible entities ({graphData.nodes.length})
            </p>
            <ul className="max-h-40 overflow-y-auto divide-y divide-[#E6E9EF] border border-[#E6E9EF] rounded-md">
              {graphData.nodes.map((node) => (
                <li key={node.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFactId(null);
                      setSelectedEntityId(node.id);
                      setSearchParams({ entityId: node.id });
                    }}
                    className={`w-full text-left px-2.5 py-1.5 text-xs flex items-center justify-between gap-2 transition-colors ${
                      selectedEntityId === node.id
                        ? 'bg-[#EAF0FC] text-[#315EBD] font-medium'
                        : 'bg-white text-[#171A22] hover:bg-[#F7F8FA]'
                    }`}
                  >
                    <span className="truncate">{node.label}</span>
                    <span className="font-mono text-[10px] text-[#929AA6] shrink-0">
                      {node.category}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </aside>

        {/* Center Interactive Force Graph Canvas */}
        <section
          aria-label="Interactive knowledge graph canvas"
          className="lg:col-span-6 bg-white border border-[#E6E9EF] rounded-md overflow-hidden flex flex-col"
        >
          {/* Graph Controls Toolbar */}
          <div className="px-3.5 py-2.5 border-b border-[#E6E9EF] bg-[#F7F8FA] flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="font-mono text-[#626B78] tabular-nums">
              {graphData.nodes.length} nodes · {graphData.links.length} facts
              {data?.truncated && ' (bounded)'}
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setHideUnrelated((v) => !v)}
                disabled={neighborIds.size === 0}
                className={`inline-flex items-center gap-1 px-2.5 py-1 rounded border text-xs transition-colors disabled:opacity-50 ${
                  hideUnrelated
                    ? 'bg-[#EAF0FC] border-[#315EBD] text-[#315EBD]'
                    : 'bg-white border-[#E6E9EF] text-[#171A22] hover:bg-[#F0F2F5]'
                }`}
              >
                {hideUnrelated ? <Eye className="w-3 h-3" /> : <EyeOff className="w-3 h-3" />}
                {hideUnrelated ? 'Show all' : 'Focus subgraph'}
              </button>
              <button
                type="button"
                onClick={() => fgRef.current?.zoomToFit(350, 48)}
                aria-label="Zoom graph to fit"
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#E6E9EF] bg-white text-[#171A22] hover:bg-[#F0F2F5]"
              >
                <Maximize2 className="w-3 h-3" />
                Fit
              </button>
              <button
                type="button"
                onClick={handleResetLayout}
                aria-label="Reset graph filters and layout"
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#E6E9EF] bg-white text-[#171A22] hover:bg-[#F0F2F5]"
              >
                <RotateCcw className="w-3 h-3" />
                Reset
              </button>
            </div>
          </div>

          <div
            ref={canvasContainerRef}
            data-testid="knowledge-graph-canvas"
            className="relative w-full h-[520px] lg:h-[600px] bg-white"
          >
            {isLoading ? (
              <div className="p-6">
                <LoadingBlock rows={6} />
              </div>
            ) : graphData.nodes.length === 0 ? (
              <div className="p-8">
                <EmptyBlock
                  title="No matching graph subgraph"
                  description="Adjust your entity category, CKE state, or temporal filters to inspect active memory nodes."
                  action={
                    <button
                      type="button"
                      onClick={handleResetLayout}
                      className="px-3.5 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md"
                    >
                      Reset graph filters
                    </button>
                  }
                />
              </div>
            ) : (
              <ForceGraph2D
                ref={fgRef}
                width={dimensions.width}
                height={dimensions.height}
                graphData={graphData}
                backgroundColor="#FFFFFF"
                cooldownTicks={80}
                onEngineStop={() => fgRef.current?.zoomToFit(300, 46)}
                nodeId="id"
                linkSource="source"
                linkTarget="target"
                linkDirectionalArrowLength={4}
                linkDirectionalArrowRelPos={0.85}
                linkWidth={(link) => {
                  const l = link as GraphLinkObject;
                  return l.fact.id === selectedFactId ? 2.4 : 1.1;
                }}
                linkColor={(link) => {
                  const l = link as GraphLinkObject;
                  if (l.fact.id === selectedFactId) return '#315EBD';
                  if (l.fact.ckeState === 'contested') return '#C45C62';
                  if (l.fact.ckeState === 'superseding') return '#C28B36';
                  return '#CBD3DF';
                }}
                onNodeClick={(node) => {
                  const n = node as GraphNodeObject;
                  setSelectedFactId(null);
                  setSelectedEntityId(n.id);
                  setSearchParams({ entityId: n.id });
                }}
                onNodeRightClick={(node) => {
                  const n = node as GraphNodeObject;
                  setSelectedEntityId(n.id);
                  setHideUnrelated(true);
                }}
                onLinkClick={(link) => {
                  const l = link as GraphLinkObject;
                  setSelectedEntityId(null);
                  setSelectedFactId(l.fact.id);
                  setSearchParams({ factId: l.fact.id });
                }}
                onNodeHover={(node) => {
                  const n = node as GraphNodeObject | null;
                  setHoveredLabel(n ? `${n.label} (${n.category} · ${CKE_META[n.dominantCkeState].label})` : null);
                }}
                onLinkHover={(link) => {
                  const l = link as GraphLinkObject | null;
                  setHoveredLabel(l ? `${l.fact.id}: ${l.fact.statement}` : null);
                }}
                nodeCanvasObject={(node, ctx, globalScale) => {
                  const n = node as GraphNodeObject;
                  const x = n.x ?? 0;
                  const y = n.y ?? 0;
                  const isSelected = n.id === selectedEntityId;
                  const isNeighbor = neighborIds.size === 0 || neighborIds.has(n.id);
                  const radius = 5 + Math.min(7, (n.degree || 1) * 1.15);
                  const fill =
                    colorMode === 'cke'
                      ? CKE_META[n.dominantCkeState].color
                      : ENTITY_CATEGORY_COLORS[n.category];

                  ctx.save();
                  ctx.globalAlpha = isNeighbor ? 1 : 0.25;

                  if (isSelected) {
                    ctx.beginPath();
                    ctx.arc(x, y, radius + 3.5, 0, 2 * Math.PI);
                    ctx.fillStyle = '#EAF0FC';
                    ctx.fill();
                    ctx.strokeStyle = '#315EBD';
                    ctx.lineWidth = 1.4 / globalScale;
                    ctx.stroke();
                  }

                  ctx.beginPath();
                  ctx.arc(x, y, radius, 0, 2 * Math.PI);
                  ctx.fillStyle = fill;
                  ctx.fill();
                  ctx.strokeStyle = '#FFFFFF';
                  ctx.lineWidth = 1.2 / globalScale;
                  ctx.stroke();

                  const fontSize = Math.max(8.5, Math.min(11, 10.5 / globalScale));
                  ctx.font = `${isSelected ? '600' : '400'} ${fontSize}px "IBM Plex Mono", monospace`;
                  const labelText =
                    n.label.length > 26 && !isSelected ? `${n.label.slice(0, 24)}…` : n.label;
                  const textWidth = ctx.measureText(labelText).width;
                  const padX = 3 / globalScale;
                  const padY = 1.5 / globalScale;
                  const labelY = y + radius + 3.5;

                  ctx.fillStyle = 'rgba(255, 255, 255, 0.9)';
                  ctx.fillRect(
                    x - textWidth / 2 - padX,
                    labelY - padY,
                    textWidth + padX * 2,
                    fontSize + padY * 2
                  );

                  ctx.textAlign = 'center';
                  ctx.textBaseline = 'top';
                  ctx.fillStyle = isSelected ? '#171A22' : '#4B5563';
                  ctx.fillText(labelText, x, labelY);
                  ctx.restore();
                }}
              />
            )}

            {/* Hover Preview Bar */}
            {hoveredLabel && (
              <div className="pointer-events-none absolute bottom-3 left-3 right-3 bg-white/95 border border-[#E6E9EF] rounded px-3 py-1.5 text-xs font-mono text-[#171A22] truncate">
                {hoveredLabel}
              </div>
            )}
          </div>
        </section>

        {/* Right Inspection Panel */}
        <aside
          aria-label="Entity and fact inspection panel"
          className="lg:col-span-3 bg-white border border-[#E6E9EF] rounded-md p-4 space-y-4 max-h-[650px] overflow-y-auto"
        >
          {selectedFact ? (
            <div className="space-y-4">
              <div className="pb-3 border-b border-[#E6E9EF]">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono text-[#315EBD]">{selectedFact.id}</span>
                  <CkeStateLabel state={selectedFact.ckeState} compact />
                </div>
                <h2 className="text-sm font-semibold text-[#171A22] mt-1.5 leading-snug">
                  {selectedFact.statement}
                </h2>
              </div>

              <dl className="space-y-2.5 text-xs">
                <div className="flex justify-between gap-2">
                  <dt className="text-[#929AA6]">Subject</dt>
                  <dd className="font-medium text-[#171A22] text-right">
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedFactId(null);
                        setSelectedEntityId(selectedFact.subjectId);
                      }}
                      className="hover:text-[#315EBD] underline-offset-2 hover:underline"
                    >
                      {selectedFact.subjectLabel}
                    </button>
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-[#929AA6]">Predicate</dt>
                  <dd className="font-mono text-[#171A22]">{selectedFact.predicate}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-[#929AA6]">Object</dt>
                  <dd className="font-medium text-[#171A22] text-right">
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedFactId(null);
                        setSelectedEntityId(selectedFact.objectId);
                      }}
                      className="hover:text-[#315EBD] underline-offset-2 hover:underline"
                    >
                      {selectedFact.objectLabel}
                    </button>
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-[#929AA6]">Confidence</dt>
                  <dd className="font-mono text-[#171A22] tabular-nums">
                    {formatPercent(selectedFact.confidence)}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-[#929AA6]">Validity interval</dt>
                  <dd className="font-mono text-[#171A22] tabular-nums">
                    {formatShortDate(selectedFact.validFrom)} → {formatShortDate(selectedFact.validTo)}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-[#929AA6]">Recorded time</dt>
                  <dd className="font-mono text-[#626B78] tabular-nums">
                    {formatUtcTimestamp(selectedFact.recordedAt)}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-[#929AA6]">Status</dt>
                  <dd className="capitalize font-medium text-[#171A22]">{selectedFact.status}</dd>
                </div>
                {(selectedFact.supersedesFactId || selectedFact.supersededByFactId) && (
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#929AA6]">Supersession</dt>
                    <dd className="font-mono text-[#C28B36]">
                      {selectedFact.supersedesFactId
                        ? `Supersedes ${selectedFact.supersedesFactId}`
                        : `Superseded by ${selectedFact.supersededByFactId}`}
                    </dd>
                  </div>
                )}
              </dl>

              {/* Evidence & Provenance */}
              <div className="pt-3 border-t border-[#E6E9EF] space-y-2">
                <p className="text-xs font-medium text-[#171A22]">
                  Supporting evidence ({selectedFact.evidenceSnippets.length})
                </p>
                {selectedFact.evidenceSnippets.map((ev, i) => (
                  <div
                    key={`${ev.sourceId}-${i}`}
                    className="p-2.5 bg-[#F7F8FA] border border-[#E6E9EF] rounded text-xs space-y-1"
                  >
                    <p className="font-medium text-[#171A22]">{ev.sourceTitle}</p>
                    <p className="text-[#626B78] leading-snug">“{ev.excerpt}”</p>
                    <p className="font-mono text-[11px] text-[#929AA6]">
                      {ev.sourceId} · reliability {ev.reliability.toFixed(2)}
                    </p>
                  </div>
                ))}
              </div>

              <div className="pt-3 border-t border-[#E6E9EF] flex flex-col gap-2">
                <button
                  type="button"
                  onClick={() => openDecisionInspector(selectedFact.decisionId)}
                  className="w-full px-3 py-2 text-xs font-medium text-white bg-[#315EBD] rounded-md hover:bg-[#274ea1] transition-colors"
                >
                  Inspect CKE decision ({selectedFact.decisionId})
                </button>
                {selectedFact.sourceIds[0] && (
                  <button
                    type="button"
                    onClick={() =>
                      navigate(`/sources?sourceId=${encodeURIComponent(selectedFact.sourceIds[0])}`)
                    }
                    className="w-full inline-flex items-center justify-center gap-1 px-3 py-2 text-xs font-medium text-[#315EBD] bg-[#EAF0FC] rounded-md hover:bg-[#dce7fa] transition-colors"
                  >
                    Navigate to provenance ({selectedFact.sourceIds[0]})
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          ) : selectedEntity ? (
            <div className="space-y-4">
              <div className="pb-3 border-b border-[#E6E9EF]">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-mono text-[#626B78]">{selectedEntity.category}</span>
                  <CkeStateLabel state={selectedEntity.dominantCkeState} compact />
                </div>
                <h2 className="text-base font-semibold text-[#171A22] mt-1">
                  {selectedEntity.label}
                </h2>
                <p className="text-xs text-[#626B78] mt-1.5 leading-relaxed">
                  {selectedEntity.description}
                </p>
              </div>

              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <dt className="text-[#929AA6]">Identifier</dt>
                  <dd className="font-mono text-[#171A22] mt-0.5 truncate">{selectedEntity.id}</dd>
                </div>
                <div>
                  <dt className="text-[#929AA6]">Degree</dt>
                  <dd className="font-mono text-[#171A22] mt-0.5 tabular-nums">
                    {selectedEntity.degree} edges
                  </dd>
                </div>
                <div>
                  <dt className="text-[#929AA6]">First observed</dt>
                  <dd className="font-mono text-[#626B78] mt-0.5">
                    {formatShortDate(selectedEntity.firstSeenAt)}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#929AA6]">Last evolved</dt>
                  <dd className="font-mono text-[#626B78] mt-0.5">
                    {formatShortDate(selectedEntity.lastUpdatedAt)}
                  </dd>
                </div>
              </dl>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setHideUnrelated((v) => !v)}
                  className="flex-1 inline-flex items-center justify-center gap-1 px-2.5 py-1.5 text-xs font-medium text-[#171A22] bg-[#F7F8FA] border border-[#E6E9EF] rounded-md hover:bg-[#F0F2F5]"
                >
                  <Focus className="w-3.5 h-3.5" />
                  {hideUnrelated ? 'Show full graph' : 'Focus neighborhood'}
                </button>
              </div>

              <div className="pt-3 border-t border-[#E6E9EF] space-y-2">
                <p className="text-xs font-medium text-[#171A22]">
                  Connected facts ({connectedFacts.length})
                </p>
                {connectedFacts.length === 0 ? (
                  <p className="text-xs text-[#626B78]">No edges visible under current filters.</p>
                ) : (
                  <ul className="space-y-2">
                    {connectedFacts.map((fact) => (
                      <li key={fact.id}>
                        <button
                          type="button"
                          onClick={() => {
                            setSelectedFactId(fact.id);
                            setSearchParams({ factId: fact.id });
                          }}
                          className="w-full text-left p-2.5 bg-[#F7F8FA] border border-[#E6E9EF] rounded-md hover:border-[#315EBD] transition-colors space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2 text-[11px]">
                            <span className="font-mono text-[#315EBD]">{fact.id}</span>
                            <CkeStateLabel state={fact.ckeState} compact />
                          </div>
                          <p className="text-xs text-[#171A22] leading-snug">{fact.statement}</p>
                          <p className="text-[11px] font-mono text-[#929AA6] tabular-nums">
                            conf {formatPercent(fact.confidence)} · {fact.status}
                          </p>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          ) : (
            <EmptyBlock
              title="Select a node or relationship"
              description="Click any entity node or fact edge in the graph to inspect provenance, validity intervals, and CKE history."
            />
          )}
        </aside>
      </div>
    </div>
  );
}
