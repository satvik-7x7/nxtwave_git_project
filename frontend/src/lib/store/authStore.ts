import { create } from "zustand";
import { getMe, logout as apiLogout } from "../api";

export interface User {
  id: number;
  username: string;
  email?: string | null;
  role: string;
}

interface AuthState {
  user: User | null;
  loading: boolean;
  initialized: boolean;
  setUser: (user: User | null) => void;
  fetchUser: () => Promise<User | null>;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  loading: false,
  initialized: false,

  setUser: (user) => set({ user, initialized: true }),

  fetchUser: async () => {
    set({ loading: true });
    try {
      const res = await getMe();
      set({ user: res.data, loading: false, initialized: true });
      return res.data;
    } catch {
      set({ user: null, loading: false, initialized: true });
      return null;
    }
  },

  logout: async () => {
    try {
      await apiLogout();
    } catch {
      // noop
    }
    set({ user: null });
  },
}));
