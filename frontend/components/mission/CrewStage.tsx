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
    {[30, 54, 78, 102].map((x, i) => (
      <rect key={x} className={`rise d${i}`} x={x} y="4" width="14" height="46" rx="3" />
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
      {Array.from({ length: 14 }, (_, i) => (
        <i
          key={i}
          className="spark"
          style={{
            left: `${((i * 89) % 260) - 130}px`,
            animationDuration: `${2.2 + (i % 5) * 0.45}s`,
            animationDelay: `-${((i * 53) % 300) / 100}s`,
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
    const next = AGENTS.findIndex((a) => a.node === active);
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
  const focus = AGENTS.findIndex((a) => a.node === active);

  return (
    <section
      className={`stage${focus >= 0 ? " busy" : ""}${hail ? " hear" : ""}`}
      aria-label="Agents"
    >
      <div
        className={`beam${focus >= 0 ? " on" : ""}`}
        data-a={Math.max(focus, 0)}
        style={{ "--i": Math.max(focus, 0) } as CSSProperties}
        aria-hidden="true"
      />
      {AGENTS.map((agent, i) => {
        const working = agent.node === active;
        const finished = done.includes(agent.node);
        const lines = log.filter((l) => l.node === agent.node).slice(-3);
        const live = wire !== null && i >= wire[0] && i < wire[1];
        return (
          <div
            key={agent.node}
            data-a={i}
            className={`agent${working ? " working" : finished ? " done" : ""}`}
          >
            <Effects />
            <div className="disc" />
            {i < AGENTS.length - 1 && (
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
              {INSTRUMENTS[i]}
              <div>
                {lines.map((line, n) => (
                  <p key={`${line.at}-${n}-${line.message}`}>{line.message}</p>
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
