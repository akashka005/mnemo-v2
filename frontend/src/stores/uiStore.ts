import { create } from 'zustand';

export interface NotificationItem {
  id: string;
  title: string;
  detail: string;
  timestamp: string;
  route: string;
  read: boolean;
}

interface UiState {
  sidebarCollapsed: boolean;
  mobileNavOpen: boolean;
  globalSearchOpen: boolean;
  ingestModalOpen: boolean;
  inspectedDecisionId: string | null;
  notifications: NotificationItem[];

  toggleSidebar: () => void;
  setMobileNavOpen: (open: boolean) => void;
  setGlobalSearchOpen: (open: boolean) => void;
  setIngestModalOpen: (open: boolean) => void;
  openDecisionInspector: (decisionId: string) => void;
  closeDecisionInspector: () => void;
  markAllNotificationsRead: () => void;
  pushNotification: (item: Omit<NotificationItem, 'id' | 'timestamp' | 'read'>) => void;
}

export const useUiStore = create<UiState>((set) => ({
  sidebarCollapsed: false,
  mobileNavOpen: false,
  globalSearchOpen: false,
  ingestModalOpen: false,
  inspectedDecisionId: null,
  notifications: [],

  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setMobileNavOpen: (open) => set({ mobileNavOpen: open }),
  setGlobalSearchOpen: (open) => set({ globalSearchOpen: open }),
  setIngestModalOpen: (open) => set({ ingestModalOpen: open }),
  openDecisionInspector: (decisionId) => set({ inspectedDecisionId: decisionId }),
  closeDecisionInspector: () => set({ inspectedDecisionId: null }),
  markAllNotificationsRead: () =>
    set((s) => ({
      notifications: s.notifications.map((n) => ({ ...n, read: true })),
    })),
  pushNotification: (item) =>
    set((s) => ({
      notifications: [
        {
          ...item,
          id: `notif-${Date.now()}`,
          timestamp: new Date().toISOString(),
          read: false,
        },
        ...s.notifications,
      ].slice(0, 12),
    })),
}));
