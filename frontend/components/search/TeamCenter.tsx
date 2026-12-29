import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { AGENTS } from "@/lib/agent-config";
import { agentStatus, Scene, TeamAction } from "@/lib/team-scene";
import { NodeName, WorkflowState } from "@/lib/workflow-types";

const find = <Element extends HTMLElement>(selector: string) =>
  document.querySelector<Element>(`#workspace ${selector}`);

// Bring the slider into the middle and flash the choices, so the click is visibly answered
function showThreshold() {
  const range = find<HTMLInputElement>("input[type=range]");
  if (!range) return;
  range.scrollIntoView({ behavior: "smooth", block: "center" });
  range.focus({ preventScroll: true });
  const flash = "0 0 0 4px var(--accent)";
  for (const part of [find(".levels"), range.parentElement]) {
    part?.animate(
      [
        { boxShadow: "0 0 0 0 transparent" },
        { boxShadow: flash, offset: 0.25 },
        { boxShadow: flash, offset: 0.7 },
        { boxShadow: "0 0 0 0 transparent" },
      ],
      1600,
    );
  }
}

/** The four agents, the one message among them, and what the team has finished. */
export default function TeamCenter({
  state,
  scene,
  actions,
}: {
  state: WorkflowState;
  scene: Scene;
  actions: Record<"stop" | "retry" | "back" | "change", () => void>;
}) {
  const [chosen, setChosen] = useState<NodeName | null>(null);
  const shown = AGENTS.find((agent) => agent.node === (chosen ?? scene.speaker))!;
  const pointed = AGENTS.indexOf(shown);
  const say = chosen
    ? `${shown.does} Right now: ${agentStatus(chosen, scene.speaker, state).toLowerCase()}.`
    : scene.say;

  // the handoff: a dot travels from whoever spoke to whoever speaks now
  const dot = useRef<HTMLSpanElement>(null);
  const spoke = useRef(scene.speaker);
  useEffect(() => {
    const from = AGENTS.findIndex((agent) => agent.node === spoke.current);
    const to = AGENTS.findIndex((agent) => agent.node === scene.speaker);
    spoke.current = scene.speaker;
    if (from === to || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const at = (index: number) => ({ left: `${index * 25 + 12.5}%`, opacity: 1 });
    dot.current?.animate([at(from), at(to)], { duration: 550, easing: "ease-in-out" });
  }, [scene.speaker]);

  // a long run fills the list: keep the newest entry in view
  const activity = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (activity.current) activity.current.scrollTop = activity.current.scrollHeight;
  }, [state.history.length]);

  const local: Partial<Record<TeamAction, () => void>> = {
    chooseCv: () => find<HTMLInputElement>("input[type=file]")?.click(),
    next: () => find<HTMLFormElement>("form")?.requestSubmit(),
    threshold: showThreshold,
    top: () => find(".job")?.scrollIntoView({ behavior: "smooth", block: "center" }),
  };

  return (
    <section className="center" aria-labelledby="team-title">
      <h2 id="team-title">Meet your AI team</h2>
      <div className="crew">
        <ul>
          {AGENTS.map((agent) => {
            const status = agentStatus(agent.node, scene.speaker, state);
            return (
              <li
                key={agent.node}
                aria-label={agent.label}
                data-agent={agent.label}
                data-state={status}
                className={agent.node === scene.speaker ? "speaks" : undefined}
              >
                <button
                  type="button"
                  aria-pressed={chosen === agent.node}
                  onClick={() => setChosen(chosen === agent.node ? null : agent.node)}
                >
                  <span className="figure">
                    <Image src={agent.figure} alt="" width={555} height={740} unoptimized />
                  </span>
                  <span className="who">
                    <b>{agent.label}</b>
                    <span>{agent.role}</span>
                    <em>{status}</em>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        <span className="handoff" ref={dot} aria-hidden="true" />
      </div>
      <div className="says-team" style={{ "--speaker": pointed } as React.CSSProperties}>
        <span className="portrait" data-agent={shown.label} aria-hidden="true">
          <Image src={shown.figure} alt="" width={555} height={740} unoptimized />
        </span>
        <div>
          <b>{chosen ? `About ${shown.label}` : shown.label}</b>
          <p key={say} aria-live="polite">
            {say}
          </p>
          <div className="acts">
            {chosen ? (
              <button type="button" className="act" onClick={() => setChosen(null)}>
                Back to the team update
              </button>
            ) : (
              scene.actions.map(([label, action]) => (
                <button
                  key={label}
                  type="button"
                  className="act"
                  onClick={local[action] ?? actions[action as keyof typeof actions]}
                >
                  {label}
                </button>
              ))
            )}
          </div>
        </div>
      </div>
      <div className="activity" ref={activity}>
        <h3 id="activity-title">Team activity</h3>
        {state.history.length ? (
          <ul aria-labelledby="activity-title">
            {state.history.map((line, index) => (
              <li key={index}>{line}</li>
            ))}
          </ul>
        ) : (
          <p>Finished work will show up here.</p>
        )}
      </div>
    </section>
  );
}
