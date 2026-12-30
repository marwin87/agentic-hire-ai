"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { applyEvent, lastSpeaker } from "@/lib/workflow-events";
import {
  makeInitialState,
  OrchestrateResponse,
  StreamEvent,
  WorkflowState,
} from "@/lib/workflow-types";

const SESSION_KEY = "ah_last_workflow";
const DROPPED = "The connection dropped before the search finished.";

// Whatever is stored (including by an older version of the app) is defaulted field by field
function loadSession(): Partial<WorkflowState> {
  try {
    const raw = JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? "{}");
    return {
      jobs: Array.isArray(raw.jobs) ? raw.jobs : [],
      log: Array.isArray(raw.log) ? raw.log : [],
      done: Array.isArray(raw.done) ? raw.done : [],
      history: Array.isArray(raw.history) ? raw.history : [],
      finalResult: Array.isArray(raw.finalResult?.shortlisted_jobs) ? raw.finalResult : null,
    };
  } catch {
    return {};
  }
}

export function useWorkflowStream() {
  const [state, setState] = useState<WorkflowState>(makeInitialState);
  const abortRef = useRef<AbortController | null>(null);

  // After mount, so server and first client render agree
  useEffect(() => {
    // Browser-only value: reading it during render would break hydration
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setState((previous) => ({ ...previous, ...loadSession() }));
  }, []);

  // Keep what has arrived, once a run is over
  useEffect(() => {
    if (state.isStreaming || (state.log.length === 0 && !state.finalResult)) return;
    try {
      const { jobs, log, done, history, finalResult } = state;
      const kept = { jobs, log, done, history, finalResult };
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(kept));
    } catch {
      // sessionStorage unavailable (private mode) — skip
    }
  }, [state]);

  const startWorkflow = useCallback(async (criteria: string, scoreThreshold: number) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const started = Date.now();

    setState({ ...makeInitialState(), isStreaming: true });
    const fail = (error: string) =>
      setState((previous) => ({
        ...previous,
        error,
        failedNode: lastSpeaker(previous),
        active: null,
        isStreaming: false,
      }));

    try {
      const response = await fetch("/api/workflow/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ criteria, score_threshold: scoreThreshold }),
        signal: controller.signal,
      });

      if (!response.ok) {
        const failure = await response.json().catch(() => ({ error: "stream_error" }));
        // the API explains a refusal in "detail", the proxy in "error"
        const detail = typeof failure.detail === "string" ? failure.detail : failure.error;
        return fail(detail ?? "Failed to start workflow");
      }
      if (!response.body) return fail("No response body");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finished = false;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          let event: StreamEvent;
          try {
            event = JSON.parse(line.slice(6));
          } catch {
            continue;
          }

          if (event.node === "workflow" && event.status === "complete") {
            finished = true;
            setState((previous) => ({
              ...previous,
              finalResult: event.data as unknown as OrchestrateResponse,
              active: null,
              isStreaming: false,
            }));
            continue;
          }
          if (event.status === "error") finished = true;
          const elapsedSeconds = Math.floor((Date.now() - started) / 1000);
          setState((previous) => applyEvent(previous, event, elapsedSeconds));
        }
      }

      if (!finished) fail(DROPPED);
    } catch (error) {
      if ((error as Error).name === "AbortError") return;
      fail((error as Error).message || "Stream error");
    }
  }, []);

  const abortWorkflow = useCallback(() => {
    abortRef.current?.abort();
    setState((previous) => ({ ...previous, active: null, isStreaming: false }));
  }, []);

  const clearResults = useCallback(() => {
    try {
      sessionStorage.removeItem(SESSION_KEY);
    } catch {
      /* ignore */
    }
    setState(makeInitialState());
  }, []);

  return { state, startWorkflow, abortWorkflow, clearResults };
}
