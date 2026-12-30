"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";

export interface LlmStatus {
  provider: string;
  ready: boolean;
  external: boolean;
  problem: string | null;
  models: Record<string, string>;
}

const LlmStatusContext = createContext<LlmStatus | null>(null);
export const useLlmStatus = () => useContext(LlmStatusContext);

// Asked again on every page and every 10 s: Ollama can be stopped or started at any time
export function LlmStatusProvider({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [status, setStatus] = useState<LlmStatus | null>(null);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      let signedOut = false;
      try {
        const response = await fetch("/api/llm/status", { cache: "no-store" });
        if (!active) return;
        if (response.ok) {
          setStatus(await response.json());
        } else {
          signedOut = response.status === 401;
          // the cookie outlived the account or the token: drop it and sign in again
          if (signedOut) {
            await fetch("/api/auth/logout", { method: "POST" });
            router.push("/login");
          }
        }
      } catch {
        /* the API restarting after a config change: ask again */
      }
      if (active && !signedOut) timer = setTimeout(check, 10_000);
    }
    check();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [pathname, router]);

  return <LlmStatusContext.Provider value={status}>{children}</LlmStatusContext.Provider>;
}
