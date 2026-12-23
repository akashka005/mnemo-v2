import { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MotionConfig } from 'framer-motion';
import { AppShell } from './components/layout/AppShell';
import { LoadingBlock } from './components/ui/CkePrimitives';

const OverviewPage = lazy(() =>
  import('./features/overview/OverviewPage').then((m) => ({ default: m.OverviewPage }))
);
const KnowledgeGraphPage = lazy(() =>
  import('./features/knowledge-graph/KnowledgeGraphPage').then((m) => ({
    default: m.KnowledgeGraphPage,
  }))
);
const DecisionsPage = lazy(() =>
  import('./features/decisions/DecisionsPage').then((m) => ({ default: m.DecisionsPage }))
);
const ConflictsPage = lazy(() =>
  import('./features/conflicts/ConflictsPage').then((m) => ({ default: m.ConflictsPage }))
);
const TimelinePage = lazy(() =>
  import('./features/timeline/TimelinePage').then((m) => ({ default: m.TimelinePage }))
);
const PlaygroundPage = lazy(() =>
  import('./features/playground/PlaygroundPage').then((m) => ({ default: m.PlaygroundPage }))
);
const EvaluationPage = lazy(() =>
  import('./features/evaluation/EvaluationPage').then((m) => ({ default: m.EvaluationPage }))
);
const ExperimentsPage = lazy(() =>
  import('./features/experiments/ExperimentsPage').then((m) => ({ default: m.ExperimentsPage }))
);
const SourcesPage = lazy(() =>
  import('./features/sources/SourcesPage').then((m) => ({ default: m.SourcesPage }))
);
const SettingsPage = lazy(() =>
  import('./features/settings/SettingsPage').then((m) => ({ default: m.SettingsPage }))
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 15_000,
    },
  },
});

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AppShell>
            <Suspense fallback={<LoadingBlock rows={6} />}>
              <Routes>
                <Route path="/" element={<Navigate to="/overview" replace />} />
                <Route path="/overview" element={<OverviewPage />} />
                <Route path="/graph" element={<KnowledgeGraphPage />} />
                <Route path="/decisions" element={<DecisionsPage />} />
                <Route path="/conflicts" element={<ConflictsPage />} />
                <Route path="/timeline" element={<TimelinePage />} />
                <Route path="/playground" element={<PlaygroundPage />} />
                <Route path="/evaluation" element={<EvaluationPage />} />
                <Route path="/experiments" element={<ExperimentsPage />} />
                <Route path="/sources" element={<SourcesPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="*" element={<Navigate to="/overview" replace />} />
              </Routes>
            </Suspense>
          </AppShell>
        </BrowserRouter>
      </QueryClientProvider>
    </MotionConfig>
  );
}
