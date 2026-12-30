// Turns the backend's ingestion stage into the Scout's words and a step counter.
export interface CvProgress {
  stage: "checking" | "reading" | "saving";
  pages_done: number;
  pages_total: number;
  elapsed_seconds: number;
  stage_seconds: number;
}

const COMMENT_EVERY_SECONDS = 20;

// Fill a long step. They fit any step and promise nothing: we don't know how long it takes.
const COMMENTS = [
  "Still on it. The model may need a moment to wake up.",
  "Reading carefully. Some parts take a while.",
  "Good time to think about the job you want next.",
  "Layouts, dates, skills: I’m taking it all in.",
  "I’d rather read it properly than guess.",
  "Still here. Quiet just means I’m concentrating.",
  "The better I know your CV, the better the team can match you.",
  "You can stretch your legs. I’ll keep going.",
  "Job titles, tools, years: these are what I’m after.",
  "No rush on your side. I’ve got this part.",
  "My teammates are waiting for this too.",
  "Big files and small computers need a bit of patience.",
];

/** A new step says what it does; while it lasts, the comments take turns. */
export function describeProgress(progress: CvProgress) {
  const step = describeStep(progress);
  if (progress.stage_seconds < COMMENT_EVERY_SECONDS) return step;
  // counted from the upload, so a comment does not come back on the next step
  const turn = Math.floor(progress.elapsed_seconds / COMMENT_EVERY_SECONDS);
  return { ...step, say: COMMENTS[turn % COMMENTS.length] };
}

/** Steps are: the check, every page, the save. A DOCX has no pages. */
function describeStep({ stage, pages_done, pages_total }: CvProgress) {
  const total = pages_total + 2;
  if (stage === "checking") return { done: 0, total, say: "First I’m making sure this is a CV." };
  if (stage === "saving") {
    return {
      done: total - 1,
      total,
      say: "Almost done. I’m saving what I learned about you.",
    };
  }
  const pages = pages_total === 1 ? "page" : "pages";
  return {
    done: 1 + pages_done,
    total,
    say: pages_done
      ? `I’ve read ${pages_done} of ${pages_total} ${pages} of your CV.`
      : `I’m going through your CV, ${pages_total} ${pages} in all.`,
  };
}

export function formatElapsed(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
