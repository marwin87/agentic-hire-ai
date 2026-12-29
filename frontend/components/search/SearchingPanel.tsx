import { AGENTS } from "@/lib/agent-config";
import { BoardJob, WorkflowState } from "@/lib/workflow-types";
import { outcome } from "./TeamPanel";

const STAGES = [
  "Searching for relevant opportunities",
  "Validating job offers",
  "Evaluating compatibility",
  "Preparing recommendations",
];

function label(job: BoardJob): string {
  if (job.score !== undefined) return `${Math.round(job.score * 100)}%`;
  return job.stage === "expired" ? "expired" : job.stage === "found" ? "found" : "live";
}

export default function SearchingPanel({
  state,
  onStop,
  onRetry,
  onBack,
}: {
  state: WorkflowState;
  onStop: () => void;
  onRetry: () => void;
  onBack: () => void;
}) {
  const failed = state.error !== null;

  return (
    <section className="card step" aria-live="polite">
      <h2 tabIndex={-1}>{failed ? "Something went wrong" : "Your AI team is on it"}</h2>
      {!failed && (
        <p className="lead">
          This takes a few minutes. Keep this tab open: leaving the page stops the search.
          {state.round && state.round.run > 1 && ` Round ${state.round.run} of ${state.round.max}.`}
        </p>
      )}
      <ol className="stages">
        {AGENTS.map((agent, index) => {
          const done = state.done.includes(agent.node);
          const className =
            state.failedNode === agent.node
              ? "fail"
              : state.active === agent.node
                ? "now"
                : done
                  ? "done"
                  : "";
          return (
            <li key={agent.node} className={className}>
              {STAGES[index]}
              <small>{done ? outcome(agent.node, state.jobs) : ""}</small>
            </li>
          );
        })}
      </ol>
      {failed && <div className="hint bad">{state.error} Your CV and preferences are kept.</div>}
      {state.jobs.length > 0 ? (
        <ul className="offers" aria-label="Offers so far">
          {state.jobs.map((job) => (
            <li key={job.key}>
              <span>
                {job.title} <span className="muted">· {job.company}</span>
              </span>
              <span className="mono">{label(job)}</span>
            </li>
          ))}
        </ul>
      ) : (
        !failed &&
        [1, 2].map((card) => (
          <div key={card} className="skeleton" aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
        ))
      )}
      <div className="nav-row">
        {failed ? (
          <>
            <button type="button" className="link" onClick={onBack}>
              Back to settings
            </button>
            <button type="button" className="btn primary" onClick={onRetry}>
              Try again
            </button>
          </>
        ) : (
          <button type="button" className="link" onClick={onStop}>
            Stop search
          </button>
        )}
      </div>
    </section>
  );
}
