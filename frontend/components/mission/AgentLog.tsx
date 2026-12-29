import { useEffect, useRef, useState } from "react";
import { AGENTS } from "@/lib/agent-config";
import { LogLine } from "@/lib/workflow-types";

const time = (at: number) =>
  `${String(Math.floor(at / 60)).padStart(2, "0")}:${String(at % 60).padStart(2, "0")}`;

// CV processing comes first: it happens before any agent starts
const SOURCES = [{ node: "cv", label: "CV" }, ...AGENTS];

const label = (node: LogLine["node"]) => SOURCES.find((s) => s.node === node)?.label ?? "Search";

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

  const shown = filter < 0 ? log : log.filter((l) => l.node === SOURCES[filter].node);

  return (
    <details className="glass log" open>
      <summary>Activity log</summary>
      <div className="tools" role="group" aria-label="Filter log">
        <button type="button" aria-pressed={filter < 0} onClick={() => setFilter(-1)}>
          All
        </button>
        {SOURCES.map((source, i) => (
          <button
            key={source.node}
            type="button"
            data-a={i > 0 ? i - 1 : undefined}
            aria-pressed={filter === i}
            onClick={() => setFilter(i)}
          >
            {source.label}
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
