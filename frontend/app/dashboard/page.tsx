"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import AgentLog from "@/components/search/AgentLog";
import Hero from "@/components/search/Hero";
import Results from "@/components/search/Results";
import SearchingPanel from "@/components/search/SearchingPanel";
import TeamCenter from "@/components/search/TeamCenter";
import Wizard from "@/components/search/Wizard";
import { useToast } from "@/components/Toasts";
import { useWorkflowState } from "@/context/workflow-state";
import { useCvUpload } from "@/hooks/useCvUpload";
import { useWorkflowStream } from "@/hooks/useWorkflowStream";
import { buildCriteria, EMPTY_PREFERENCES, Preferences, readPreferences } from "@/lib/criteria";
import { teamScene } from "@/lib/team-scene";

export default function DashboardPage() {
  const { state, startWorkflow, abortWorkflow, clearResults } = useWorkflowStream();
  const { status: cv, upload, log: cvLog } = useCvUpload();
  const { register } = useWorkflowState();
  const [searchDown, setSearchDown] = useState(false);
  const toast = useToast();
  const [preferences, setPreferences] = useState<Preferences>(EMPTY_PREFERENCES);
  const [percent, setPercent] = useState(60);
  const [step, setStep] = useState(0);
  const [restored, setRestored] = useState(false);
  const cvWas = useRef(cv.type);

  // Restored after mount so server and client render agree
  useEffect(() => {
    try {
      const stored = JSON.parse(sessionStorage.getItem("ah_preferences") ?? "null");
      // Browser-only value: reading it during render would break hydration
      /* eslint-disable react-hooks/set-state-in-effect */
      if (stored) {
        setPreferences(readPreferences({ ...stored.preferences }));
        if (stored.percent >= 0 && stored.percent <= 100) setPercent(stored.percent);
      }
    } catch {
      /* ignore */
    }
    setRestored(true);
    /* eslint-enable react-hooks/set-state-in-effect */
  }, []);

  // Saved as typed, so a visit to My Jobs does not empty the form
  useEffect(() => {
    if (!restored) return;
    try {
      sessionStorage.setItem("ah_preferences", JSON.stringify({ preferences, percent }));
    } catch {
      /* ignore */
    }
  }, [restored, preferences, percent]);

  useEffect(() => {
    if (cvWas.current === "processing" && cv.type === "success") {
      if (cv.warning) toast("The new CV could not be used.", true);
      else toast("CV ready.");
    }
    cvWas.current = cv.type;
  }, [cv, toast]);

  function launch() {
    startWorkflow(buildCriteria(preferences), percent / 100);
    document.getElementById("workspace")?.scrollIntoView();
  }

  const view =
    state.isStreaming || state.error ? "searching" : state.finalResult ? "results" : "wizard";
  const ran = useRef(false);

  // Announce and scroll only for a run made here, never for a restored one
  useEffect(() => {
    if (state.isStreaming) {
      ran.current = true;
      return;
    }
    if (!ran.current) return;
    if (state.finalResult) toast("Your results are ready.");
    else if (state.error) toast("The search stopped.", true);
    else return;
    ran.current = false;
    document.getElementById("workspace")?.scrollIntoView();
  }, [state.isStreaming, state.finalResult, state.error, toast]);

  function stop() {
    ran.current = false;
    abortWorkflow();
    toast("Search stopped. Your settings are kept.");
  }

  function change() {
    clearResults();
    setStep(1);
  }

  function back() {
    clearResults();
    setStep(2);
  }

  const scene = teamScene({ view, step, cv, percent, state });
  const wizardProps = {
    cv,
    cvLog,
    upload,
    step,
    onStep: setStep,
    preferences,
    onPreferences: setPreferences,
    percent,
    onPercent: setPercent,
    onLaunch: launch,
  };

  useEffect(() => {
    register({ isStreaming: state.isStreaming, abort: abortWorkflow });
  }, [state.isStreaming, abortWorkflow, register]);

  // Warn while the search service is off; the check repeats so the warning clears itself
  useEffect(() => {
    const check = () =>
      fetch("/api/search/status", { cache: "no-store" })
        .then((response) => response.json())
        .then((data) => setSearchDown(data.reachable === false))
        .catch(() => {});
    check();
    const timer = setInterval(check, 15000);
    return () => clearInterval(timer);
  }, []);

  const fullLog = useMemo(() => [...cvLog, ...state.log], [cvLog, state.log]);

  return (
    <main>
      <Hero />
      <div className={`wrap layout${view === "searching" ? " searching" : ""}`} id="workspace">
        <TeamCenter state={state} scene={scene} actions={{ stop, retry: launch, back, change }} />
        <div>
          {searchDown && (
            <div className="hint warn" role="alert">
              <span>
                <b>Job search is offline.</b> OrioSearch is not responding, so results will be very
                limited and may be unreliable.
              </span>
            </div>
          )}
          {view === "wizard" && <Wizard {...wizardProps} />}
          {view === "searching" && (
            <SearchingPanel state={state} onStop={stop} onRetry={launch} onBack={back} />
          )}
          {view === "results" && (
            <Results
              result={state.finalResult!}
              jobs={state.jobs}
              threshold={percent}
              onChange={change}
            />
          )}
        </div>
        <AgentLog log={fullLog} />
      </div>
    </main>
  );
}
