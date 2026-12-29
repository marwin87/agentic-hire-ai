import { NodeName } from "./workflow-types";

export interface AgentConfig {
  node: NodeName;
  label: string;
  image: string;
  role: string;
  does: string;
  figure: string; // standing figure, 555×740
  // round head crop: rendered image width, head position and width/height of the picture
  crop: { width: number; headX: number; headY: number; aspect: number };
}

export const AGENTS: AgentConfig[] = [
  {
    node: "scout",
    label: "Scout",
    image: "/images/scout_avatar.webp",
    role: "Job discovery",
    does: "Searches job boards by your preferences and reads each posting.",
    figure: "/images/team_scout.webp",
    crop: { width: 150, headX: 0.66, headY: 0.086, aspect: 0.52 },
  },
  {
    node: "validate_jobs",
    label: "Validator",
    image: "/images/cpu_avatar.webp",
    role: "Offer verification",
    does: "Checks that each offer opens and has not expired.",
    figure: "/images/team_cpu.webp",
    crop: { width: 112, headX: 0.48, headY: 0.16, aspect: 0.793 },
  },
  {
    node: "orchestrator",
    label: "Orchestrator",
    image: "/images/orch_avatar.webp",
    role: "Match scoring",
    does: "Scores every live offer against your CV and ranks them.",
    figure: "/images/team_orch.webp",
    crop: { width: 150, headX: 0.37, headY: 0.086, aspect: 0.529 },
  },
  {
    node: "tailor",
    label: "Tailor",
    image: "/images/tailor_avatar.webp",
    role: "Verdict and gaps",
    does: "Explains why a match is worth applying for and what is missing.",
    figure: "/images/team_tailor.webp",
    crop: { width: 150, headX: 0.4, headY: 0.07, aspect: 0.513 },
  },
];
