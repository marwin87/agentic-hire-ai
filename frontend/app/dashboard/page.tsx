"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import AgentLog from "@/components/mission/AgentLog";
import Briefing from "@/components/mission/Briefing";
import CrewStage from "@/components/mission/CrewStage";
import JobBoard from "@/components/mission/JobBoard";
import MissionReport from "@/components/mission/MissionReport";
import Sky from "@/components/mission/Sky";
import "@/components/mission/mission.css";
import { useWorkflowState } from "@/context/workflow-state";
import { useCvUpload } from "@/hooks/useCvUpload";
import { useWorkflowStream } from "@/hooks/useWorkflowStream";
import { AGENTS } from "@/lib/agent-config";

export default function DashboardPage() {
  const { state, startWorkflow, abortWorkflow, clearResults } = useWorkflowStream();
  const { status: cv, upload, log: cvLog } = useCvUpload();
  const { register } = useWorkflowState();
  const [criteria, setCriteria] = useState("");
  const [percent, setPercent] = useState(60);
  const [hail, setHail] = useState(false);
  const [searchDown, setSearchDown] = useState(false);
  const report = useRef<HTMLElement>(null);
  const ran = useRef(false);
  const cvWas = useRef(cv.type);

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

  // Last orders, restored after mount so server and client render agree
  useEffect(() => {
    try {
      // Browser-only value: reading it during render would break hydration
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setCriteria(sessionStorage.getItem("ah_last_criteria") ?? "");
      const stored = parseFloat(sessionStorage.getItem("ah_last_threshold") ?? "");
      if (stored >= 0 && stored <= 1) setPercent(Math.round(stored * 100));
    } catch {
      /* ignore */
    }
  }, []);

  // The crew reacts when a freshly uploaded CV is ready
  useEffect(() => {
    const before = cvWas.current;
    cvWas.current = cv.type;
    if (cv.type !== "success" || before !== "processing") return;
    setHail(true);
    const timer = setTimeout(() => setHail(false), 1500);
    return () => clearTimeout(timer);
  }, [cv.type]);

  // Scroll to the report only when a run made here finishes, not on restore
  useEffect(() => {
    if (state.isStreaming) ran.current = true;
    if (state.finalResult && ran.current) {
      ran.current = false;
      report.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [state.isStreaming, state.finalResult]);

  function launch() {
    const orders = criteria.trim();
    try {
      sessionStorage.setItem("ah_last_criteria", orders);
      sessionStorage.setItem("ah_last_threshold", String(percent / 100));
    } catch {
      /* ignore */
    }
    startWorkflow(orders, percent / 100);
  }

  const fullLog = useMemo(() => [...cvLog, ...state.log], [cvLog, state.log]);
  const last = (cv.type === "processing" ? cvLog : state.log).at(-1);
  const speaker = AGENTS.find((agent) => agent.node === last?.node)?.label;
  const readingCv = cv.type === "processing";
  const tag = state.error
    ? "Alert"
    : readingCv
      ? "Reading CV"
      : state.finalResult
        ? "Complete"
        : state.round
          ? `Round ${state.round.run}/${state.round.max}`
          : "Ready";

  return (
    <div className="mc">
      <Sky focus={AGENTS.findIndex((agent) => agent.node === state.active)} />
      {searchDown && (
        <p className="warning" role="alert">
          <b>⚠ Job search is offline.</b> OrioSearch is not responding, so results will be very
          limited and may be unreliable. Start it and this message will disappear.
        </p>
      )}
      <h1>
        Let agents do <b>the searching.</b>
      </h1>
      <Briefing
        cv={cv}
        upload={upload}
        criteria={criteria}
        onCriteria={setCriteria}
        percent={percent}
        onPercent={setPercent}
        running={state.isStreaming}
        canClear={state.log.length > 0 || state.finalResult !== null}
        finished={state.finalResult !== null}
        error={state.error}
        onLaunch={launch}
        onStop={abortWorkflow}
        onClear={clearResults}
      />
      <p className="now glass" role="status">
        <b>{tag}</b>
        {state.error ??
          (last
            ? speaker
              ? `${speaker}: ${last.message}`
              : last.message
            : "Your team is ready when you are.")}
      </p>
      <CrewStage active={state.active} done={state.done} log={state.log} hail={hail} />
      <JobBoard jobs={state.jobs} />
      {state.finalResult && (
        <MissionReport ref={report} result={state.finalResult} jobs={state.jobs} />
      )}
      <AgentLog log={fullLog} />
    </div>
  );
}
