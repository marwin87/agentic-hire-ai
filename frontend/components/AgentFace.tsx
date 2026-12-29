import Image from "next/image";
import { AgentConfig } from "@/lib/agent-config";

export default function AgentFace({ agent }: { agent: AgentConfig }) {
  const { width, headX, headY, aspect } = agent.crop;
  return (
    <span className="face" aria-hidden="true">
      <Image
        src={agent.image}
        alt=""
        loading="eager"
        width={width}
        height={Math.round(width / aspect)}
        style={{ left: 24 - headX * width, top: 24 - (headY * width) / aspect }}
        unoptimized // already sized WebP: resizing on request stalls in the container
      />
    </span>
  );
}
