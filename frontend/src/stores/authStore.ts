import { create } from "zustand";
import { persist } from "zustand/middleware";
import { setAuthToken } from "../services/api";

interface AuthState {
  userId: string;
  roles: string[];
  setUser: (userId: string, roles: string[]) => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      userId: "demo-user",
      roles: ["employee", "admin", "manager", "finance"],
      setUser: (userId, roles) => {
        setAuthToken(userId, roles);
        set({ userId, roles });
      },
    }),
    {
      name: "iae-auth",
      onRehydrateStorage: () => (state) => {
        if (state) setAuthToken(state.userId, state.roles);
      },
    }
  )
);
