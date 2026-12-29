import { buildCriteria, NO_PREFERENCE, Preferences } from "@/lib/criteria";

const CHOICES = [
  { key: "mode", label: "Work mode", options: ["Remote", "Hybrid", "On-site"] },
  { key: "level", label: "Experience level", options: ["Junior", "Mid", "Senior", "Lead"] },
  { key: "type", label: "Employment type", options: ["B2B", "Permanent", "Contract"] },
] as const;

const AVOID = ["No relocation", "No management positions", "No on-site jobs"];

export default function PreferencesStep({
  preferences,
  onChange,
  titleMissing,
  onBack,
}: {
  preferences: Preferences;
  onChange: (next: Preferences) => void;
  titleMissing: boolean;
  onBack: () => void;
}) {
  const set = (changes: Partial<Preferences>) => onChange({ ...preferences, ...changes });
  // "No preference" stands alone; the other options add up, in the order shown
  function toggle(key: "mode" | "level" | "type", option: string, options: readonly string[]) {
    const current = preferences[key];
    if (current.includes(option)) return set({ [key]: current.filter((item) => item !== option) });
    if (option === NO_PREFERENCE) return set({ [key]: [option] });
    set({ [key]: options.filter((item) => item === option || current.includes(item)) });
  }
  const text = (key: "title" | "location" | "salary" | "avoidMore") => ({
    value: preferences[key],
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => set({ [key]: event.target.value }),
  });

  return (
    <>
      <h2 tabIndex={-1}>What kind of opportunity are you looking for?</h2>
      <p className="lead">
        Only the job title is required. Each extra detail makes results sharper.
      </p>
      <div className="grid2">
        <label className={`field${titleMissing ? " invalid" : ""}`}>
          Job title *
          <input {...text("title")} placeholder="Senior Python Developer" autoComplete="off" />
        </label>
        <label className="field">
          Location
          <input {...text("location")} placeholder="Warsaw, Poland" />
        </label>
      </div>
      {CHOICES.map(({ key, label, options }) => (
        <div key={key} className="group" role="group" aria-label={label}>
          <span>{label}</span>
          <div className="chips">
            {[...options, NO_PREFERENCE].map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={preferences[key].includes(option)}
                onClick={() => toggle(key, option, options)}
              >
                {option}
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="group">
        <label className="field">
          Salary expectations (optional)
          <input {...text("salary")} placeholder="e.g. 25 000 PLN net B2B per month" />
        </label>
      </div>
      <div className="group" role="group" aria-label="Anything we should avoid?">
        <span>Anything we should avoid?</span>
        <div className="chips">
          {AVOID.map((option) => {
            const on = preferences.avoid.includes(option);
            return (
              <button
                key={option}
                type="button"
                aria-pressed={on}
                onClick={() =>
                  set({
                    avoid: on
                      ? preferences.avoid.filter((item) => item !== option)
                      : [...preferences.avoid, option],
                  })
                }
              >
                {option}
              </button>
            );
          })}
        </div>
        <label className="field">
          <span className="sr-only">Other things to avoid</span>
          <input {...text("avoidMore")} placeholder="Something else, e.g. no gambling companies" />
        </label>
      </div>
      {preferences.mode.length === 0 && (
        <div className="hint warn">
          Before we start, do you have a preferred work arrangement? Pick one above, or choose “No
          preference”.
        </div>
      )}
      <div className="preview">
        <span className="mono">Your AI team will search for</span>
        <p>
          {preferences.title.trim()
            ? buildCriteria(preferences)
            : "Tell us the job title to see the search."}
        </p>
      </div>
      <div className="nav-row">
        <button type="button" className="link" onClick={onBack}>
          ← Back
        </button>
        <button type="submit" className="btn primary">
          Continue to search settings →
        </button>
      </div>
    </>
  );
}
