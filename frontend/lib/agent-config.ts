import { NodeName } from "./workflow-types";

export interface AgentConfig {
  node: NodeName;
  label: string;
  image: string;
  working: string;
  does: string;
  // round head crop: rendered image width, head position and width/height of the picture
  crop: { width: number; headX: number; headY: number; aspect: number };
}

export const AGENTS: AgentConfig[] = [
  {
    node: "scout",
    label: "Scout",
    image: "/images/scout_avatar.webp",
    working: "Searching",
    does: "Finds relevant job offers.",
    crop: { width: 150, headX: 0.66, headY: 0.086, aspect: 0.52 },
  },
  {
    node: "validate_jobs",
    label: "Validator",
    image: "/images/cpu_avatar.webp",
    working: "Checking",
    does: "Checks each offer is live and not expired.",
    crop: { width: 112, headX: 0.48, headY: 0.16, aspect: 0.793 },
  },
  {
    node: "orchestrator",
    label: "Orchestrator",
    image: "/images/orch_avatar.webp",
    working: "Scoring",
    does: "Scores and ranks offers against your CV.",
    crop: { width: 150, headX: 0.37, headY: 0.086, aspect: 0.529 },
  },
  {
    node: "tailor",
    label: "Tailor",
    image: "/images/tailor_avatar.webp",
    working: "Writing",
    does: "Explains why each match is worth applying for.",
    crop: { width: 150, headX: 0.4, headY: 0.07, aspect: 0.513 },
  },
];
