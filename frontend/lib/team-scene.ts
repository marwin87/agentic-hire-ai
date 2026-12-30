import { CvStatus } from "@/hooks/useCvUpload";
import { describeProgress } from "./cv-progress";
import { lastSpeaker } from "./workflow-events";
import { NodeName, WorkflowState } from "./workflow-types";

export type TeamView = "wizard" | "searching" | "results";
export type TeamAction =
  "chooseCv" | "next" | "threshold" | "stop" | "retry" | "back" | "change" | "top";

export interface Scene {
  speaker: NodeName;
  say: string;
  actions: [label: string, action: TeamAction][];
  comments?: string[]; // take turns while the message above stays unchanged
  busy?: boolean; // the speaker is working right now
}

const WORKING: Record<NodeName, string> = {
  scout: "On it. I’m searching job boards for offers that fit your preferences.",
  validate_jobs: "I’m checking that each offer is still open. Expired ones don’t get past me.",
  orchestrator: "I’m scoring the live offers against your CV and ranking them.",
  tailor: "Nearly there. I’m writing why each match is worth it, and what’s missing.",
};

const COMMENTS: Partial<Record<NodeName, string[]>> = {
  scout: [
    "Some job boards take their time.",
    "I read the offers, not just their titles.",
    "Still looking. Good offers are worth a moment.",
    "I’m keeping an eye out for duplicates.",
  ],
  orchestrator: [
    "I’m comparing what they ask for with what you bring.",
    "A careful score beats a quick one.",
    "Still reading. The requirements matter more than the headline.",
    "Looking at what matches, and at what is missing.",
  ],
  tailor: [
    "I’m putting it in plain words.",
    "Strengths first, then the honest gaps.",
    "Still writing. I want this to be worth your time.",
    "Checking that what I say holds up against your CV.",
  ],
};

// What the agent is on right now, read from its latest log line (see backend/src/agents)
function liveSay(speaker: NodeName, { log, jobs }: WorkflowState): string {
  const messages = log.filter((line) => line.node === speaker).map((line) => line.message);
  if (speaker === "scout") {
    const search = messages.findLast((message) => message.startsWith("Searching "));
    if (search) return `I’m searching ${search.slice("Searching ".length)}.`;
  }
  const prefix = { orchestrator: "Scoring: ", tailor: "Writing insight for: " } as Partial<
    Record<NodeName, string>
  >;
  const start = prefix[speaker];
  const offers = start ? messages.filter((message) => message.startsWith(start)) : [];
  if (!start || !offers.length) return WORKING[speaker];
  const offer = offers.at(-1)!.slice(start.length).replace(" @ ", " at ");
  if (speaker === "tailor") return `Writing up ${offer}.`;
  const live = jobs.filter((job) => job.stage !== "found" && job.stage !== "expired").length;
  return `Now scoring: ${offer} (${offers.length} of ${Math.max(live, offers.length)}).`;
}

function cvScene(cv: CvStatus): Scene {
  const speaker = "scout";
  if (cv.type === "success") {
    return {
      speaker,
      say: "Got your CV. Tell me what you’re after next, and I’ll start looking.",
      actions: [["Continue", "next"]],
    };
  }
  if (cv.type === "idle" || cv.type === "error") {
    return {
      speaker,
      say: "Let’s start with your CV. I’ll use your experience and skills to find offers worth a look.",
      actions: [["Choose CV file", "chooseCv"]],
    };
  }
  const say =
    cv.type === "processing" && cv.progress
      ? describeProgress(cv.progress).say
      : "One moment, the team is getting your CV ready.";
  return { speaker, say, actions: [], busy: true };
}

/** Who speaks right now, what they say, and which of the app's actions fit the moment. */
export function teamScene({
  view,
  step,
  cv,
  percent,
  state,
}: {
  view: TeamView;
  step: number;
  cv: CvStatus;
  percent: number;
  state: WorkflowState;
}): Scene {
  if (view === "searching") {
    if (state.error) {
      return {
        speaker: state.failedNode ?? "scout",
        say: "The search stopped here. Your CV and preferences are safe, so let’s try again.",
        actions: [
          ["Try again", "retry"],
          ["Back to settings", "back"],
        ],
      };
    }
    const speaker = lastSpeaker(state) ?? "scout";
    return {
      speaker,
      say: liveSay(speaker, state),
      comments: COMMENTS[speaker],
      busy: true,
      actions: [["Stop search", "stop"]],
    };
  }

  if (view === "results") {
    const { shortlisted_jobs: matches, rejected_jobs: rest } = state.finalResult!;
    if (!matches.length) {
      return {
        speaker: "orchestrator",
        say: rest.length
          ? "Nothing reached your bar this time. Lower the threshold or broaden the job title and we’ll go again."
          : "I found nothing to score this time. Broaden the job title and we’ll go again.",
        actions: [["Change search", "change"]],
      };
    }
    const top = matches.reduce((best, job) => (job.match_score > best.match_score ? job : best));
    const count = matches.length === 1 ? "offer is" : "offers are";
    return {
      speaker: "tailor",
      say: `${matches.length} ${count} worth applying for. Start with ${top.title}: I’ve noted what you cover and what’s missing.`,
      actions: [
        ["Show the top match", "top"],
        ["Change search", "change"],
      ],
    };
  }

  if (step === 2) {
    return {
      speaker: "orchestrator",
      say: `Your settings look good. I’ll recommend offers that match your CV at ${percent}% or better. The team is ready.`,
      actions: [
        ["Sounds good, start", "next"],
        ["Change threshold", "threshold"],
      ],
    };
  }
  if (step === 1) {
    return {
      speaker: "orchestrator",
      say: "Let’s define a great opportunity. The Scout searches by these preferences; I score what it finds against your CV.",
      actions: [["Continue", "next"]],
    };
  }
  return cvScene(cv);
}

export function agentStatus(node: NodeName, speaker: NodeName, state: WorkflowState): string {
  if (state.failedNode === node) return "Error";
  if (state.active === node) return "Working";
  if (node === speaker && !state.isStreaming && !state.error) return "Talking";
  if (state.done.includes(node)) return "Completed";
  // before the first report the speaker is already on it
  if (node === speaker && state.isStreaming) return "Working";
  return state.isStreaming || state.error ? "Waiting" : "Ready";
}
