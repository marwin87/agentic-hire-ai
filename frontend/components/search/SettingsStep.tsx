const LEVELS = [
  { percent: 40, name: "More opportunities", note: "Show me more potential opportunities." },
  { percent: 60, name: "Balanced", note: "A balance between relevance and quantity." },
  { percent: 80, name: "Highly relevant", note: "Only show jobs that closely match my profile." },
];

function effect(percent: number): string {
  if (percent < 50) return "Broad: more results, including looser fits.";
  if (percent <= 70) return "Balanced: a good place to start.";
  if (percent <= 85) return "Strict: strong fits only, so fewer results.";
  return "Very strict: you may get no recommendations.";
}

export default function SettingsStep({
  percent,
  onPercent,
  summary,
  onEdit,
}: {
  percent: number;
  onPercent: (value: number) => void;
  summary: string;
  onEdit: () => void;
}) {
  return (
    <>
      <h2 tabIndex={-1}>How selective should your AI team be?</h2>
      <p className="lead">
        Every offer gets a match score against your CV. Choose the lowest score you want
        recommended.
      </p>
      <div className="levels" role="group" aria-label="Selectivity">
        {LEVELS.map((level) => (
          <button
            key={level.percent}
            type="button"
            aria-pressed={percent === level.percent}
            onClick={() => onPercent(level.percent)}
          >
            <em>{level.percent}%</em>
            <b>{level.name}</b>
            {level.note}
          </button>
        ))}
      </div>
      <label className="range">
        Fine-tune
        <input
          type="range"
          min={0}
          max={100}
          step={5}
          value={percent}
          onChange={(event) => onPercent(Number(event.target.value))}
        />
        <output>{percent}%</output>
      </label>
      <div className="hint">
        Offers scoring {percent}% or more are recommended. The rest are listed under “Other
        opportunities”. {effect(percent)}
      </div>
      <div className="preview">
        <span className="mono">Your search</span>
        <p>{summary}</p>
        <button type="button" className="link" onClick={onEdit}>
          Edit preferences
        </button>
      </div>
      <div className="launch">
        <button type="submit" className="btn primary big">
          Find my next job
        </button>
        <p>Your AI team is ready to start working.</p>
      </div>
    </>
  );
}
