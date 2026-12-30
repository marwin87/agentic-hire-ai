"use client";

import { usePathname } from "next/navigation";
import { useLlmStatus } from "@/context/llm-status";
import { useWorkflowState } from "@/context/workflow-state";

export default function LlmGate({ children }: { children: React.ReactNode }) {
  const status = useLlmStatus();
  const pathname = usePathname();
  const { registration } = useWorkflowState();
  // About stays usable: it shows what is configured. A running search stays usable to stop it
  const blocked =
    status?.ready === false && pathname !== "/dashboard/about" && !registration.isStreaming;

  return (
    <>
      {status?.ready === false && (
        <div className="wrap">
          <div className="llm-banner bad" role="alert">
            <b>The AI model is not configured.</b> {status.problem}
          </div>
        </div>
      )}
      {status?.external && (
        <div className="wrap">
          <div className="llm-banner warn" role="status">
            <b>
              {status.provider === "openrouter"
                ? "OpenRouter is in use."
                : "External models are in use."}
            </b>{" "}
            Your CV and search preferences are sent to external models.
          </div>
        </div>
      )}
      <div inert={blocked} className={blocked ? "llm-blocked" : undefined}>
        {children}
      </div>
    </>
  );
}
