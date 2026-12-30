import { useEffect, useRef, useState } from "react";
import { AGENTS } from "@/lib/agent-config";
import { formatElapsed } from "@/lib/cv-progress";
import { Group, groupLog } from "@/lib/log-groups";
import { LogLine } from "@/lib/workflow-types";

const time = (seconds: number) =>
  `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;

// CV processing comes first: it happens before any agent starts
const SOURCES = [{ node: "cv", label: "CV" }, ...AGENTS];

const label = (node: LogLine["node"]) =>
  SOURCES.find((source) => source.node === node)?.label ?? "Search";

const count = (amount: number, word: string) => `${amount} ${word}${amount === 1 ? "" : "s"}`;

function chip({ node, entries }: Group): string | null {
  if (node === "orchestrator") {
    const scored = entries.filter((entry) => entry.score).length;
    return scored ? `${scored} scored` : null;
  }
  if (node === "tailor") {
    const written = entries.filter((entry) => entry.text.startsWith("Writing")).length;
    return written ? count(written, "verdict") : null;
  }
  return null;
}

export default function AgentLog({ log }: { log: LogLine[] }) {
  const [filter, setFilter] = useState("all");
  const [closed, setClosed] = useState<number[]>([]);
  const [copied, setCopied] = useState("Copy log");
  const list = useRef<HTMLDivElement>(null);
  const atBottom = useRef(true);

  // follow new lines, unless the reader has scrolled up
  useEffect(() => {
    if (list.current && atBottom.current) list.current.scrollTop = list.current.scrollHeight;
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

  const groups = groupLog(log);
  const warnings = groups.flatMap((group) => group.entries).filter((entry) => entry.warning).length;
  // time spent per search agent; reading the CV is not part of the search
  const spent = AGENTS.map((agent) => ({
    ...agent,
    seconds: groups
      .filter((group) => group.node === agent.node)
      .reduce((sum, group) => sum + group.seconds, 0),
  })).filter((agent) => groups.some((group) => group.node === agent.node));
  const total = spent.reduce((sum, agent) => sum + agent.seconds, 0);
  const last = groups.at(-1);
  const shown = groups
    .map((group, index) => ({ ...group, index }))
    .filter((group) => filter === "all" || filter === "warnings" || group.node === filter)
    .map((group) => ({
      ...group,
      lines: group.entries.filter((entry) => filter !== "warnings" || entry.warning),
    }))
    .filter((group) => group.lines.length);
  const allClosed = shown.length > 0 && shown.every((group) => closed.includes(group.index));
  const sources = SOURCES.filter((source) => groups.some((group) => group.node === source.node));

  const toggle = (value: string, name: string) => (
    <button
      key={value}
      type="button"
      aria-pressed={filter === value}
      onClick={() => setFilter(value)}
    >
      {name}
    </button>
  );

  return (
    <details className="card log">
      <summary>
        <span className="title">Team activity log</span>
        {warnings > 0 && <span className="chip warn">{count(warnings, "warning")}</span>}
        {last && (
          <span className="sum">
            <span className="last">last: {last.entries.at(-1)!.text}</span>
            {total > 0 && <span>· total {formatElapsed(total)}</span>}
          </span>
        )}
      </summary>

      {total > 0 && (
        <>
          <div className="timeline" aria-hidden="true">
            {spent.map((agent) => (
              <i key={agent.node} data-node={agent.node} style={{ flexGrow: agent.seconds }} />
            ))}
          </div>
          <ul className="legend" aria-label="Time per agent">
            {spent.map((agent) => (
              <li key={agent.node} data-node={agent.node}>
                {agent.label} {formatElapsed(agent.seconds)}
              </li>
            ))}
          </ul>
        </>
      )}

      <div className="tools" role="group" aria-label="Filter log">
        {toggle("all", "All")}
        {sources.map((source) => toggle(source.node, source.label))}
        {warnings > 0 && toggle("warnings", "⚠ Warnings")}
        <button
          type="button"
          className="end"
          onClick={() => setClosed(allClosed ? [] : groups.map((_, index) => index))}
        >
          {allClosed ? "Expand all" : "Collapse all"}
        </button>
        <button type="button" onClick={copy}>
          {copied}
        </button>
      </div>

      <div
        className="scroll"
        ref={list}
        onScroll={({ currentTarget: box }) => {
          atBottom.current = box.scrollHeight - box.scrollTop - box.clientHeight < 24;
        }}
      >
        {log.length === 0 && <p className="empty">Nothing yet. Upload a CV or start a search.</p>}
        {shown.map((group) => {
          const problems = group.entries.filter((entry) => entry.warning).length;
          const done = chip(group);
          return (
            <details
              key={group.index}
              className="turn"
              data-node={group.node}
              open={!closed.includes(group.index)}
              onToggle={(event) => {
                const open = event.currentTarget.open;
                setClosed((now) => {
                  const others = now.filter((index) => index !== group.index);
                  return open ? others : [...others, group.index];
                });
              }}
            >
              <summary>
                <b>{label(group.node)}</b>
                {problems > 0 && <span className="chip warn">{count(problems, "warning")}</span>}
                {done && <span className="chip">{done}</span>}
                <span className="dur">{formatElapsed(group.seconds)}</span>
              </summary>
              <ol>
                {group.lines.map((entry, index) => (
                  <li
                    key={index}
                    className={entry.warning ? "warn" : entry.detail ? "detail" : undefined}
                  >
                    <time>{time(entry.at)}</time>
                    <span>{entry.text}</span>
                    {entry.score && (
                      <span className={entry.score.passed ? "chip ok" : "chip"}>
                        {entry.score.percent}%
                      </span>
                    )}
                  </li>
                ))}
              </ol>
            </details>
          );
        })}
      </div>
    </details>
  );
}
