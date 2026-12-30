"use client";

import { useLlmStatus } from "@/context/llm-status";

const ROLES: Record<string, string> = {
  scout: "Scout (search query)",
  orchestrator: "Matchmaker (scoring)",
  tailor: "Tailor (advice)",
  vision: "CV reading",
  embeddings: "CV search (embeddings)",
};

const PROVIDERS: Record<string, string> = {
  ollama: "Ollama (local)",
  openrouter: "OpenRouter (cloud)",
};

export default function AboutPage() {
  const status = useLlmStatus();

  return (
    <main className="wrap">
      <div className="card about">
        <h1>About Agentic Hire AI</h1>
        <p>
          A team of AI agents searches Polish job portals, scores each offer against your CV and
          explains which ones are worth applying to.
        </p>
        {status ? (
          <>
            <p>
              Models run on <b>{PROVIDERS[status.provider] ?? status.provider}</b>.
            </p>
            {status.provider === "ollama" && (
              <p>
                Ollama connection: <b>{status.ready ? "Connected" : "Not ready"}</b>
              </p>
            )}
            {status.external && <p>Your CV and search preferences are sent to external models.</p>}
            {status.provider === "ollama" && !status.external && (
              <p>Your CV is processed on the machine that runs Ollama.</p>
            )}
            <table>
              <thead>
                <tr>
                  <th scope="col">Used for</th>
                  <th scope="col">Model</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(status.models).map(([role, model]) => (
                  <tr key={role}>
                    <th scope="row">{ROLES[role] ?? role}</th>
                    <td>{model}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        ) : (
          <p className="muted">Checking the model configuration…</p>
        )}
      </div>
    </main>
  );
}
