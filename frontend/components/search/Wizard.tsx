import { useEffect, useRef, useState } from "react";
import { useToast } from "@/components/Toasts";
import { CvStatus } from "@/hooks/useCvUpload";
import { buildCriteria, Preferences } from "@/lib/criteria";
import { LogLine } from "@/lib/workflow-types";
import CvStep from "./CvStep";
import PreferencesStep from "./PreferencesStep";
import SettingsStep from "./SettingsStep";

const STEPS = ["Your CV", "Preferences", "AI Search"];

export default function Wizard({
  cv,
  cvLog,
  upload,
  step,
  onStep,
  preferences,
  onPreferences,
  percent,
  onPercent,
  onLaunch,
}: {
  cv: CvStatus;
  cvLog: LogLine[];
  upload: (file: File) => Promise<void>;
  step: number;
  onStep: (step: number) => void;
  preferences: Preferences;
  onPreferences: (next: Preferences) => void;
  percent: number;
  onPercent: (value: number) => void;
  onLaunch: () => void;
}) {
  const toast = useToast();
  const [titleMissing, setTitleMissing] = useState(false);
  const panel = useRef<HTMLElement>(null);
  const moved = useRef(false);
  const hasCv = cv.type === "success";
  const hasTitle = preferences.title.trim() !== "";

  // Keyboard and screen reader users land on the new step's heading
  useEffect(() => {
    if (!moved.current) return;
    moved.current = false;
    panel.current?.querySelector("h2")?.focus({ preventScroll: true });
  }, [step]);

  function go(next: number) {
    if (next > 0 && !hasCv) return toast("Add your CV first.", true);
    if (next > 1 && !hasTitle) {
      setTitleMissing(true);
      onStep(1);
      return toast("Tell us the job title first.", true);
    }
    moved.current = true;
    onStep(next);
  }

  return (
    <form
      className="card"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (step < 2) go(step + 1);
        else if (hasCv && hasTitle) onLaunch();
      }}
    >
      <ol className="steps" aria-label="Progress">
        {STEPS.map((name, index) => (
          <li key={name} className={index < step ? "done" : undefined}>
            <button
              type="button"
              aria-current={index === step ? "step" : undefined}
              onClick={() => go(index)}
            >
              <small>0{index + 1}</small>
              <span>{name}</span>
            </button>
          </li>
        ))}
      </ol>
      <section key={step} className="step" ref={panel}>
        {step === 0 && <CvStep cv={cv} cvLog={cvLog} upload={upload} onContinue={() => go(1)} />}
        {step === 1 && (
          <PreferencesStep
            preferences={preferences}
            onChange={(next) => {
              setTitleMissing(false);
              onPreferences(next);
            }}
            titleMissing={titleMissing}
            onBack={() => go(0)}
          />
        )}
        {step === 2 && (
          <SettingsStep
            percent={percent}
            onPercent={onPercent}
            summary={buildCriteria(preferences)}
            onEdit={() => go(1)}
          />
        )}
      </section>
    </form>
  );
}
