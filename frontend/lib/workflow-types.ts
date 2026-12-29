export type NodeName = "scout" | "validate_jobs" | "orchestrator" | "tailor";
export type JobStage = "found" | "active" | "expired" | "scored" | "ready";

export interface BoardJob {
  key: string;
  title: string;
  company: string;
  url: string;
  stage: JobStage;
  score?: number;
  shortlisted?: boolean;
}

export interface LogLine {
  at: number; // seconds since the run started
  node: NodeName | "cv" | null;
  message: string;
}

export interface OrchestrateJobResult {
  id: string;
  title: string;
  company: string;
  url: string;
  match_score: number;
  analysis: string | null;
  strengths?: string[];
  gaps?: string[];
  evaluation: string | null;
  error: string | null;
}

export interface OrchestrateResponse {
  all_jobs: OrchestrateJobResult[];
  shortlisted_jobs: OrchestrateJobResult[];
  rejected_jobs: OrchestrateJobResult[];
  status: string;
  error_count: number;
}

export interface StreamEvent {
  node: string;
  status: string;
  data: Record<string, unknown>;
}

export interface WorkflowState {
  jobs: BoardJob[];
  log: LogLine[];
  active: NodeName | null;
  done: NodeName[];
  round: { run: number; max: number } | null;
  finalResult: OrchestrateResponse | null;
  history: string[]; // what each agent has finished, in order, round by round
  error: string | null;
  failedNode: NodeName | null;
  isStreaming: boolean;
}

export const NODE_ORDER: NodeName[] = ["scout", "validate_jobs", "orchestrator", "tailor"];

export function makeInitialState(): WorkflowState {
  return {
    jobs: [],
    log: [],
    active: null,
    done: [],
    round: null,
    finalResult: null,
    history: [],
    error: null,
    failedNode: null,
    isStreaming: false,
  };
}
