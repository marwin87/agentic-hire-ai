import Image from "next/image";
import { CSSProperties, useEffect, useRef, useState } from "react";
import { AGENTS } from "@/lib/agent-config";
import { LogLine, NodeName } from "@/lib/workflow-types";

const INSTRUMENTS = [
  // radar
  <svg key="0" viewBox="0 0 160 52">
    <circle cx="80" cy="26" r="24" fill="none" />
    <circle cx="80" cy="26" r="12" fill="none" opacity=".5" />
    <path className="sweep" d="M80 26L102 16" strokeWidth="3" />
    <circle className="blip" cx="68" cy="18" r="3" />
    <circle className="blip d2" cx="93" cy="38" r="3" />
  </svg>,
  // checklist
  <svg key="1" viewBox="0 0 160 52" strokeWidth="3" fill="none">
    <path d="M24 10h80M24 26h80M24 42h80" opacity=".3" />
    <path className="draw" pathLength="100" d="M120 8l6 6 12-12" />
    <path className="draw d1" pathLength="100" d="M120 24l6 6 12-12" />
    <path className="draw d2" pathLength="100" d="M120 40l6 6 12-12" />
  </svg>,
  // score bars
  <svg key="2" viewBox="0 0 160 52" stroke="none">
    {[30, 54, 78, 102].map((barX, index) => (
      <rect key={barX} className={`rise d${index}`} x={barX} y="4" width="14" height="46" rx="3" />
    ))}
  </svg>,
  // writing
  <svg key="3" viewBox="0 0 160 52" strokeWidth="4" fill="none">
    <path className="draw" pathLength="100" d="M20 12h116" />
    <path className="draw d1" pathLength="100" d="M20 26h92" />
    <path className="draw d2" pathLength="100" d="M20 40h108" />
  </svg>,
];

function Effects() {
  return (
    <div className="fx" aria-hidden="true">
      <i className="wave" />
      <i className="wave" />
      <i className="wave" />
      <i className="arc" />
      <i className="arc in" />
      {Array.from({ length: 14 }, (_, index) => (
        <i
          key={index}
          className="spark"
          style={{
            left: `${((index * 89) % 260) - 130}px`,
            animationDuration: `${2.2 + (index % 5) * 0.45}s`,
            animationDelay: `-${((index * 53) % 300) / 100}s`,
          }}
        />
      ))}
    </div>
  );
}

// Which wire to light: the one between the previous speaker and the new one
function useHandover(active: NodeName | null): [number, number] | null {
  const previous = useRef<number>(-1);
  const [wire, setWire] = useState<[number, number] | null>(null);

  useEffect(() => {
    const next = AGENTS.findIndex((agent) => agent.node === active);
    if (next < 0) return;
    const from = previous.current;
    previous.current = next;
    if (from < 0 || from === next) return;
    setWire([Math.min(from, next), Math.max(from, next)]);
    const timer = setTimeout(() => setWire(null), 1600);
    return () => clearTimeout(timer);
  }, [active]);

  return wire;
}

export default function CrewStage({
  active,
  done,
  log,
  hail,
}: {
  active: NodeName | null;
  done: NodeName[];
  log: LogLine[];
  hail: boolean;
}) {
  const wire = useHandover(active);
  const focus = AGENTS.findIndex((agent) => agent.node === active);

  return (
    <section
      className={`stage${focus >= 0 ? " busy" : ""}${hail ? " hear" : ""}`}
      aria-label="Agents"
    >
      <div
        className={`beam${focus >= 0 ? " on" : ""}`}
        data-agent={Math.max(focus, 0)}
        style={{ "--focus-index": Math.max(focus, 0) } as CSSProperties}
        aria-hidden="true"
      />
      {AGENTS.map((agent, index) => {
        const working = agent.node === active;
        const finished = done.includes(agent.node);
        const lines = log.filter((line) => line.node === agent.node).slice(-3);
        const live = wire !== null && index >= wire[0] && index < wire[1];
        return (
          <div
            key={agent.node}
            data-agent={index}
            className={`agent${working ? " working" : finished ? " done" : ""}`}
          >
            <Effects />
            <div className="disc" />
            {index < AGENTS.length - 1 && (
              <span className={`wire${live ? " live" : ""}`} aria-hidden="true" />
            )}
            <Image
              className="figure"
              src={agent.image}
              alt={agent.label}
              width={864}
              height={1152}
              loading="eager"
              unoptimized // already sized WebP: resizing on request stalls in the container
            />
            <div className="holo" aria-hidden={!working}>
              {INSTRUMENTS[index]}
              <div>
                {lines.map((line, lineIndex) => (
                  <p key={`${line.at}-${lineIndex}-${line.message}`}>{line.message}</p>
                ))}
              </div>
            </div>
            <div className="plate">
              <h3>{agent.label}</h3>
              <span>{working ? agent.working : finished ? "Done" : "Waiting"}</span>
            </div>
          </div>
        );
      })}
    </section>
  );
}
