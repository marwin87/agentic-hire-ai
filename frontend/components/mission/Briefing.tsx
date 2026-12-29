import { useRef, useState } from "react";
import { CvStatus } from "@/hooks/useCvUpload";
import { ALLOWED_CV_ACCEPT, MAX_CV_MEGABYTES } from "@/lib/cv-upload";

const QUICK_FILTERS = ["Remote", "Warsaw", "Senior", "No Tech Lead roles"];

// What the chosen threshold does, so the user knows which way to move the slider
function thresholdHint(percent: number): string {
  if (percent === 0) return "You will see every active job we score, even poor fits.";
  const effect = `Jobs scoring ${percent}% or more against your CV become matches.`;
  if (percent < 50) return `${effect} Broad: more results, many loose fits.`;
  if (percent <= 70) return `${effect} Balanced: a good place to start.`;
  if (percent <= 85) return `${effect} Strict: only strong fits, so fewer results.`;
  return `${effect} Very strict: you may get no matches at all.`;
}

function dossier(cv: CvStatus): { title: string; note: string } {
  switch (cv.type) {
    case "checking":
      return { title: "Checking your CV…", note: "One moment" };
    case "uploading":
      return { title: "Uploading…", note: "Keep this page open" };
    case "processing":
      return { title: cv.filename, note: "Reading your CV…" };
    case "success":
      return { title: cv.filename, note: cv.warning ?? "CV ready · click to replace" };
    case "error":
      return { title: "Drop your CV here", note: cv.message };
    default:
      return {
        title: "Drop your CV here",
        note: `PDF or DOCX, max ${MAX_CV_MEGABYTES} MB · or click to browse`,
      };
  }
}

export default function Briefing({
  cv,
  upload,
  criteria,
  onCriteria,
  percent,
  onPercent,
  running,
  canClear,
  error,
  finished,
  onLaunch,
  onStop,
  onClear,
}: {
  cv: CvStatus;
  upload: (file: File) => Promise<void>;
  criteria: string;
  onCriteria: (value: string) => void;
  percent: number;
  onPercent: (value: number) => void;
  running: boolean;
  canClear: boolean;
  error: string | null;
  finished: boolean;
  onLaunch: () => void;
  onStop: () => void;
  onClear: () => void;
}) {
  const [dragging, setDragging] = useState(false);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const hasCv = cv.type === "success";
  const hasCriteria = criteria.trim() !== "";
  const busy = cv.type === "checking" || cv.type === "uploading" || cv.type === "processing";
  const { title, note } = dossier(cv);

  const status = running
    ? "Searching now. You can stop anytime."
    : error
      ? error
      : finished
        ? "Done. Adjust your search or run it again."
        : cv.type === "processing"
          ? "Your CV is still being processed."
          : hasCv && hasCriteria
            ? "All set. Your team is ready."
            : !hasCv && !hasCriteria
              ? "Add your CV and describe the job."
              : hasCv
                ? "Now tell us what job you want."
                : "We still need your CV.";

  function addFilter(order: string) {
    const current = criteria.trim().replace(/[,.]$/, "");
    onCriteria(current ? `${current}, ${order}` : order);
    textarea.current?.focus();
  }

  return (
    <form
      className="brief glass"
      onSubmit={(event) => {
        event.preventDefault();
        if (hasCv && hasCriteria && !running) onLaunch();
      }}
    >
      <div className={`order${hasCv ? " ok" : ""}`}>
        <h2>
          <i>1</i> Add your CV
        </h2>
        <label
          className={`drop${dragging ? " over" : ""}${busy ? " loading" : ""}`}
          onDragOver={(event) => {
            event.preventDefault();
            if (!running) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            const file = event.dataTransfer.files[0];
            if (file && !running) upload(file);
          }}
        >
          <input
            type="file"
            className="sr-only"
            accept={ALLOWED_CV_ACCEPT}
            disabled={running}
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) upload(file);
              event.target.value = "";
            }}
          />
          <svg viewBox="0 0 48 48" aria-hidden="true">
            <path d="M12 4h17l9 9v31H12zM29 4v10h9" />
            <path className="up" d="M24 36V22m-7 7 7-7 7 7" />
          </svg>
          <strong>{title}</strong>
          <span
            className={
              cv.type === "error" || (cv.type === "success" && cv.warning) ? "bad" : undefined
            }
          >
            {note}
          </span>
        </label>
      </div>

      <div className={`order${hasCriteria ? " ok" : ""}`}>
        <h2>
          <i>2</i> What are you looking for?
        </h2>
        <textarea
          ref={textarea}
          aria-label="Job criteria"
          rows={3}
          value={criteria}
          disabled={running}
          onChange={(event) => onCriteria(event.target.value)}
          placeholder="e.g. Python developer, remote or Warsaw"
        />
        <div className="chips" role="group" aria-label="Quick filters">
          {QUICK_FILTERS.map((order) => (
            <button key={order} type="button" disabled={running} onClick={() => addFilter(order)}>
              {order}
            </button>
          ))}
        </div>
        <label className="range">
          Show jobs that match at least
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={percent}
            aria-describedby="threshold-hint"
            disabled={running}
            onChange={(event) => onPercent(Number(event.target.value))}
          />
          <output>{percent}%</output>
        </label>
        <p id="threshold-hint" className="hint">
          {thresholdHint(percent)}
        </p>
      </div>

      <div className="order launch">
        <h2>
          <i>3</i> Start the search
        </h2>
        <button type="submit" className="go" disabled={running || !hasCv || !hasCriteria}>
          {running ? "Searching…" : finished ? "Search again" : "Find jobs"}
        </button>
        <p className={`ready${error && !running ? " bad" : ""}`} role="status">
          {status}
        </p>
        {/* always takes its line, so nothing moves when it appears */}
        <div className="after">
          {running && (
            <button type="button" className="textlink" onClick={onStop}>
              Stop
            </button>
          )}
          {!running && canClear && (
            <button type="button" className="textlink" onClick={onClear}>
              Clear
            </button>
          )}
        </div>
      </div>
    </form>
  );
}
