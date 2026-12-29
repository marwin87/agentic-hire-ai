import {
  BoardJob,
  JobStage,
  NODE_ORDER,
  NodeName,
  StreamEvent,
  WorkflowState,
} from "./workflow-types";

const STAGE_RANK: Record<JobStage, number> = {
  found: 0,
  active: 1,
  expired: 1,
  scored: 2,
  ready: 3,
};

// The URL identifies an offer; offers without one must not merge into one card
export function jobKey(job: { url: string; title: string; company: string }): string {
  return job.url && job.url !== "N/A" ? job.url : `${job.title}@${job.company}`;
}

// A rescout reports the same offer again: update its card, never move it back
export function upsertJob(jobs: BoardJob[], next: BoardJob): BoardJob[] {
  const index = jobs.findIndex((job) => job.key === next.key);
  if (index < 0) return [...jobs, next];
  if (STAGE_RANK[next.stage] < STAGE_RANK[jobs[index].stage]) return jobs;
  const copy = [...jobs];
  copy[index] = { ...copy[index], ...next };
  return copy;
}

// Whoever was speaking when the run broke, also between two steps
export function lastSpeaker(state: WorkflowState): NodeName | null {
  const spoken = state.log.at(-1)?.node;
  return state.active ?? (spoken && spoken !== "cv" ? spoken : null);
}

export function outcome(node: NodeName, jobs: BoardJob[]): string {
  const expired = jobs.filter((job) => job.stage === "expired").length;
  const scored = jobs.filter((job) => job.score !== undefined).length;
  if (node === "scout") return `${jobs.length} offers`;
  if (node === "validate_jobs") {
    // validation stops at the offer limit: what is still "found" was never checked
    const live = jobs.filter((job) => job.stage !== "found" && job.stage !== "expired").length;
    return `${live} live, ${expired} expired`;
  }
  if (node === "orchestrator") return `${scored} scored`;
  return `${jobs.filter((job) => job.stage === "ready").length} ready`;
}

function report(node: NodeName, jobs: BoardJob[]): string {
  if (node === "validate_jobs") return `Validator checked offers: ${outcome(node, jobs)}.`;
  const count = parseInt(outcome(node, jobs), 10);
  const many = (word: string) => `${count} ${count === 1 ? word : `${word}s`}`;
  if (node === "scout") return `Scout discovered ${many("offer")}.`;
  if (node === "orchestrator") return `Orchestrator scored ${many("offer")}.`;
  return `Tailor prepared ${many("verdict")}.`;
}

export function applyEvent(
  state: WorkflowState,
  event: StreamEvent,
  elapsedSeconds: number,
): WorkflowState {
  const node = NODE_ORDER.includes(event.node as NodeName) ? (event.node as NodeName) : null;
  const data = event.data;

  if (event.status === "error") {
    const message = typeof data.message === "string" ? data.message : "Unknown error";
    return {
      ...state,
      error: message,
      failedNode: lastSpeaker(state),
      active: null,
      isStreaming: false,
    };
  }
  if (!node) return state;

  if (event.status === "complete") {
    return {
      ...state,
      active: state.active === node ? null : state.active,
      done: state.done.includes(node) ? state.done : [...state.done, node],
      history: [...state.history, report(node, state.jobs)],
    };
  }

  const speaking = {
    ...state,
    active: node,
    done: state.done.filter((finished) => finished !== node),
  };

  if (event.status === "log") {
    const message = String(data.message ?? "").trim();
    const round =
      typeof data.run === "number" && typeof data.max_runs === "number"
        ? { run: data.run, max: data.max_runs }
        : state.round;
    return { ...speaking, round, log: [...state.log, { at: elapsedSeconds, node, message }] };
  }

  if (event.status === "job") {
    const job = data as unknown as Omit<BoardJob, "key">;
    return { ...speaking, jobs: upsertJob(state.jobs, { ...job, key: jobKey(job) }) };
  }

  return state;
}
