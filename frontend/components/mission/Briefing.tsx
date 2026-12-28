import { useRef, useState } from "react";
import { CvStatus } from "@/hooks/useCvUpload";
import { ALLOWED_CV_ACCEPT } from "@/lib/cv-upload";

const QUICK_ORDERS = ["Remote", "Warsaw", "Senior", "No Tech Lead roles"];

function dossier(cv: CvStatus): { title: string; note: string } {
  switch (cv.type) {
    case "checking":
      return { title: "Checking your dossier…", note: "One moment" };
    case "uploading":
      return { title: "Uploading…", note: "Keep this page open" };
    case "processing":
      return { title: cv.filename, note: "The crew is reading your CV…" };
    case "success":
      return { title: cv.filename, note: "Dossier received · click to replace" };
    case "error":
      return { title: "Drop your CV here", note: cv.message };
    default:
      return { title: "Drop your CV here", note: "PDF or DOCX, max 10 MB · or click to browse" };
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
  const hasOrders = criteria.trim() !== "";
  const busy = cv.type === "checking" || cv.type === "uploading" || cv.type === "processing";
  const { title, note } = dossier(cv);

  const status = running
    ? "Crew deployed. Orders are locked."
    : error
      ? error
      : finished
        ? "Mission complete. Change your orders or run again."
        : cv.type === "processing"
          ? "Your CV is still being processed."
          : hasCv && hasOrders
            ? "All set. Your crew is ready."
            : !hasCv && !hasOrders
              ? "Waiting for your dossier and orders."
              : hasCv
                ? "Now tell us what to hunt for."
                : "We still need your dossier.";

  function addOrder(order: string) {
    const current = criteria.trim().replace(/[,.]$/, "");
    onCriteria(current ? `${current}, ${order}` : order);
    textarea.current?.focus();
  }

  return (
    <form
      className="brief glass"
      onSubmit={(e) => {
        e.preventDefault();
        if (hasCv && hasOrders && !running) onLaunch();
      }}
    >
      <div className={`order${hasCv ? " ok" : ""}`}>
        <h2>
          <i>1</i> Hand over your dossier
        </h2>
        <label
          className={`drop${dragging ? " over" : ""}${busy ? " loading" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            if (!running) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const file = e.dataTransfer.files[0];
            if (file && !running) upload(file);
          }}
        >
          <input
            type="file"
            className="sr-only"
            accept={ALLOWED_CV_ACCEPT}
            disabled={running}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) upload(file);
              e.target.value = "";
            }}
          />
          <svg viewBox="0 0 48 48" aria-hidden="true">
            <path d="M12 4h17l9 9v31H12zM29 4v10h9" />
            <path className="up" d="M24 36V22m-7 7 7-7 7 7" />
          </svg>
          <strong>{title}</strong>
          <span className={cv.type === "error" ? "bad" : undefined}>{note}</span>
        </label>
      </div>

      <div className={`order${hasOrders ? " ok" : ""}`}>
        <h2>
          <i>2</i> Brief the crew
        </h2>
        <textarea
          ref={textarea}
          aria-label="Job criteria"
          rows={3}
          value={criteria}
          disabled={running}
          onChange={(e) => onCriteria(e.target.value)}
          placeholder="Which role should we hunt for? e.g. Python AI Developer…"
        />
        <div className="chips" role="group" aria-label="Quick orders">
          {QUICK_ORDERS.map((order) => (
            <button key={order} type="button" disabled={running} onClick={() => addOrder(order)}>
              {order}
            </button>
          ))}
        </div>
        <label className="range">
          Only show me matches above
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={percent}
            disabled={running}
            onChange={(e) => onPercent(Number(e.target.value))}
          />
          <output>{percent}%</output>
        </label>
      </div>

      <div className="order launch">
        <h2>
          <i>3</i> Give the order
        </h2>
        <button type="submit" className="go" disabled={running || !hasCv || !hasOrders}>
          {running ? "Agents working…" : finished ? "Run again" : "Launch agents"}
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
