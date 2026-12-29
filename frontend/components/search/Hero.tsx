import Image from "next/image";
import { AGENTS } from "@/lib/agent-config";

export default function Hero() {
  return (
    <section className="hero">
      <div className="wrap">
        <div className="copy">
          <h1>
            Let agents do <span>the searching.</span>
          </h1>
          <p>
            Upload your CV, tell us what you’re looking for, and let your AI team find, evaluate and
            rank the best opportunities for you.
          </p>
          <ul className="benefits">
            <li>Find relevant jobs automatically.</li>
            <li>Get your CV matched against every offer.</li>
            <li>Understand why each job is worth applying for.</li>
          </ul>
        </div>
        <div className="crew-art" aria-hidden="true">
          {AGENTS.map((agent) => (
            <span key={agent.node} className="figure">
              <Image
                src={agent.image}
                alt=""
                width={Math.round(900 * agent.crop.aspect)}
                height={900}
                loading="eager"
                unoptimized
              />
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
