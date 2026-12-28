import { useEffect, useRef, useState } from "react";
import { AGENTS } from "@/lib/agent-config";
import { LogLine } from "@/lib/workflow-types";

const time = (at: number) =>
  `${String(Math.floor(at / 60)).padStart(2, "0")}:${String(at % 60).padStart(2, "0")}`;

const label = (node: LogLine["node"]) => AGENTS.find((a) => a.node === node)?.label ?? "Mission";

export default function AgentLog({ log }: { log: LogLine[] }) {
  const [filter, setFilter] = useState(-1);
  const [copied, setCopied] = useState("Copy log");
  const list = useRef<HTMLOListElement>(null);

  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [log, filter]);

  async function copy() {
    const text = log.map((l) => `${time(l.at)}  ${label(l.node)}  ${l.message}`).join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied ✓");
    } catch {
      setCopied("Copy blocked");
    }
    setTimeout(() => setCopied("Copy log"), 1500);
  }

  const shown = filter < 0 ? log : log.filter((l) => l.node === AGENTS[filter].node);

  return (
    <details className="glass log" open>
      <summary>Raw agent log</summary>
      <div className="tools" role="group" aria-label="Filter log">
        <button type="button" aria-pressed={filter < 0} onClick={() => setFilter(-1)}>
          All
        </button>
        {AGENTS.map((agent, i) => (
          <button
            key={agent.node}
            type="button"
            data-a={i}
            aria-pressed={filter === i}
            onClick={() => setFilter(i)}
          >
            {agent.label}
          </button>
        ))}
        <button type="button" className="copy" onClick={copy}>
          {copied}
        </button>
      </div>
      <ol ref={list}>
        {shown.map((line, i) => {
          const a = AGENTS.findIndex((agent) => agent.node === line.node);
          return (
            <li key={i} data-a={a < 0 ? undefined : a}>
              <time>{time(line.at)}</time>
              <b>{label(line.node)}</b>
              <span>{line.message}</span>
            </li>
          );
        })}
      </ol>
    </details>
  );
}
