// Turns the flat activity log into one block per agent turn, with durations.
import { LogLine } from "./workflow-types";

export interface Entry {
  at: number;
  text: string;
  warning: boolean;
  detail: boolean; // belongs to the offer above it
  score?: { percent: number; passed: boolean };
}

export interface Group {
  node: LogLine["node"];
  seconds: number;
  entries: Entry[];
}

// The wording comes from the backend agents; an unknown line is shown as it is
function parse(node: LogLine["node"], { at, message }: LogLine): Entry {
  const raw = message.trim();
  const warning = /^[⚠✗]/u.test(raw);
  const match = raw.match(/(\d+)% match/);
  const passed = !raw.includes("below threshold");
  return {
    at,
    warning,
    detail:
      (node === "orchestrator" && !raw.startsWith("Scoring:")) ||
      (node === "validate_jobs" && raw.includes(" @ ")),
    score: match ? { percent: Number(match[1]), passed } : undefined,
    text: match
      ? `match, ${passed ? "above" : "below"} threshold`
      : raw.replace(/^(🔍|⚠|✓|✗|→)\s*/u, ""),
  };
}

export function groupLog(log: LogLine[]): Group[] {
  const groups: Group[] = [];
  for (const line of log) {
    let group = groups.at(-1);
    if (!group || group.node !== line.node) {
      group = { node: line.node, seconds: 0, entries: [] };
      groups.push(group);
    }
    group.entries.push(parse(line.node, line));
  }
  groups.forEach((group, index) => {
    const start = group.entries[0].at;
    const next = groups[index + 1]?.entries[0].at;
    // the clock restarts between the CV upload and a search: then use its own last line
    const end = next !== undefined && next >= start ? next : group.entries.at(-1)!.at;
    group.seconds = Math.max(end - start, 0);
  });
  return groups;
}
