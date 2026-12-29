import Image from "next/image";
import { CSSProperties, Ref } from "react";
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

function Match({ job, best }: { job: OrchestrateJobResult; best: boolean }) {
  const pct = Math.round(job.match_score * 100);
  const url = webUrl(job.url);
  return (
    <article className={`match glass${best ? " best" : ""}`}>
      <div className="dial" style={{ "--match-percent": pct } as CSSProperties}>
        <span role="img" aria-label={`${pct}% match`} />
        <small>match</small>
      </div>
      <div className="what">
        <em className="rank">{best ? "★ Best match" : pct >= 80 ? "Strong match" : "Match"}</em>
        <h3>{job.title}</h3>
        <p className="meta">
          {job.company}
          {url && ` · ${url.hostname.replace(/^www\./, "")}`}
        </p>
        {((job.strengths?.length ?? 0) > 0 || (job.gaps?.length ?? 0) > 0) && (
          <ul className="fit">
            {job.strengths?.map((strength) => (
              <li key={strength}>✓ {strength}</li>
            ))}
            {job.gaps?.map((gap) => (
              <li key={gap} className="gap">
                ! {gap}
              </li>
            ))}
          </ul>
        )}
        {job.evaluation && (
          <blockquote>
            <i className="face" aria-hidden="true">
              <Image src="/images/tailor_avatar.webp" alt="" width={229} height={305} unoptimized />
            </i>
            <p>
              <b>Tailor&apos;s take</b>
              {verdict(job.evaluation)}
            </p>
          </blockquote>
        )}
        {url && (
          <a href={url.href} target="_blank" rel="noopener noreferrer">
            View posting →
          </a>
        )}
      </div>
    </article>
  );
}

export default function MissionReport({
  result,
  jobs,
  ref,
}: {
  result: OrchestrateResponse;
  jobs: BoardJob[];
  ref: Ref<HTMLElement>;
}) {
  const matches = [...result.shortlisted_jobs].sort(
    (first, second) => second.match_score - first.match_score,
  );

  return (
    <section className="results" ref={ref}>
      <header className="report">
        <h2>
          Here&apos;s what <b>we found.</b>
        </h2>
        <dl>
          <div>
            <dt>found</dt>
            <dd>{jobs.length}</dd>
          </div>
          <div>
            <dt>expired</dt>
            <dd>{jobs.filter((job) => job.stage === "expired").length}</dd>
          </div>
          <div>
            <dt>worth applying</dt>
            <dd className="ok">{matches.length}</dd>
          </div>
        </dl>
      </header>
      {matches.length === 0 ? (
        <p className="glass none">
          No offer reached your threshold. Try lowering it or broadening your search.
        </p>
      ) : (
        <div className={`matches${matches.length === 1 ? " single" : ""}`}>
          {matches.map((job, index) => (
            <Match key={job.id + job.url} job={job} best={index === 0} />
          ))}
        </div>
      )}
    </section>
  );
}
