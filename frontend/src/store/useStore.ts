import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type { EmailStatus } from '@/types';

export type ListTab = 'all' | 'unread' | 'others';

interface UIStore {
  selectedEmailId: string | null;
  filterStatus:    EmailStatus | '';
  searchQuery:     string;
  listTab:         ListTab;
  composeOpen:     boolean;
  wsConnected:     boolean;
  globalError:     string | null;

  selectEmail:     (id: string | null) => void;
  setFilterStatus: (s: EmailStatus | '') => void;
  setSearchQuery:  (query: string) => void;
  setListTab:      (tab: ListTab) => void;
  setComposeOpen:  (open: boolean) => void;
  setWsConnected:  (v: boolean) => void;
  setGlobalError:  (msg: string | null) => void;
}

export const useUIStore = create<UIStore>()(
  devtools(
    (set) => ({
      selectedEmailId: null,
      filterStatus:    '',
      searchQuery:     '',
      listTab:         'all',
      composeOpen:     false,
      wsConnected:     false,
      globalError:     null,

      selectEmail:     (id)    => set({ selectedEmailId: id }, false, 'ui/selectEmail'),
      setFilterStatus: (s)     => set({ filterStatus: s, selectedEmailId: null }, false, 'ui/setFilter'),
      setSearchQuery:  (query) => set({ searchQuery: query }, false, 'ui/searchQuery'),
      setListTab:      (tab)   => set({ listTab: tab }, false, 'ui/setListTab'),
      setComposeOpen:  (open)  => set({ composeOpen: open }, false, 'ui/setCompose'),
      setWsConnected:  (v)     => set({ wsConnected: v }, false, 'ui/wsConnected'),
      setGlobalError:  (msg)   => set({ globalError: msg }, false, 'ui/globalError'),
    }),
    { name: 'UIStore' },
  ),
);
