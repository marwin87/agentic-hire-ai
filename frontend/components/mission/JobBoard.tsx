import { BoardJob } from "@/lib/workflow-types";

const percent = (job: BoardJob) =>
  job.score === undefined ? "" : `${Math.round(job.score * 100)}%`;

function Lane({
  title,
  jobs,
  count,
  win,
  scored,
}: {
  title: string;
  jobs: BoardJob[];
  count: number;
  win?: boolean;
  scored?: boolean;
}) {
  return (
    <div className={`lane glass${win ? " win" : ""}`}>
      <header>
        {title} <b>{count}</b>
      </header>
      {jobs.map((job) => {
        const dead = job.stage === "expired";
        const low = scored && job.shortlisted === false;
        return (
          <div key={job.key} className={`job${dead ? " dead" : low ? " low" : ""}`}>
            {scored && <em>{percent(job)}</em>}
            <strong>{job.title}</strong>
            <small>{dead ? "Expired offer" : low ? "Below threshold" : job.company}</small>
          </div>
        );
      })}
    </div>
  );
}

export default function JobBoard({ jobs }: { jobs: BoardJob[] }) {
  const verified = jobs.filter((job) => job.stage !== "found");
  const scored = jobs.filter((job) => job.stage === "scored" || job.stage === "ready");
  const matches = jobs.filter((job) => job.stage === "ready");

  return (
    <section className="board" aria-label="Job board">
      <Lane title="Discovered" jobs={jobs} count={jobs.length} />
      <Lane
        title="Verified"
        jobs={verified}
        count={verified.filter((job) => job.stage !== "expired").length}
      />
      <Lane title="Scored" jobs={scored} count={scored.length} scored />
      <Lane title="Your matches" jobs={matches} count={matches.length} win scored />
    </section>
  );
}
