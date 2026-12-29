import { useState } from "react";
import AgentFace from "@/components/AgentFace";
import { AGENTS } from "@/lib/agent-config";
import { BoardJob, OrchestrateJobResult, OrchestrateResponse } from "@/lib/workflow-types";

// evaluation arrives as "portal -> url\n\nsentence"; only the sentence is shown
function verdict(evaluation: string): string {
  const [first, ...rest] = evaluation.split("\n\n");
  return rest.length && first.includes(" -> ") ? rest.join("\n\n") : evaluation;
}

// Offer URLs come from scraped pages, so only web links are turned into anchors
function webUrl(url: string): URL | null {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed : null;
  } catch {
    return null;
  }
}

function JobCard({ job, recommended }: { job: OrchestrateJobResult; recommended: boolean }) {
  const [open, setOpen] = useState(false);
  const url = webUrl(job.url);
  const tailor = AGENTS[3];
  const why = job.evaluation ? verdict(job.evaluation) : job.analysis;

  return (
    <article className="card job">
      <header>
        <div>
          <h4>{job.title}</h4>
          <span className="muted">
            {job.company}
            {url && ` · ${url.hostname.replace(/^www\./, "")}`}
          </span>
        </div>
        <div className="score">
          {Math.round(job.match_score * 100)}%<small>match</small>
        </div>
      </header>
      {recommended && (
        <ul className="skills">
          {job.strengths?.map((strength) => (
            <li key={strength}>✓ {strength} · covered</li>
          ))}
          {job.gaps?.map((gap) => (
            <li key={gap} className="gap">
              ! {gap} · missing
            </li>
          ))}
        </ul>
      )}
      {recommended && why && (
        <div className="says">
          <AgentFace agent={tailor} />
          <div className="bubble">
            <b>Why we recommend this job</b>
            {why}
          </div>
        </div>
      )}
      {!recommended && job.analysis && (
        <div className="why">
          <b>Why it scored lower</b>
          {job.analysis}
        </div>
      )}
      {open && <p className="more">{job.analysis}</p>}
      <div className="actions">
        {recommended && job.analysis && (
          <button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? "Hide details" : "View details"}
          </button>
        )}
        {url && (
          <a className="btn" href={url.href} target="_blank" rel="noopener noreferrer">
            Open posting ↗
          </a>
        )}
        <span className="saved">✓ Saved to My Jobs</span>
      </div>
    </article>
  );
}

export default function Results({
  result,
  jobs,
  threshold,
  onChange,
}: {
  result: OrchestrateResponse;
  jobs: BoardJob[];
  threshold: number;
  onChange: () => void;
}) {
  const best = [...result.shortlisted_jobs].sort(
    (first, second) => second.match_score - first.match_score,
  );
  const rest = [...result.rejected_jobs].sort(
    (first, second) => second.match_score - first.match_score,
  );
  const groups = [
    { name: "Highly relevant", jobs: best.filter((job) => job.match_score >= 0.8), good: true },
    { name: "Good matches", jobs: best.filter((job) => job.match_score < 0.8), good: true },
    { name: "Other opportunities", jobs: rest, good: false },
  ].filter((group) => group.jobs.length > 0);
  const found = best.length + rest.length;
  const expired = jobs.filter((job) => job.stage === "expired").length;

  return (
    <section>
      <div className="card results-head">
        <h2 tabIndex={-1}>
          Your AI team found {found} {found === 1 ? "opportunity" : "opportunities"}.
        </h2>
        <p className="lead">
          {found === 0
            ? "There were no offers to score. Check that job search is online, or broaden the job title."
            : best.length
              ? `${best.length} worth applying for. Start at the top: read why, then open the posting.`
              : `None reached your ${threshold}%. Lower it or broaden the job title.`}
        </p>
        <div className="summary">
          <span>{jobs.length} discovered</span>
          <span>{expired} expired</span>
          <span>{found} scored</span>
        </div>
        <button type="button" className="btn" onClick={onChange}>
          Change search
        </button>
      </div>
      {groups.map((group) => (
        <div key={group.name}>
          <div className="tier">
            <h3>{group.name}</h3>
            <span className="mono">{group.jobs.length}</span>
          </div>
          {group.jobs.map((job) => (
            <JobCard key={job.id + job.url} job={job} recommended={group.good} />
          ))}
        </div>
      ))}
    </section>
  );
}
