import { useState, type ReactNode } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  Bell,
  Clock,
  Database,
  FlaskConical,
  GitBranch,
  History,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
  User,
  X,
} from 'lucide-react';
import { mnemoApi } from '../../services/apiClient';
import { useUiStore } from '../../stores/uiStore';
import { MnemoLogoMark, ServiceStatusLabel } from '../ui/CkePrimitives';
import { DecisionInspectorDrawer } from '../panels/DecisionInspectorDrawer';
import { GlobalSearchModal } from '../panels/GlobalSearchModal';
import { IngestKnowledgeModal } from '../panels/IngestKnowledgeModal';

interface NavGroup {
  label: string;
  items: Array<{
    to: string;
    label: string;
    icon: typeof LayoutDashboard;
  }>;
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Workspace',
    items: [
      { to: '/overview', label: 'Overview', icon: LayoutDashboard },
      { to: '/graph', label: 'Knowledge Graph', icon: Network },
      { to: '/playground', label: 'Memory Playground', icon: MessageSquareText },
    ],
  },
  {
    label: 'Cognition',
    items: [
      { to: '/decisions', label: 'CKE Decisions', icon: GitBranch },
      { to: '/conflicts', label: 'Conflict Observatory', icon: AlertTriangle },
      { to: '/timeline', label: 'Temporal Explorer', icon: Clock },
    ],
  },
  {
    label: 'Research',
    items: [
      { to: '/evaluation', label: 'Evaluation Lab', icon: FlaskConical },
      { to: '/experiments', label: 'Experiments', icon: History },
    ],
  },
  {
    label: 'System',
    items: [
      { to: '/sources', label: 'Sources', icon: Database },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

const MOBILE_PRIMARY_LINKS = [
  { to: '/overview', label: 'Overview', icon: LayoutDashboard },
  { to: '/graph', label: 'Graph', icon: Network },
  { to: '/decisions', label: 'Decisions', icon: GitBranch },
  { to: '/conflicts', label: 'Conflicts', icon: AlertTriangle },
  { to: '/timeline', label: 'Timeline', icon: Clock },
];

const ROUTE_TITLES: Record<string, string> = {
  '/overview': 'Overview',
  '/graph': 'Knowledge Graph',
  '/playground': 'Memory Playground',
  '/decisions': 'CKE Decision Center',
  '/conflicts': 'Conflict Observatory',
  '/timeline': 'Temporal Explorer',
  '/evaluation': 'Evaluation Lab',
  '/experiments': 'Experiments',
  '/sources': 'Sources',
  '/settings': 'Settings',
};

export function AppShell({ children }: { children: ReactNode }) {
  const sidebarCollapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useUiStore((s) => s.toggleSidebar);
  const mobileNavOpen = useUiStore((s) => s.mobileNavOpen);
  const setMobileNavOpen = useUiStore((s) => s.setMobileNavOpen);
  const setGlobalSearchOpen = useUiStore((s) => s.setGlobalSearchOpen);
  const notifications = useUiStore((s) => s.notifications);
  const markAllNotificationsRead = useUiStore((s) => s.markAllNotificationsRead);

  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  const { data: healthData } = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => mnemoApi.getHealth(signal),
    staleTime: 30_000,
  });

  const { data: settingsData } = useQuery({
    queryKey: ['settings'],
    queryFn: ({ signal }) => mnemoApi.getSettings(signal),
    staleTime: 60_000,
  });

  const services = healthData?.services || [];
  const apiService = services.find((s) => s.id === 'fastapi');
  const neo4jService = services.find((s) => s.id === 'neo4j');
  const unreadCount = notifications.filter((n) => !n.read).length;

  const currentWorkspace = settingsData?.settings.general.workspaceName || 'Aurora Cognitive Research';
  const currentOperator = settingsData?.settings.security.currentOperator || 'Dr. Mei-Ling Chen';
  const operatorRole = settingsData?.settings.security.operatorRole || 'Research Lead';
  const pageTitle = ROUTE_TITLES[location.pathname] || 'Workspace';

  const overallHealth = apiService?.status === 'online' && neo4jService?.status === 'online'
    ? 'online'
    : apiService?.status === 'degraded'
      ? 'degraded'
      : 'unknown';

  return (
    <div className="min-h-screen bg-[#F7F8FA] text-[#171A22] flex">
      {/* Desktop Collapsible Left Navigation Rail */}
      <aside
        aria-label="Primary workspace navigation"
        className={`hidden lg:flex flex-col shrink-0 bg-white border-r border-[#E6E9EF] sticky top-0 h-screen transition-[width] duration-200 ${
          sidebarCollapsed ? 'w-[68px]' : 'w-[252px]'
        }`}
      >
        {/* Top brand lockup */}
        <div
          className={`h-14 border-b border-[#E6E9EF] flex items-center ${
            sidebarCollapsed ? 'justify-center px-2' : 'justify-between gap-2 px-4'
          }`}
        >
          <NavLink
            to="/overview"
            title="MNEMO v2 — Overview"
            className="flex items-center gap-2.5 min-w-0 focus-visible:outline-none"
          >
            <MnemoLogoMark size={24} />
            {!sidebarCollapsed && (
              <div className="flex items-baseline gap-1.5 min-w-0">
                <span className="text-[15px] font-semibold tracking-tight text-[#171A22] whitespace-nowrap">
                  MNEMO
                </span>
                <span className="text-[11px] font-mono text-[#929AA6] whitespace-nowrap">v2</span>
              </div>
            )}
          </NavLink>
          {!sidebarCollapsed && (
            <button
              type="button"
              onClick={toggleSidebar}
              aria-label="Collapse navigation rail"
              className="p-1.5 rounded text-[#626B78] hover:text-[#171A22] hover:bg-[#F0F2F5] transition-colors shrink-0"
            >
              <PanelLeftClose className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Dedicated centered expand control when collapsed */}
        {sidebarCollapsed && (
          <div className="px-2.5 pt-2.5 pb-1 flex justify-center">
            <button
              type="button"
              onClick={toggleSidebar}
              aria-label="Expand navigation rail"
              title="Expand navigation rail"
              className="w-10 h-9 flex items-center justify-center rounded-md text-[#626B78] hover:text-[#171A22] hover:bg-[#F0F2F5] transition-colors"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Navigation Sections */}
        <nav
          className={`flex-1 overflow-y-auto px-2.5 ${
            sidebarCollapsed ? 'py-2 space-y-3' : 'py-4 space-y-5'
          }`}
        >
          {NAV_GROUPS.map((group, groupIdx) => (
            <div
              key={group.label}
              className={
                sidebarCollapsed && groupIdx > 0 ? 'pt-3 border-t border-[#E6E9EF]' : ''
              }
            >
              {!sidebarCollapsed && (
                <p className="px-2.5 mb-1.5 text-[11px] font-mono font-medium tracking-wider uppercase text-[#929AA6]">
                  {group.label}
                </p>
              )}
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.to}>
                      <NavLink
                        to={item.to}
                        title={sidebarCollapsed ? item.label : undefined}
                        aria-label={sidebarCollapsed ? item.label : undefined}
                        className={({ isActive }) =>
                          `flex items-center rounded-md text-[13px] font-medium transition-colors whitespace-nowrap ${
                            sidebarCollapsed
                              ? 'justify-center h-9 w-10 mx-auto'
                              : 'gap-2.5 px-2.5 py-2'
                          } ${
                            isActive
                              ? 'bg-[#EAF0FC] text-[#315EBD]'
                              : 'text-[#626B78] hover:text-[#171A22] hover:bg-[#F7F8FA]'
                          }`
                        }
                      >
                        <Icon className="w-4 h-4 shrink-0" />
                        {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        {/* Bottom System Connection Status & Profile */}
        <div className="border-t border-[#E6E9EF] p-3 space-y-2.5 bg-[#F7F8FA]/60">
          {!sidebarCollapsed ? (
            <>
              <div className="space-y-1 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[#626B78]">Backend API</span>
                  <ServiceStatusLabel status={apiService?.status || 'unknown'} compact />
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[#626B78]">Neo4j Graph</span>
                  <ServiceStatusLabel status={neo4jService?.status || 'unknown'} compact />
                </div>
              </div>
              <div className="pt-2 border-t border-[#E6E9EF]">
                <p className="text-xs font-medium text-[#171A22] truncate">{currentWorkspace}</p>
                <p className="text-[11px] text-[#929AA6] truncate">{currentOperator}</p>
              </div>
            </>
          ) : (
            <button
              type="button"
              onClick={() => navigate('/settings')}
              aria-label="Inspect system settings and connections"
              className="w-full flex justify-center py-1 text-[#626B78] hover:text-[#171A22]"
            >
              <Activity className="w-4 h-4" />
            </button>
          )}
        </div>
      </aside>

      {/* Mobile Navigation Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex" role="dialog" aria-modal="true" aria-label="Mobile navigation">
          <div
            className="fixed inset-0 bg-[#171A22]/30"
            onClick={() => setMobileNavOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-[85vw] bg-white h-full border-r border-[#E6E9EF] flex flex-col">
            <div className="h-14 px-4 border-b border-[#E6E9EF] flex items-center justify-between">
              <div className="flex items-center gap-2">
                <MnemoLogoMark size={22} />
                <span className="font-semibold text-sm text-[#171A22]">MNEMO</span>
                <span className="text-xs font-mono text-[#929AA6]">v2</span>
              </div>
              <button
                type="button"
                onClick={() => setMobileNavOpen(false)}
                aria-label="Close navigation menu"
                className="p-2 text-[#626B78] hover:text-[#171A22]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <nav className="flex-1 overflow-y-auto p-3 space-y-4">
              {NAV_GROUPS.map((group) => (
                <div key={group.label}>
                  <p className="px-2.5 mb-1 text-[11px] font-mono uppercase tracking-wider text-[#929AA6]">
                    {group.label}
                  </p>
                  <ul className="space-y-0.5">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      return (
                        <li key={item.to}>
                          <NavLink
                            to={item.to}
                            onClick={() => setMobileNavOpen(false)}
                            className={({ isActive }) =>
                              `flex items-center gap-2.5 px-2.5 py-2.5 rounded-md text-sm font-medium ${
                                isActive
                                  ? 'bg-[#EAF0FC] text-[#315EBD]'
                                  : 'text-[#626B78] hover:bg-[#F7F8FA] hover:text-[#171A22]'
                              }`
                            }
                          >
                            <Icon className="w-4 h-4 shrink-0" />
                            <span>{item.label}</span>
                          </NavLink>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ))}
            </nav>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col min-h-screen">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 h-14 bg-white border-b border-[#E6E9EF] px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden p-2 -ml-1.5 text-[#626B78] hover:text-[#171A22] rounded-md"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2 text-xs min-w-0">
              <span className="hidden sm:inline text-[#626B78] truncate">{currentWorkspace}</span>
              <span className="hidden sm:inline text-[#929AA6]" aria-hidden="true">
                /
              </span>
              <span className="font-medium text-[#171A22] truncate">{pageTitle}</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {/* Global Search Trigger */}
            <button
              type="button"
              onClick={() => setGlobalSearchOpen(true)}
              aria-label="Open global search"
              className="flex items-center gap-2 px-3 py-1.5 text-xs text-[#626B78] bg-[#F7F8FA] border border-[#E6E9EF] rounded-md hover:border-[#cfd5e0] hover:text-[#171A22] transition-colors whitespace-nowrap"
            >
              <Search className="w-3.5 h-3.5 shrink-0" />
              <span className="hidden sm:inline">Search memory...</span>
              <kbd className="hidden md:inline font-mono text-[10px] text-[#929AA6] pl-2">⌘K</kbd>
            </button>

            {/* System Health Quick Link */}
            <button
              type="button"
              onClick={() => navigate('/settings')}
              aria-label="View system health and backend connections"
              className="hidden md:flex items-center gap-2 px-2.5 py-1.5 text-xs border border-[#E6E9EF] rounded-md bg-white hover:bg-[#F7F8FA] transition-colors whitespace-nowrap"
            >
              <span className="text-[#929AA6]">System:</span>
              <ServiceStatusLabel status={overallHealth} compact />
            </button>

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((v) => !v);
                  setProfileOpen(false);
                }}
                aria-label={`Notifications (${unreadCount} unread)`}
                aria-expanded={notifOpen}
                className="relative p-2 text-[#626B78] hover:text-[#171A22] hover:bg-[#F7F8FA] rounded-md transition-colors"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="sr-only">{unreadCount} unread notifications</span>
                )}
                {unreadCount > 0 && (
                  <span
                    aria-hidden="true"
                    className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-[#C45C62]"
                  />
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-1.5 w-80 bg-white border border-[#E6E9EF] rounded-md shadow-md z-40">
                  <div className="px-3.5 py-2.5 border-b border-[#E6E9EF] flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#171A22]">Notifications</span>
                    <button
                      type="button"
                      onClick={markAllNotificationsRead}
                      className="text-[11px] text-[#315EBD] hover:underline"
                    >
                      Mark all read
                    </button>
                  </div>
                  <ul className="divide-y divide-[#E6E9EF] max-h-72 overflow-y-auto">
                    {notifications.map((n) => (
                      <li key={n.id}>
                        <button
                          type="button"
                          onClick={() => {
                            setNotifOpen(false);
                            navigate(n.route);
                          }}
                          className={`w-full text-left px-3.5 py-2.5 hover:bg-[#F7F8FA] transition-colors ${
                            !n.read ? 'bg-[#EAF0FC]/30' : ''
                          }`}
                        >
                          <p className="text-xs font-medium text-[#171A22]">{n.title}</p>
                          <p className="text-[11px] text-[#626B78] mt-0.5 line-clamp-2">{n.detail}</p>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* Operator Profile Menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((v) => !v);
                  setNotifOpen(false);
                }}
                aria-label="Workspace profile menu"
                aria-expanded={profileOpen}
                className="flex items-center gap-2 pl-2 pr-2.5 py-1.5 rounded-md border border-[#E6E9EF] hover:bg-[#F7F8FA] transition-colors text-xs whitespace-nowrap"
              >
                <User className="w-3.5 h-3.5 text-[#626B78]" />
                <span className="hidden sm:inline font-medium text-[#171A22]">{currentOperator}</span>
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-1.5 w-60 bg-white border border-[#E6E9EF] rounded-md shadow-md z-40 py-2">
                  <div className="px-3.5 py-2 border-b border-[#E6E9EF]">
                    <p className="text-xs font-semibold text-[#171A22]">{currentOperator}</p>
                    <p className="text-[11px] text-[#626B78]">{operatorRole}</p>
                    <p className="text-[11px] font-mono text-[#929AA6] mt-0.5">{currentWorkspace}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setProfileOpen(false);
                      navigate('/settings');
                    }}
                    className="w-full text-left px-3.5 py-2 text-xs text-[#171A22] hover:bg-[#F7F8FA]"
                  >
                    Workspace &amp; Policy Settings
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setProfileOpen(false);
                      navigate('/sources');
                    }}
                    className="w-full text-left px-3.5 py-2 text-xs text-[#171A22] hover:bg-[#F7F8FA]"
                  >
                    Provenance &amp; Ingestion Audit
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 w-full max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 py-6 pb-24 lg:pb-8">
          {children}
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile quick navigation"
        className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-white border-t border-[#E6E9EF] grid grid-cols-5 h-14"
      >
        {MOBILE_PRIMARY_LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 text-[10px] font-medium ${
                  isActive ? 'text-[#315EBD]' : 'text-[#626B78]'
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <DecisionInspectorDrawer />
      <GlobalSearchModal />
      <IngestKnowledgeModal />
    </div>
  );
}
