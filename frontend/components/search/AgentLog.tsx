import { useEffect, useRef, useState } from "react";
import { AGENTS } from "@/lib/agent-config";
import { LogLine } from "@/lib/workflow-types";

const time = (seconds: number) =>
  `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;

// CV processing comes first: it happens before any agent starts
const SOURCES = [{ node: "cv", label: "CV" }, ...AGENTS];

const label = (node: LogLine["node"]) =>
  SOURCES.find((source) => source.node === node)?.label ?? "Search";

export default function AgentLog({ log }: { log: LogLine[] }) {
  const [filter, setFilter] = useState(-1);
  const [copied, setCopied] = useState("Copy log");
  const list = useRef<HTMLOListElement>(null);

  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [log, filter]);

  async function copy() {
    const text = log
      .map((line) => `${time(line.at)}  ${label(line.node)}  ${line.message}`)
      .join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied ✓");
    } catch {
      setCopied("Copy blocked");
    }
    setTimeout(() => setCopied("Copy log"), 1500);
  }

  const shown = filter < 0 ? log : log.filter((line) => line.node === SOURCES[filter].node);

  return (
    <details className="card log">
      <summary>Activity log</summary>
      <div className="tools" role="group" aria-label="Filter log">
        <button type="button" aria-pressed={filter < 0} onClick={() => setFilter(-1)}>
          All
        </button>
        {SOURCES.map((source, index) => (
          <button
            key={source.node}
            type="button"
            data-agent={index > 0 ? index - 1 : undefined}
            aria-pressed={filter === index}
            onClick={() => setFilter(index)}
          >
            {source.label}
          </button>
        ))}
        <button type="button" className="copy" onClick={copy}>
          {copied}
        </button>
      </div>
      <ol ref={list}>
        {log.length === 0 && <li className="empty">Nothing yet. Upload a CV or start a search.</li>}
        {shown.map((line, index) => {
          const agentIndex = AGENTS.findIndex((agent) => agent.node === line.node);
          return (
            <li key={index} data-agent={agentIndex < 0 ? undefined : agentIndex}>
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
