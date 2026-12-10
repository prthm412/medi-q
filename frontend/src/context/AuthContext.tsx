import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { login as apiLogin, signup as apiSignup } from "@/api/auth";
import type { UserRole } from "@/types";
import { DEMO_ACCOUNTS, DEMO_PASSWORD, getDemoStatus } from "@/api/demo";
import { EMBED_ROLE, TOKEN_KEY } from "@/config";

interface DecodedToken {
  sub: string;
  role: UserRole;
  exp: number;
}

interface AuthUser {
  id: string;
  role: UserRole;
}

interface AuthContextValue {
  user: AuthUser | null;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, role: UserRole) => Promise<void>;
  logout: () => void;
  loading: boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function decodeToken(token: string): AuthUser {
  const payload: DecodedToken = JSON.parse(atob(token.split(".")[1]));
  return { id: payload.sub, role: payload.role };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function restore() {
      const token = localStorage.getItem(TOKEN_KEY);
      if (token) {
        try {
          setUser(decodeToken(token));
        } catch {
          localStorage.removeItem(TOKEN_KEY);
        }
      } else if (EMBED_ROLE) {
        // An embedded copy signs in as its demo account, but only while the server is in demo mode.
        try {
          const account = DEMO_ACCOUNTS.find((a) => a.role === EMBED_ROLE);
          if (account && (await getDemoStatus())) await login(account.email, DEMO_PASSWORD);
        } catch {
          // Stay signed out; the login page shows inside the pane.
        }
      }
      setLoading(false);
    }
    void restore();
  }, []);

  async function login(email: string, password: string) {
    const token = await apiLogin(email, password);
    localStorage.setItem(TOKEN_KEY, token);
    setUser(decodeToken(token));
  }

  async function signup(email: string, password: string, role: UserRole) {
    await apiSignup(email, password, role);
    await login(email, password);
  }

  function logout() {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, login, signup, logout, loading }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}