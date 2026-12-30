import { useState } from "react";
import { CvStatus } from "@/hooks/useCvUpload";
import { describeProgress, formatElapsed } from "@/lib/cv-progress";
import { ALLOWED_CV_ACCEPT, MAX_CV_MEGABYTES } from "@/lib/cv-upload";
import { LogLine } from "@/lib/workflow-types";

export default function CvStep({
  cv,
  cvLog,
  upload,
  onContinue,
}: {
  cv: CvStatus;
  cvLog: LogLine[];
  upload: (file: File) => Promise<void>;
  onContinue: () => void;
}) {
  const [dragging, setDragging] = useState(false);
  const filename = cv.type === "success" || cv.type === "processing" ? cv.filename : "";
  const busy = cv.type === "checking" || cv.type === "uploading" || cv.type === "processing";
  // processing can hang for good (API restart), so another file is still accepted then
  const blocked = cv.type === "checking" || cv.type === "uploading";
  const progress = cv.type === "processing" ? cv.progress : undefined;
  const steps = progress && describeProgress(progress);
  const phase =
    cv.type === "checking"
      ? "Checking your CV…"
      : cv.type === "uploading"
        ? "Uploading…"
        : cv.type === "processing"
          ? progress
            ? `Reading your CV… ${formatElapsed(progress.elapsed_seconds)} · this can take a few minutes`
            : (cvLog.at(-1)?.message ?? "Reading your CV…")
          : "Ready";

  const dropTarget = {
    onDragOver: (event: React.DragEvent) => {
      event.preventDefault();
      setDragging(true);
    },
    onDragLeave: () => setDragging(false),
    onDrop: (event: React.DragEvent) => {
      event.preventDefault();
      setDragging(false);
      const file = event.dataTransfer.files[0];
      if (file && !blocked) upload(file);
    },
  };

  const picker = (
    <input
      type="file"
      accept={ALLOWED_CV_ACCEPT}
      disabled={blocked}
      onChange={(event) => {
        const file = event.target.files?.[0];
        if (file) upload(file);
        event.target.value = "";
      }}
    />
  );

  return (
    <>
      <h2 tabIndex={-1}>Let’s start with your CV</h2>
      <p className="lead">
        Your AI team needs to understand your experience before searching for opportunities.
      </p>
      {filename || busy ? (
        <div className={`file${dragging ? " over" : ""}`} {...dropTarget}>
          <span className="icon" aria-hidden="true">
            {filename.split(".").pop()?.toUpperCase() || "CV"}
          </span>
          <span className="name">
            <b>{filename}</b>
            <br />
            <span className="muted" role="status">
              {phase}
            </span>
          </span>
          {!blocked && (
            <label className="btn drop-inline">
              Replace
              <span className="sr-only">{picker}</span>
            </label>
          )}
          {busy && (
            <progress
              className="bar"
              aria-label="Reading your CV"
              // a part of the running step shows, so the bar is never empty
              value={steps && steps.done + 0.4}
              max={steps?.total}
            />
          )}
        </div>
      ) : (
        <label className={`drop${dragging ? " over" : ""}`} {...dropTarget}>
          {picker}
          <strong>Drop your CV here</strong>
          <span className="muted">
            or click to choose a file · PDF or DOCX, max {MAX_CV_MEGABYTES} MB
          </span>
        </label>
      )}
      <div aria-live="polite">
        {cv.type === "error" && <div className="hint bad">{cv.message}</div>}
        {cv.type === "success" && cv.warning && <div className="hint warn">{cv.warning}</div>}
        {cv.type === "success" && !cv.warning && (
          <div className="hint ok">
            <span>
              <b>Your CV has been uploaded successfully.</b> Your team will use it to score every
              offer.
            </span>
          </div>
        )}
      </div>
      <div className="nav-row">
        <span className="muted" id="cv-next">
          {cv.type === "success" ? "Next: tell us what you want." : "Add your CV to continue."}
        </span>
        <button
          type="button"
          className="btn primary"
          disabled={cv.type !== "success"}
          onClick={onContinue}
        >
          Continue to preferences →
        </button>
      </div>
    </>
  );
}
