import AgentFace from "@/components/AgentFace";
import { AGENTS } from "@/lib/agent-config";
import { BoardJob, NodeName, WorkflowState } from "@/lib/workflow-types";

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

export default function TeamPanel({ state }: { state: WorkflowState }) {
  const overall = state.isStreaming
    ? "Working"
    : state.error
      ? "Stopped"
      : state.finalResult
        ? "Done"
        : "Ready";

  return (
    <aside className="card team" aria-labelledby="team-title">
      <h2 id="team-title">
        Live AI Team <span className="mono">{overall}</span>
      </h2>
      <ol>
        {AGENTS.map((agent) => {
          const status =
            state.failedNode === agent.node
              ? "Error"
              : state.active === agent.node
                ? "Working"
                : state.done.includes(agent.node)
                  ? "Completed"
                  : "Waiting";
          const note =
            status === "Working"
              ? (state.log.filter((line) => line.node === agent.node).at(-1)?.message ??
                agent.working)
              : status === "Completed"
                ? outcome(agent.node, state.jobs)
                : "";
          return (
            <li key={agent.node} className="agent" data-state={status} aria-label={agent.label}>
              <AgentFace agent={agent} />
              <div>
                <h3>{agent.label}</h3>
                <p>{agent.does}</p>
                <span className="status">
                  <span>{note ? `${status} · ${note}` : status}</span>
                </span>
              </div>
            </li>
          );
        })}
      </ol>
    </aside>
  );
}
