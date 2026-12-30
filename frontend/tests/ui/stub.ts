import { Page } from "@playwright/test";
import { signIn } from "./session";

declare global {
  interface Window {
    emit: (node: string, status: string, data?: object) => void;
    finish: () => void;
    sent: { criteria: string; score_threshold: number };
    cv: object;
  }
}

/** Signed-in dashboard with every backend call stubbed; the test drives the stream. */
export async function openDashboard(page: Page, baseURL: string): Promise<void> {
  await signIn(page, baseURL);
  await page.addInitScript(() => {
    const realFetch = window.fetch.bind(window);
    const encoder = new TextEncoder();
    let stream: ReadableStreamDefaultController<Uint8Array>;
    window.cv = { has_cv: true, ingestion_status: "completed", filename: "cv.pdf", log: [] };

    window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input instanceof Request ? input.url : input);
      if (url.includes("/api/workflow/stream")) {
        window.sent = JSON.parse(String(init?.body));
        const body = new ReadableStream<Uint8Array>({
          start(controller) {
            stream = controller;
          },
        });
        init?.signal?.addEventListener("abort", () =>
          stream.error(new DOMException("Aborted", "AbortError")),
        );
        return new Response(body);
      }
      if (url.includes("/api/cv/status")) return Response.json(window.cv);
      if (url.includes("/api/llm/status"))
        return Response.json({ provider: "ollama", ready: true, external: false, models: {} });
      return realFetch(input, init);
    };
    window.emit = (node, status, data = {}) =>
      stream.enqueue(encoder.encode(`data: ${JSON.stringify({ node, status, data })}\n\n`));
    window.finish = () => stream.close();
  });
  await page.goto("/dashboard");
}

export async function startSearch(page: Page): Promise<void> {
  await page.getByRole("button", { name: /continue to preferences/i }).click();
  await page.getByLabel("Job title").fill("Python Developer");
  await page.getByRole("button", { name: /continue to search settings/i }).click();
  await page.getByRole("button", { name: "Find my next job" }).click();
}
