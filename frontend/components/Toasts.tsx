"use client";

import { createContext, ReactNode, useCallback, useContext, useRef, useState } from "react";

type Show = (text: string, bad?: boolean) => void;

const ToastContext = createContext<Show>(() => {});

export function useToast(): Show {
  return useContext(ToastContext);
}

// One message at a time, announced politely
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ text: string; bad: boolean } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const show = useCallback<Show>((text, bad = false) => {
    clearTimeout(timer.current);
    setToast({ text, bad });
    timer.current = setTimeout(() => setToast(null), 3500);
  }, []);

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className="toasts" aria-live="polite">
        {toast && <div className={`toast${toast.bad ? " bad" : ""}`}>{toast.text}</div>}
      </div>
    </ToastContext.Provider>
  );
}
