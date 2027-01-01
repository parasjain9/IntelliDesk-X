import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { authApi } from "@/api/authApi";
import { setUnauthorizedHandler } from "@/api/client";
import { clearAccessToken, getAccessToken, saveAccessToken } from "@/auth/tokenStorage";
import type {
  RegisterResponse,
  UserLoginRequest,
  UserRegisterRequest,
  UserResponse,
} from "@/types/auth";

export interface AuthContextValue {
  user: UserResponse | null;
  token: string | null;
  isAuthenticated: boolean;
  isInitializing: boolean;
  login: (payload: UserLoginRequest) => Promise<UserResponse>;
  register: (payload: UserRegisterRequest) => Promise<RegisterResponse>;
  logout: () => Promise<void>;
  clearSession: () => void;
  refreshUser: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [token, setToken] = useState<string | null>(() => getAccessToken());
  const [isInitializing, setIsInitializing] = useState<boolean>(true);
  const logoutInFlightRef = useRef<Promise<void> | null>(null);

  const clearSession = useCallback(() => {
    clearAccessToken();
    setToken(null);
    setUser(null);
  }, []);

  const logout = useCallback(async () => {
    if (logoutInFlightRef.current) {
      return logoutInFlightRef.current;
    }

    const run = async () => {
      try {
        if (getAccessToken()) {
          await authApi.logout();
        }
      } catch {
        // Always complete local sign-out even if the server is temporarily unavailable.
      } finally {
        clearSession();
        logoutInFlightRef.current = null;
      }
    };

    logoutInFlightRef.current = run();
    return logoutInFlightRef.current;
  }, [clearSession]);

  useEffect(() => {
    // 401 on revoked/expired JWT clears local state only (never re-calls /logout).
    setUnauthorizedHandler(clearSession);
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  const refreshUser = useCallback(async () => {
    const existingToken = getAccessToken();
    if (!existingToken) {
      setToken(null);
      setUser(null);
      return;
    }
    const profile = await authApi.me();
    setToken(existingToken);
    setUser(profile);
  }, []);

  useEffect(() => {
    let active = true;

    async function hydrate() {
      const existingToken = getAccessToken();
      if (!existingToken) {
        if (active) setIsInitializing(false);
        return;
      }
      try {
        const profile = await authApi.me();
        if (active) {
          setToken(existingToken);
          setUser(profile);
        }
      } catch {
        clearAccessToken();
        if (active) {
          setToken(null);
          setUser(null);
        }
      } finally {
        if (active) setIsInitializing(false);
      }
    }

    void hydrate();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (payload: UserLoginRequest) => {
    const result = await authApi.login(payload);
    saveAccessToken(result.access_token, result.expires_in);
    setToken(result.access_token);
    setUser(result.user);
    return result.user;
  }, []);

  const register = useCallback(async (payload: UserRegisterRequest) => {
    return authApi.register(payload);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(user && token),
      isInitializing,
      login,
      register,
      logout,
      clearSession,
      refreshUser,
    }),
    [user, token, isInitializing, login, register, logout, clearSession, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
