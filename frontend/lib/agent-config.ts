import { NodeName } from "./workflow-types";

export interface AgentConfig {
  node: NodeName;
  label: string;
  image: string; // full-body PNG with transparent background, path relative to /public
  working: string;
}

export const AGENTS: AgentConfig[] = [
  { node: "scout", label: "Scout", image: "/images/scout_avatar.webp", working: "Searching" },
  {
    node: "validate_jobs",
    label: "Validator",
    image: "/images/cpu_avatar.webp",
    working: "Checking",
  },
  {
    node: "orchestrator",
    label: "Orchestrator",
    image: "/images/orch_avatar.webp",
    working: "Scoring",
  },
  { node: "tailor", label: "Tailor", image: "/images/tailor_avatar.webp", working: "Writing" },
];
