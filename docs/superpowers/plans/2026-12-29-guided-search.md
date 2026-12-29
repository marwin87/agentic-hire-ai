# Guided Search Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the Search page into a short hero, a three-step guided form with a visible AI team, a searching state and grouped results, and restyle the other pages to match.

**Architecture:** `useWorkflowStream` and `useCvUpload` stay as the only data sources; new components under `components/search/` render them. Styles come from the approved mockup, extracted once into `app/ui.css`. Preferences are joined into the existing `criteria` string.

**Tech Stack:** Next.js 16, React 19, Tailwind 4, plain CSS, Playwright. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-29-guided-search-design.md`
**Visual reference:** `assets/new_theme/mockup/variant-b.html` (untracked: keep it on disk until Task 2 is done).

## Global Constraints

- **Never commit, never switch or create branches.** Each task ends with `git add` and a proposed message.
- Conventional Commits, subject under 72 characters.
- Type annotations; descriptive names (no single letters except `_`, no `res`/`err`/`exc`).
- Backend, API, stream protocol and database do not change. No new npm dependencies.
- Only real data: no placeholders for CV extraction, saving, CV tailoring, location or salary of offers.
- Themes light and dark, **default light**.
- Copy, verbatim: "Your next job." / "Found by AI.", "Start with your CV", "Let’s start with your CV", "Drop your CV here", "Your CV has been uploaded successfully.", "What kind of opportunity are you looking for?", "Anything we should avoid?", "How selective should your AI team be?", "Find my next job", "Your AI team is ready to start working.", "Why we recommend this job". Brand "Agentic Hire AI".
- Tests use `getByRole` / `getByLabel` / `getByText`; never `waitForTimeout`.
- Commands run from `frontend/` unless said otherwise. CI runs `npx playwright test`, which includes `tests/ui/`.

## Review Focus

1. Preferences with stray spaces, a level already in the title, or "No preference" everywhere: the criteria string has no doubled words or empty commas. Test in Task 1.
2. Search fails while no agent is marked active (between two steps): the last speaker shows Error and the user can retry or go back. Test in Task 5.
3. A failed CV replacement: the old CV stays usable and the user is told. Test in Task 4.
4. An offer URL that is not http(s) (scraped input): no link is rendered. Test in Task 5.
5. "Workflow in progress" dialog from the blurred bar: it covers the window. Test in Task 5.

## File Structure

| File (under `frontend/`) | Responsibility |
|---|---|
| `lib/criteria.ts` | preferences type and the criteria string |
| `lib/agent-config.ts` | agent names, responsibilities, images, head crops |
| `app/globals.css`, `app/ui.css` | colour tokens; component styles |
| `components/Toasts.tsx`, `components/AgentFace.tsx` | toasts; round head crop |
| `components/search/Hero.tsx`, `Wizard.tsx`, `CvStep.tsx`, `PreferencesStep.tsx`, `SettingsStep.tsx`, `TeamPanel.tsx`, `SearchingPanel.tsx`, `Results.tsx` | the Search page |
| `tests/ui/`, `playwright.ui.config.ts` | browser tests with a stubbed backend |

`npm run dev` for tests uses port 3100. Next allows one dev server per directory: stop another one first (ask the user if you did not start it).

---

### Task 1: Preferences to criteria

**Files:** Create `lib/criteria.ts`, `playwright.ui.config.ts`, `tests/ui/criteria.spec.ts`.

**Interfaces — produces:** `interface Preferences { title, location, mode, level, type, salary: string; avoid: string[]; avoidMore: string }`, `EMPTY_PREFERENCES: Preferences`, `buildCriteria(preferences: Preferences): string`.

- [ ] **Step 1: Test config** — `playwright.ui.config.ts`:

```ts
import { defineConfig, devices } from "@playwright/test";

// Every backend call is stubbed: no API or database is needed
export default defineConfig({
  testDir: "tests/ui",
  use: { baseURL: "http://localhost:3100" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "npm run dev -- -p 3100",
    url: "http://localhost:3100/login",
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
```

- [ ] **Step 2: Failing test** — `tests/ui/criteria.spec.ts`:

```ts
import { test, expect } from "@playwright/test";
import { buildCriteria, EMPTY_PREFERENCES } from "../../lib/criteria";

const build = (changes: Partial<typeof EMPTY_PREFERENCES>): string =>
  buildCriteria({ ...EMPTY_PREFERENCES, ...changes });

test("title only, trimmed", () => {
  expect(build({ title: "  Python Developer " })).toBe("Python Developer");
});

test("all fields", () => {
  expect(
    build({
      title: "Python Developer",
      level: "Senior",
      location: "Warsaw",
      mode: "Remote",
      type: "B2B",
      salary: "25k PLN",
      avoid: ["No relocation"],
      avoidMore: " no gambling ",
    }),
  ).toBe(
    "Senior Python Developer, in Warsaw, remote, B2B contract, salary 25k PLN. Avoid: no relocation; no gambling.",
  );
});

test("no preference adds nothing, level is not doubled, contract reads once", () => {
  expect(build({ title: "Senior Dev", level: "Senior", mode: "No preference", type: "Contract" })).toBe(
    "Senior Dev, contract",
  );
  expect(build({ title: "Dev", level: "No preference", type: "No preference" })).toBe("Dev");
});
```

- [ ] **Step 3:** `npx playwright test -c playwright.ui.config.ts criteria` — FAIL, module not found.

- [ ] **Step 4: Implement** — `lib/criteria.ts`:

```ts
export interface Preferences {
  title: string;
  location: string;
  mode: string;
  level: string;
  type: string;
  salary: string;
  avoid: string[];
  avoidMore: string;
}

export const EMPTY_PREFERENCES: Preferences = {
  title: "",
  location: "",
  mode: "",
  level: "",
  type: "",
  salary: "",
  avoid: [],
  avoidMore: "",
};

export const NO_PREFERENCE = "No preference";

const chosen = (value: string): string => (value === NO_PREFERENCE ? "" : value);

// The backend takes one sentence, so the form's fields are joined into it
export function buildCriteria(preferences: Preferences): string {
  const title = preferences.title.trim();
  const level = chosen(preferences.level);
  const location = preferences.location.trim();
  const type = chosen(preferences.type);
  const salary = preferences.salary.trim();
  const parts = [
    level && !title.toLowerCase().startsWith(level.toLowerCase()) ? `${level} ${title}` : title,
    location && `in ${location}`,
    chosen(preferences.mode).toLowerCase(),
    type && (type === "Contract" ? "contract" : `${type} contract`),
    salary && `salary ${salary}`,
  ].filter(Boolean);
  const avoid = [...preferences.avoid, preferences.avoidMore.trim()].filter(Boolean);
  const excluded = avoid.length ? `. Avoid: ${avoid.join("; ").toLowerCase()}.` : "";
  return parts.join(", ") + excluded;
}
```

- [ ] **Step 5:** run again — 3 passed. `npm run type-check && npm run lint && npm run format`.
- [ ] **Step 6:** `git add lib/criteria.ts playwright.ui.config.ts tests/ui` — propose `feat(ui): build search criteria from structured preferences`.

---

### Task 2: Theme, styles, fonts, toasts, images

**Files:** Create `app/ui.css`, `components/Toasts.tsx`, `components/AgentFace.tsx`, `tests/ui/theme.spec.ts`; modify `app/globals.css`, `app/layout.tsx`, `context/theme.tsx`, `components/ThemeToggle.tsx`, `lib/agent-config.ts`, `public/images/*`; delete `components/mission/Sky.tsx`.

**Interfaces — produces:** CSS classes of the mockup (`card`, `btn`, `btn primary`, `big`, `link`, `hint ok|warn|bad`, `field`, `chips`, `job`, `face`, …); `ToastProvider`, `useToast(): (text: string, bad?: boolean) => void`; `AgentFace({ agent }: { agent: AgentConfig })`; `AgentConfig { node, label, image, working, does, crop: { width, headX, headY, aspect } }`.

- [ ] **Step 1: Failing test** — `tests/ui/theme.spec.ts`:

```ts
import { test, expect } from "@playwright/test";

test("light is the default and a stored cyber theme falls back to it", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("theme", "cyber"));
  await page.goto("/login");

  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});
```

(`html` has no accessible locator.) Run it: FAIL, `cyber`.

- [ ] **Step 2: Images** (from `frontend/`):

```bash
cwebp -q 80 ../assets/new_theme/background.jpeg -o public/images/background.webp
for pair in scout:scout validator:cpu orchestrator:orch tailor:tailor; do
  cwebp -q 85 -alpha_q 90 ../assets/new_theme/mockup/img/${pair%:*}.png -o public/images/${pair#*:}_avatar.webp
done
```

- [ ] **Step 3: Tokens.** In `app/globals.css` replace the three theme blocks (from `:root,` to the line before `@theme inline`) with:

```css
:root,
[data-theme="light"] {
  --color-background: #eef3f5;
  --color-surface: #ffffff;
  --color-surface-alt: #f5f8fa;
  --color-border: #dbe4e9;
  --color-border-strong: #6f8798;
  --color-foreground: #0f1c26;
  --color-muted: #4c5f6f;
  --color-muted-strong: #22333f;
  --color-accent: #0b7f96;
  --color-accent-hover: #08687c;
  --color-accent-soft: #e2f3f6;
  --color-accent-text: #07687c;
  --color-accent-contrast: #ffffff;
  --color-ring: #0b7f96;
  --color-success: #08764f;
  --color-success-soft: #e0f3ea;
  --color-warning: #8a5a05;
  --color-warning-soft: #fdf3d8;
  --color-danger: #b4183a;
  --color-danger-soft: #fcebee;
  --color-info: #07687c;
  --color-info-soft: #e2f3f6;
  --color-overlay: rgba(0, 0, 0, 0.4);
  --shadow: 0 1px 2px rgba(15, 40, 60, 0.06), 0 12px 32px -16px rgba(15, 40, 60, 0.18);
  --hero-shade: linear-gradient(90deg, #eef3f5 30%, rgba(238, 243, 245, 0.82) 48%, rgba(238, 243, 245, 0.15) 70%);
}

[data-theme="dark"] {
  --color-background: #0d141b;
  --color-surface: #141f29;
  --color-surface-alt: #101a23;
  --color-border: #263542;
  --color-border-strong: #5d7385;
  --color-foreground: #f2f7fa;
  --color-muted: #a9bac6;
  --color-muted-strong: #dbe6ec;
  --color-accent: #62d8ec;
  --color-accent-hover: #8be4f3;
  --color-accent-soft: #123641;
  --color-accent-text: #7fe3f3;
  --color-accent-contrast: #06232b;
  --color-ring: #62d8ec;
  --color-success: #5ee0a6;
  --color-success-soft: #0f3326;
  --color-warning: #f1bd5c;
  --color-warning-soft: #33270c;
  --color-danger: #ff7d8d;
  --color-danger-soft: #3a1219;
  --color-info: #7fe3f3;
  --color-info-soft: #123641;
  --color-overlay: rgba(0, 0, 0, 0.6);
  --shadow: 0 1px 2px rgba(0, 0, 0, 0.3), 0 12px 32px -16px rgba(0, 0, 0, 0.6);
  --hero-shade: linear-gradient(90deg, #0d141b 30%, rgba(13, 20, 27, 0.82) 48%, rgba(13, 20, 27, 0.2) 70%);
}
```

In `@theme inline` set `--font-sans: var(--font-grotesk);` and `--font-mono: var(--font-plex);`. In the `body` rule set `font-family: var(--font-grotesk), system-ui, sans-serif;`.

- [ ] **Step 4: Extract the mockup styles** (repo root). Element-wide resets are left out because unlayered rules would beat Tailwind utilities:

```bash
python3 - <<'EOF'
import re
html = open("assets/new_theme/mockup/variant-b.html").read()
css = html.split("<style>\n", 1)[1].split("</style>", 1)[0]
css = re.sub(r":root \{.*?\n\}\n\[data-theme=\"dark\"\] \{.*?\n\}\n", "", css, flags=re.S)
css = re.sub(r"^(\* \{|body \{|button, input, select|button, select, summary|button:disabled).*\n", "", css, flags=re.M)
css = re.sub(r"/\* mockup controls.*?(?=\.tabbar \{ display: none)", "", css, flags=re.S)
css = re.sub(r"^ *\.mock[ \{].*\n", "", css, flags=re.M)
css = css.replace("img/background.jpg", "/images/background.webp")
head = """/* Extracted from assets/new_theme/mockup/variant-b.html; names map to the theme tokens */
:root {
  --bg: var(--color-background);
  --panel: var(--color-surface);
  --panel-2: var(--color-surface-alt);
  --line: var(--color-border);
  --control: var(--color-border-strong);
  --text: var(--color-foreground);
  --muted: var(--color-muted);
  --accent: var(--color-accent);
  --accent-hover: var(--color-accent-hover);
  --accent-ink: var(--color-accent-contrast);
  --accent-soft: var(--color-accent-soft);
  --ok: var(--color-success);
  --ok-soft: var(--color-success-soft);
  --warn: var(--color-warning);
  --warn-soft: var(--color-warning-soft);
  --bad: var(--color-danger);
  --bad-soft: var(--color-danger-soft);
}
button:disabled { cursor: not-allowed; opacity: .5; }
"""
tail = """
/* the blur sits on a pseudo-element: on the bar itself it would trap the fixed dialog inside */
header.top { background: none; backdrop-filter: none; }
header.top::before { content: ""; position: absolute; inset: 0; z-index: -1; background: color-mix(in srgb, var(--bg) 85%, transparent); backdrop-filter: blur(12px); }

/* activity log */
.log { margin-top: 16px; padding: 14px 20px; }
.log summary { cursor: pointer; font-weight: 500; }
.log .tools { display: flex; flex-wrap: wrap; gap: 6px; margin: 12px 0 8px; }
.log .tools button { border: 1px solid var(--line); border-radius: 999px; padding: 3px 12px; font-size: 12.5px; }
.log .tools button[aria-pressed="true"] { border-color: var(--accent); background: var(--accent-soft); }
.log .tools .copy { margin-left: auto; }
.log ol { list-style: none; padding: 0; height: 240px; overflow: auto; font: 12.5px/1.6 var(--font-plex), monospace; }
.log li { display: grid; grid-template-columns: 48px 110px 1fr; gap: 10px; padding: 2px 4px; }
.log li span { overflow-wrap: anywhere; }
@media (max-width: 640px) { .log li { grid-template-columns: 44px 1fr; } .log li span { grid-column: 1 / -1; } }

/* offers arriving during a search */
.offers { list-style: none; padding: 0; margin-top: 10px; }
.offers li { display: flex; gap: 12px; justify-content: space-between; padding: 10px 14px; border: 1px solid var(--line); border-radius: 12px; margin-top: 8px; animation: in .25s ease-out; }
.offers li > span:first-child { min-width: 0; overflow-wrap: anywhere; }
"""
open("frontend/app/ui.css", "w").write(head + css + tail)
EOF
grep -cE '^\s*\.(card|btn|hero|steps|agent|job|says|toast|tabbar)\b' frontend/app/ui.css
```

Expected: a count of 9 or more, and no `.mock` or `img/` in the file.

- [ ] **Step 5: Layout and theme.** `app/layout.tsx`: remove `Sky` and `Geist`; add

```tsx
import { IBM_Plex_Mono, Space_Grotesk } from "next/font/google";
import "./ui.css";

const grotesk = Space_Grotesk({ variable: "--font-grotesk", subsets: ["latin", "latin-ext"] });
const plex = IBM_Plex_Mono({ variable: "--font-plex", subsets: ["latin", "latin-ext"], weight: ["500"] });
```

(import `./ui.css` after `./globals.css`), use `className={`${grotesk.variable} ${plex.variable} h-full`}`, and replace the bootstrap script body:

```js
(function() {
  try {
    var theme = localStorage.getItem("theme");
    document.documentElement.setAttribute("data-theme", theme === "dark" ? "dark" : "light");
  } catch {
    document.documentElement.setAttribute("data-theme", "light");
  }
})();
```

`context/theme.tsx`: `export type Theme = "light" | "dark";`, both `"dark"` defaults become `"light"`, `isTheme` returns `value === "light" || value === "dark"`. `components/ThemeToggle.tsx`:

```tsx
"use client";

import { useTheme } from "@/context/theme";

export default function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const next = theme === "dark" ? "light" : "dark";

  return (
    <button type="button" className="btn" onClick={() => setTheme(next)}>
      {next === "dark" ? "Dark mode" : "Light mode"}
    </button>
  );
}
```

Delete `components/mission/Sky.tsx`. In `mission.css` delete the block from `/* ===== sky =====` to (not including) `@keyframes mc-turn`, the `.mc-sky` selectors, and change the first selector `.mc,\n.mc-sky` to `.mc`. (The old dashboard looks unfinished until Task 5; it keeps working.)

- [ ] **Step 6: Agents** — `lib/agent-config.ts`:

```ts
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
```

- [ ] **Step 7: `components/AgentFace.tsx`**

```tsx
import Image from "next/image";
import { AgentConfig } from "@/lib/agent-config";

export default function AgentFace({ agent }: { agent: AgentConfig }) {
  const { width, headX, headY, aspect } = agent.crop;
  return (
    <span className="face" aria-hidden="true">
      <Image
        src={agent.image}
        alt=""
        width={width}
        height={Math.round(width / aspect)}
        style={{ left: 24 - headX * width, top: 24 - (headY * width) / aspect }}
        unoptimized // already sized WebP: resizing on request stalls in the container
      />
    </span>
  );
}
```

- [ ] **Step 8: `components/Toasts.tsx`**

```tsx
"use client";

import { createContext, ReactNode, useCallback, useContext, useRef, useState } from "react";

type Show = (text: string, bad?: boolean) => void;

const ToastContext = createContext<Show>(() => {});

export function useToast(): Show {
  return useContext(ToastContext);
}

// One message at a time, announced politely
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ text: string; bad: boolean } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const show = useCallback<Show>((text, bad = false) => {
    clearTimeout(timer.current);
    setToast({ text, bad });
    timer.current = setTimeout(() => setToast(null), 3500);
  }, []);

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className="toasts" aria-live="polite">
        {toast && <div className={`toast${toast.bad ? " bad" : ""}`}>{toast.text}</div>}
      </div>
    </ToastContext.Provider>
  );
}
```

`CrewStage.tsx` still compiles (it reads `label`, `image`, `working`).

- [ ] **Step 9:** `npx playwright test -c playwright.ui.config.ts && npm run type-check && npm run lint && npm run format` — all pass.
- [ ] **Step 10:** `git add app components context lib public/images tests/ui` — propose `feat(ui): add the new design system and drop the cyber theme`.

---

### Task 3: Navigation, login, signup, My Jobs

**Files:** Create `tests/ui/session.ts`, `tests/ui/pages.spec.ts`; modify `app/dashboard/layout.tsx`, `components/NavLinks.tsx`, `components/LogoutButton.tsx`, `app/login/page.tsx`, `app/signup/page.tsx`, `components/PasswordInput.tsx`, `app/dashboard/jobs/page.tsx`, `tests/e2e/user-data-isolation.spec.ts`.

**Interfaces — consumes:** `useToast`, mockup classes. **Produces:** `signIn(page, baseURL): Promise<void>` in `tests/ui/session.ts`.

- [ ] **Step 1: Failing tests.** `tests/ui/session.ts`:

```ts
import { Page } from "@playwright/test";

// The proxy only checks that the cookie exists; the layout reads the email from it
export async function signIn(page: Page, baseURL: string): Promise<void> {
  await page.context().addCookies([
    { name: "access_token", value: "x.eyJlbWFpbCI6InVpQHRlc3QuZGV2In0.x", url: baseURL },
  ]);
}
```

`tests/ui/pages.spec.ts`:

```ts
import { test, expect } from "@playwright/test";
import { signIn } from "./session";

for (const path of ["/login", "/signup"]) {
  test(`${path} carries the brand heading`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: "Agentic Hire AI" })).toBeVisible();
  });
}

test("removing a job confirms it", async ({ page, baseURL }) => {
  await signIn(page, baseURL!);
  let jobs = [{ id: "1", title: "Python Dev", company: "Acme", url: "https://example.com", match_score: 0.8 }];
  await page.route("**/api/jobs**", (route) => {
    if (route.request().method() === "DELETE") {
      jobs = [];
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({ json: { page: 1, page_size: 10, total_count: jobs.length, jobs } });
  });
  await page.goto("/dashboard/jobs");

  await page.getByRole("button", { name: "Remove Python Dev" }).click();

  await expect(page.getByText("Removed from My Jobs.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Go to search" })).toBeVisible();
});
```

Run: FAIL (old heading, no toast).

- [ ] **Step 2: Layout** — in `app/dashboard/layout.tsx` wrap with `ToastProvider` (import from `@/components/Toasts`) and replace the inner `div`:

```tsx
      <ToastProvider>
        <header className="top">
          <nav className="wrap" aria-label="Main">
            <span className="logo">
              Agentic Hire <b>AI</b>
            </span>
            <NavLinks className="desk" />
            <span className="spacer" />
            <ThemeToggle />
            <LogoutButton email={email} />
          </nav>
        </header>
        <ViewTransition>{children}</ViewTransition>
        <nav className="tabbar" aria-label="Main, mobile">
          <NavLinks />
        </nav>
      </ToastProvider>
```

`NavLinks.tsx`: take `{ className = "" }: { className?: string }`; replace `linkClass` usage by

```tsx
      <button
        type="button"
        onClick={() => navigate("/dashboard")}
        className={`tab ${className}`}
        aria-current={pathname === "/dashboard" ? "page" : undefined}
      >
        Search
      </button>
```

and the same for `/dashboard/jobs` "My Jobs"; delete `linkClass`; "Stop & leave" uses `text-background` instead of `text-white`. The dialog's outer div gets `z-50` already and, with the blur on the pseudo-element, covers the window.

`LogoutButton.tsx`: `className="btn"`, label `{loading ? "Signing out…" : "Sign out"}` with `title={email}`. In `tests/e2e/*` any "Sign Out (…)" lookup becomes `name: /sign out/i`.

- [ ] **Step 3: Login and signup.** In both: outer `<div className="min-h-screen flex items-center justify-center px-4 py-8">`, card `<div className="card w-full max-w-md p-10">`, heading

```tsx
        <h1 className="text-3xl font-bold text-center uppercase mb-2">
          Agentic Hire <span className="text-accent">AI</span>
        </h1>
```

submit button `className="btn primary w-full"`; inputs add `bg-surface-alt` (also in `PasswordInput.tsx`). In `tests/e2e/user-data-isolation.spec.ts` use `name: /agentic hire ai/i`.

- [ ] **Step 4: My Jobs.** In `app/dashboard/jobs/page.tsx` keep all state and functions. Add `const toast = useToast();`, call `toast("Removed from My Jobs.")` in `deleteJob` after a successful response and `toast("Could not remove the job.", true)` in both failure branches; call `toast("My Jobs cleared.")` after a successful clear. Replace the outer div and the list:

- outer: `<div className="wrap history">`;
- title block: `<h2>My Jobs</h2><p className="lead">Every offer your AI team has found, newest first.</p>`;
- "Clear all" / "Cancel" buttons: `className="btn"`; "Yes, clear all": `className="btn primary"`;
- loading: two skeletons `<div className="skeleton"><i /><i /><i /></div>` with `<span className="sr-only" role="status">Loading…</span>`;
- empty state:

```tsx
        <div className="card step">
          <h2>No jobs yet</h2>
          <p className="lead">Run your first search and every offer lands here.</p>
          <Link href="/dashboard" className="btn primary">
            Go to search
          </Link>
        </div>
```

- each job:

```tsx
              <article key={job.id} className="card job">
                <div>
                  <h4>{job.title}</h4>
                  <span className="muted">{job.company}</span>
                </div>
                <div className="score">
                  {job.match_score === null ? "—" : `${Math.round(job.match_score * 100)}%`}
                </div>
                <a className="btn" href={job.url} target="_blank" rel="noopener noreferrer">
                  Open ↗
                </a>
                <button
                  type="button"
                  className="btn"
                  aria-label={`Remove ${job.title}`}
                  disabled={deletingId === job.id}
                  onClick={() => deleteJob(job.id)}
                >
                  ✕
                </button>
              </article>
```

Render the `Open` link only when `/^https?:\/\//i.test(job.url)`. Remove the `ScoreBadge` component and the `scoreBadgeClasses` import; delete `lib/score-badge.ts` if `grep -rn score-badge app components lib` finds no other user. Keep pagination with `className="btn"`. The e2e text "No jobs yet" stays.

- [ ] **Step 5:** run the UI tests, `type-check`, `lint`, `format` — pass.
- [ ] **Step 6:** `git add app components lib tests` — propose `feat(ui): restyle navigation, sign-in pages and job history`.

---

### Task 4: Hero, guided form, AI team

**Files:** Create `components/search/{Hero,Wizard,CvStep,PreferencesStep,SettingsStep,TeamPanel}.tsx`, `tests/ui/stub.ts`, `tests/ui/wizard.spec.ts`; modify `app/dashboard/page.tsx`, `lib/workflow-types.ts`, `lib/workflow-events.ts`, `hooks/useWorkflowStream.ts`, `hooks/useCvUpload.ts`; delete `components/mission/{CrewStage,Briefing}.tsx`.

**Interfaces — consumes:** `Preferences`, `buildCriteria`, `AGENTS`, `AgentFace`, `useToast`, `CvStatus`. **Produces:**
- `WorkflowState.failedNode: NodeName | null`
- `Wizard({ cv, cvLog, upload, step, onStep, preferences, onPreferences, percent, onPercent, onLaunch })`
- `TeamPanel({ state }: { state: WorkflowState })`

- [ ] **Step 1: Stub** — `tests/ui/stub.ts`:

```ts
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
      if (url.includes("/api/search/status")) return Response.json({ reachable: true });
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
```

- [ ] **Step 2: Failing tests** — `tests/ui/wizard.spec.ts`:

```ts
import { test, expect } from "@playwright/test";
import { openDashboard } from "./stub";

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
});

test("guides through three steps and sends one criteria sentence", async ({ page }) => {
  await expect(page.getByRole("heading", { name: /your next job/i })).toBeVisible();
  await page.getByRole("button", { name: /continue to preferences/i }).click();
  await page.getByRole("button", { name: /continue to search settings/i }).click();
  await expect(page.getByText("Tell us the job title first.")).toBeVisible();

  await page.getByLabel("Job title").fill("Python Developer");
  await page.getByRole("group", { name: "Work mode" }).getByRole("button", { name: "Remote" }).click();
  await page.getByRole("button", { name: /continue to search settings/i }).click();
  await page.getByRole("button", { name: /highly relevant/i }).click();
  await page.getByRole("button", { name: "Find my next job" }).click();

  await expect.poll(() => page.evaluate(() => window.sent)).toEqual({
    criteria: "Python Developer, remote",
    score_threshold: 0.8,
  });
});

const photo = { name: "photo.png", mimeType: "image/png", buffer: Buffer.from("x") };

test("a wrong file is refused", async ({ page }) => {
  await page.addInitScript(() => {
    window.cv = { has_cv: false, ingestion_status: "none", log: [] };
  });
  await page.reload();
  await page.getByLabel(/drop your cv here/i).setInputFiles(photo);

  await expect(page.getByText("Only PDF or DOCX files are accepted.")).toBeVisible();
});

test("a wrong replacement keeps the current CV", async ({ page }) => {
  await page.getByLabel("Replace").setInputFiles(photo);

  await expect(page.getByText(/still using this cv/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /continue to preferences/i })).toBeEnabled();
});

test("a failed replacement keeps the previous CV usable", async ({ page }) => {
  await page.addInitScript(() => {
    window.cv = {
      has_cv: true,
      ingestion_status: "failed",
      ingestion_error: "Text too short.",
      previous_filename: "old.pdf",
      log: [],
    };
  });
  await page.reload();

  await expect(page.getByText("old.pdf")).toBeVisible();
  await expect(page.getByText(/still using this cv/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /continue to preferences/i })).toBeEnabled();
});

test("no sideways scrolling on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: /continue to preferences/i })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
```

Run: FAIL.

- [ ] **Step 3: `failedNode`.** `lib/workflow-types.ts`: add `failedNode: NodeName | null;` to `WorkflowState` (after `error`) and `failedNode: null,` to `makeInitialState`. In `lib/workflow-events.ts` add and use:

```ts
// Whoever was speaking when the run broke, also between two steps
export function lastSpeaker(state: WorkflowState): NodeName | null {
  const spoken = state.log.at(-1)?.node;
  return state.active ?? (spoken && spoken !== "cv" ? spoken : null);
}
```

```ts
  if (event.status === "error") {
    const message = typeof data.message === "string" ? data.message : "Unknown error";
    return {
      ...state,
      error: message,
      failedNode: lastSpeaker(state),
      active: null,
      isStreaming: false,
    };
  }
```

In `useWorkflowStream.ts`, `fail` becomes:

```ts
    const fail = (error: string) =>
      setState((previous) => ({
        ...previous,
        error,
        failedNode: lastSpeaker(previous),
        active: null,
        isStreaming: false,
      }));
```

- [ ] **Step 3b: Keep the current CV when a replacement is refused.** In `hooks/useCvUpload.ts`, `upload` currently turns every refusal into `error`, which hides a working CV. Add as the first lines of `upload`, and replace all four `setStatus({ type: "error", message })` calls inside it with `reject(message)`:

```ts
    const current = status;
    const reject = (message: string) =>
      setStatus(
        current.type === "success"
          ? { ...current, warning: `${message} Still using this CV.` }
          : { type: "error", message },
      );
```

- [ ] **Step 4: `components/search/Hero.tsx`**

```tsx
import Image from "next/image";
import { AGENTS } from "@/lib/agent-config";

export default function Hero() {
  return (
    <section className="hero">
      <div className="wrap">
        <div className="copy">
          <h1>
            Your next job. <span>Found by AI.</span>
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
          <a className="btn primary big" href="#workspace">
            Start with your CV →
          </a>
        </div>
        <div className="crew-art" aria-hidden="true">
          {AGENTS.map((agent) => (
            <Image
              key={agent.node}
              src={agent.image}
              alt=""
              width={Math.round(900 * agent.crop.aspect)}
              height={900}
              loading="eager"
              unoptimized
            />
          ))}
        </div>
      </div>
    </section>
  );
}
```

- [ ] **Step 5: `components/search/TeamPanel.tsx`**

```tsx
import AgentFace from "@/components/AgentFace";
import { AGENTS } from "@/lib/agent-config";
import { BoardJob, NodeName, WorkflowState } from "@/lib/workflow-types";

export function outcome(node: NodeName, jobs: BoardJob[]): string {
  const expired = jobs.filter((job) => job.stage === "expired").length;
  const scored = jobs.filter((job) => job.score !== undefined).length;
  if (node === "scout") return `${jobs.length} offers`;
  if (node === "validate_jobs") return `${jobs.length - expired} live, ${expired} expired`;
  if (node === "orchestrator") return `${scored} scored`;
  return `${jobs.filter((job) => job.stage === "ready").length} ready`;
}

export default function TeamPanel({ state }: { state: WorkflowState }) {
  const overall = state.isStreaming
    ? "Working"
    : state.error
      ? "Stopped"
      : state.finalResult
        ? "Done"
        : "Ready";

  return (
    <aside className="card team" aria-labelledby="team-title">
      <h2 id="team-title">
        Live AI Team <span className="mono">{overall}</span>
      </h2>
      <ol>
        {AGENTS.map((agent) => {
          const status =
            state.failedNode === agent.node
              ? "Error"
              : state.active === agent.node
                ? "Working"
                : state.done.includes(agent.node)
                  ? "Completed"
                  : "Waiting";
          const note =
            status === "Working"
              ? (state.log.filter((line) => line.node === agent.node).at(-1)?.message ??
                agent.working)
              : status === "Completed"
                ? outcome(agent.node, state.jobs)
                : "";
          return (
            <li key={agent.node} className="agent" data-state={status} aria-label={agent.label}>
              <AgentFace agent={agent} />
              <div>
                <h3>{agent.label}</h3>
                <p>{agent.does}</p>
                <span className="status">{note ? `${status} · ${note}` : status}</span>
              </div>
            </li>
          );
        })}
      </ol>
    </aside>
  );
}
```

- [ ] **Step 6: `components/search/CvStep.tsx`**

```tsx
import { useState } from "react";
import { CvStatus } from "@/hooks/useCvUpload";
import { ALLOWED_CV_ACCEPT, MAX_CV_MEGABYTES } from "@/lib/cv-upload";
import { LogLine } from "@/lib/workflow-types";

export default function CvStep({
  cv,
  cvLog,
  upload,
  onContinue,
}: {
  cv: CvStatus;
  cvLog: LogLine[];
  upload: (file: File) => Promise<void>;
  onContinue: () => void;
}) {
  const [dragging, setDragging] = useState(false);
  const filename = cv.type === "success" || cv.type === "processing" ? cv.filename : "";
  const busy = cv.type === "checking" || cv.type === "uploading" || cv.type === "processing";
  const phase =
    cv.type === "checking"
      ? "Checking your CV…"
      : cv.type === "uploading"
        ? "Uploading…"
        : cv.type === "processing"
          ? "Reading your CV…"
          : "Ready";

  const picker = (
    <input
      type="file"
      accept={ALLOWED_CV_ACCEPT}
      disabled={busy}
      onChange={(event) => {
        const file = event.target.files?.[0];
        if (file) upload(file);
        event.target.value = "";
      }}
    />
  );

  return (
    <>
      <h2 tabIndex={-1}>Let’s start with your CV</h2>
      <p className="lead">
        Your AI team needs to understand your experience before searching for opportunities.
      </p>
      {filename || busy ? (
        <div className="file">
          <span className="icon" aria-hidden="true">
            {filename.split(".").pop()?.toUpperCase() || "CV"}
          </span>
          <span className="name">
            <b>{filename}</b>
            <br />
            <span className="muted" role="status">
              {phase}
            </span>
            {cv.type === "processing" && cvLog.length > 0 && (
              <small className="muted"> {cvLog.at(-1)!.message}</small>
            )}
          </span>
          {!busy && (
            <label className="btn drop-inline">
              Replace
              <span className="sr-only">{picker}</span>
            </label>
          )}
          {busy && <progress className="bar" aria-label={phase} />}
        </div>
      ) : (
        <label
          className={`drop${dragging ? " over" : ""}`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            const file = event.dataTransfer.files[0];
            if (file) upload(file);
          }}
        >
          {picker}
          <strong>Drop your CV here</strong>
          <span className="muted">
            or click to choose a file · PDF or DOCX, max {MAX_CV_MEGABYTES} MB
          </span>
        </label>
      )}
      <div aria-live="polite">
        {cv.type === "error" && <div className="hint bad">{cv.message}</div>}
        {cv.type === "success" && cv.warning && <div className="hint warn">{cv.warning}</div>}
        {cv.type === "success" && !cv.warning && (
          <div className="hint ok">
            <span>
              <b>Your CV has been uploaded successfully.</b> Your team will use it to score every
              offer.
            </span>
          </div>
        )}
      </div>
      <div className="nav-row">
        <span className="muted" id="cv-next">
          {cv.type === "success" ? "Next: tell us what you want." : "Add your CV to continue."}
        </span>
        <button
          type="button"
          className="btn primary"
          disabled={cv.type !== "success"}
          onClick={onContinue}
        >
          Continue to preferences →
        </button>
      </div>
    </>
  );
}
```

Append to `app/ui.css`:

```css
/* native indeterminate bar while the CV is processed */
progress.bar { width: 100%; border: 0; accent-color: var(--accent); }
```

- [ ] **Step 7: `components/search/PreferencesStep.tsx`**

```tsx
import { buildCriteria, NO_PREFERENCE, Preferences } from "@/lib/criteria";

const CHOICES = [
  { key: "mode", label: "Work mode", options: ["Remote", "Hybrid", "On-site"] },
  { key: "level", label: "Experience level", options: ["Junior", "Mid", "Senior", "Lead"] },
  { key: "type", label: "Employment type", options: ["B2B", "Permanent", "Contract"] },
] as const;

const AVOID = ["No relocation", "No management positions", "No on-site jobs"];

export default function PreferencesStep({
  preferences,
  onChange,
  titleMissing,
  onBack,
  onContinue,
}: {
  preferences: Preferences;
  onChange: (next: Preferences) => void;
  titleMissing: boolean;
  onBack: () => void;
  onContinue: () => void;
}) {
  const set = (changes: Partial<Preferences>) => onChange({ ...preferences, ...changes });
  const text = (key: "title" | "location" | "salary" | "avoidMore") => ({
    value: preferences[key],
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => set({ [key]: event.target.value }),
  });

  return (
    <>
      <h2 tabIndex={-1}>What kind of opportunity are you looking for?</h2>
      <p className="lead">Only the job title is required. Each extra detail makes results sharper.</p>
      <div className="grid2">
        <label className={`field${titleMissing ? " invalid" : ""}`}>
          Job title *
          <input {...text("title")} placeholder="Senior Python Developer" autoComplete="off" />
        </label>
        <label className="field">
          Location
          <input {...text("location")} placeholder="Warsaw, Poland" />
        </label>
      </div>
      {CHOICES.map(({ key, label, options }) => (
        <div key={key} className="group" role="group" aria-label={label}>
          <span>{label}</span>
          <div className="chips">
            {[...options, NO_PREFERENCE].map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={preferences[key] === option}
                onClick={() => set({ [key]: preferences[key] === option ? "" : option })}
              >
                {option}
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="group">
        <label className="field">
          Salary expectations (optional)
          <input {...text("salary")} placeholder="e.g. 25 000 PLN net B2B per month" />
        </label>
      </div>
      <div className="group" role="group" aria-label="Anything we should avoid?">
        <span>Anything we should avoid?</span>
        <div className="chips">
          {AVOID.map((option) => {
            const on = preferences.avoid.includes(option);
            return (
              <button
                key={option}
                type="button"
                aria-pressed={on}
                onClick={() =>
                  set({
                    avoid: on
                      ? preferences.avoid.filter((item) => item !== option)
                      : [...preferences.avoid, option],
                  })
                }
              >
                {option}
              </button>
            );
          })}
        </div>
        <label className="field">
          <span className="sr-only">Other things to avoid</span>
          <input {...text("avoidMore")} placeholder="Something else, e.g. no gambling companies" />
        </label>
      </div>
      {!preferences.mode && (
        <div className="hint warn">
          Before we start, do you have a preferred work arrangement? Pick one above, or choose “No
          preference”.
        </div>
      )}
      <div className="preview">
        <span className="mono">Your AI team will search for</span>
        <p>
          {preferences.title.trim()
            ? buildCriteria(preferences)
            : "Tell us the job title to see the search."}
        </p>
      </div>
      <div className="nav-row">
        <button type="button" className="link" onClick={onBack}>
          ← Back
        </button>
        <button type="button" className="btn primary" onClick={onContinue}>
          Continue to search settings →
        </button>
      </div>
    </>
  );
}
```

- [ ] **Step 8: `components/search/SettingsStep.tsx`**

```tsx
const LEVELS = [
  { percent: 40, name: "More opportunities", note: "Show me more potential opportunities." },
  { percent: 60, name: "Balanced", note: "A balance between relevance and quantity." },
  { percent: 80, name: "Highly relevant", note: "Only show jobs that closely match my profile." },
];

function effect(percent: number): string {
  if (percent < 50) return "Broad: more results, including looser fits.";
  if (percent <= 70) return "Balanced: a good place to start.";
  if (percent <= 85) return "Strict: strong fits only, so fewer results.";
  return "Very strict: you may get no recommendations.";
}

export default function SettingsStep({
  percent,
  onPercent,
  summary,
  onEdit,
}: {
  percent: number;
  onPercent: (value: number) => void;
  summary: string;
  onEdit: () => void;
}) {
  return (
    <>
      <h2 tabIndex={-1}>How selective should your AI team be?</h2>
      <p className="lead">
        Every offer gets a match score against your CV. Choose the lowest score you want
        recommended.
      </p>
      <div className="levels" role="group" aria-label="Selectivity">
        {LEVELS.map((level) => (
          <button
            key={level.percent}
            type="button"
            aria-pressed={percent === level.percent}
            onClick={() => onPercent(level.percent)}
          >
            <em>{level.percent}%</em>
            <b>{level.name}</b>
            {level.note}
          </button>
        ))}
      </div>
      <label className="range">
        Fine-tune
        <input
          type="range"
          min={0}
          max={100}
          step={5}
          value={percent}
          onChange={(event) => onPercent(Number(event.target.value))}
        />
        <output>{percent}%</output>
      </label>
      <div className="hint">
        Offers scoring {percent}% or more are recommended. The rest are listed under “Other
        opportunities”. {effect(percent)}
      </div>
      <div className="preview">
        <span className="mono">Your search</span>
        <p>{summary}</p>
        <button type="button" className="link" onClick={onEdit}>
          Edit preferences
        </button>
      </div>
      <div className="launch">
        <button type="submit" className="btn primary big">
          Find my next job
        </button>
        <p>Your AI team is ready to start working.</p>
      </div>
    </>
  );
}
```

- [ ] **Step 9: `components/search/Wizard.tsx`**

```tsx
import { useEffect, useRef, useState } from "react";
import { useToast } from "@/components/Toasts";
import { CvStatus } from "@/hooks/useCvUpload";
import { buildCriteria, Preferences } from "@/lib/criteria";
import { LogLine } from "@/lib/workflow-types";
import CvStep from "./CvStep";
import PreferencesStep from "./PreferencesStep";
import SettingsStep from "./SettingsStep";

const STEPS = ["Your CV", "Preferences", "AI Search"];

export default function Wizard({
  cv,
  cvLog,
  upload,
  step,
  onStep,
  preferences,
  onPreferences,
  percent,
  onPercent,
  onLaunch,
}: {
  cv: CvStatus;
  cvLog: LogLine[];
  upload: (file: File) => Promise<void>;
  step: number;
  onStep: (step: number) => void;
  preferences: Preferences;
  onPreferences: (next: Preferences) => void;
  percent: number;
  onPercent: (value: number) => void;
  onLaunch: () => void;
}) {
  const toast = useToast();
  const [titleMissing, setTitleMissing] = useState(false);
  const panel = useRef<HTMLElement>(null);
  const moved = useRef(false);
  const hasCv = cv.type === "success";
  const hasTitle = preferences.title.trim() !== "";

  // Keyboard and screen reader users land on the new step's heading
  useEffect(() => {
    if (!moved.current) return;
    moved.current = false;
    panel.current?.querySelector("h2")?.focus({ preventScroll: true });
  }, [step]);

  function go(next: number) {
    if (next > 0 && !hasCv) return toast("Add your CV first.", true);
    if (next > 1 && !hasTitle) {
      setTitleMissing(true);
      onStep(1);
      return toast("Tell us the job title first.", true);
    }
    moved.current = true;
    onStep(next);
  }

  return (
    <form
      className="card"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (step < 2) go(step + 1);
        else if (hasCv && hasTitle) onLaunch();
      }}
    >
      <ol className="steps" aria-label="Progress">
        {STEPS.map((name, index) => (
          <li key={name} className={index < step ? "done" : undefined}>
            <button
              type="button"
              aria-current={index === step ? "step" : undefined}
              onClick={() => go(index)}
            >
              <small>0{index + 1}</small>
              <span>{name}</span>
            </button>
          </li>
        ))}
      </ol>
      <section key={step} className="step" ref={panel}>
        {step === 0 && <CvStep cv={cv} cvLog={cvLog} upload={upload} onContinue={() => go(1)} />}
        {step === 1 && (
          <PreferencesStep
            preferences={preferences}
            onChange={(next) => {
              setTitleMissing(false);
              onPreferences(next);
            }}
            titleMissing={titleMissing}
            onBack={() => go(0)}
            onContinue={() => go(2)}
          />
        )}
        {step === 2 && (
          <SettingsStep
            percent={percent}
            onPercent={onPercent}
            summary={buildCriteria(preferences)}
            onEdit={() => go(1)}
          />
        )}
      </section>
    </form>
  );
}
```

- [ ] **Step 10: `app/dashboard/page.tsx`.** Keep the search-offline effect, the `register` effect and the hooks. Remove the `hail`, scroll, `speaker`, `tag` code. Add:

```tsx
  const toast = useToast();
  const [preferences, setPreferences] = useState<Preferences>(EMPTY_PREFERENCES);
  const [percent, setPercent] = useState(60);
  const [step, setStep] = useState(0);
  const cvWas = useRef(cv.type);

  // Restored after mount so server and client render agree
  useEffect(() => {
    try {
      const stored = JSON.parse(sessionStorage.getItem("ah_preferences") ?? "null");
      if (!stored) return;
      // Browser-only value: reading it during render would break hydration
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPreferences({ ...EMPTY_PREFERENCES, ...stored.preferences });
      if (stored.percent >= 0 && stored.percent <= 100) setPercent(stored.percent);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    if (cvWas.current === "processing" && cv.type === "success") toast("CV ready.");
    cvWas.current = cv.type;
  }, [cv.type, toast]);

  function launch() {
    try {
      sessionStorage.setItem("ah_preferences", JSON.stringify({ preferences, percent }));
    } catch {
      /* ignore */
    }
    startWorkflow(buildCriteria(preferences), percent / 100);
  }
```

and return (old board, report and log stay until Task 5):

```tsx
    <main>
      <Hero />
      <div className="wrap layout" id="workspace">
        <div>
          {searchDown && (
            <div className="hint warn" role="alert">
              <span>
                <b>Job search is offline.</b> OrioSearch is not responding, so results will be very
                limited and may be unreliable.
              </span>
            </div>
          )}
          <Wizard
            cv={cv}
            cvLog={cvLog}
            upload={upload}
            step={step}
            onStep={setStep}
            preferences={preferences}
            onPreferences={setPreferences}
            percent={percent}
            onPercent={setPercent}
            onLaunch={launch}
          />
          <div className="mc">
            {(state.isStreaming || state.jobs.length > 0) && <JobBoard jobs={state.jobs} />}
            {state.finalResult && (
              <MissionReport ref={report} result={state.finalResult} jobs={state.jobs} />
            )}
          </div>
          {fullLog.length > 0 && <AgentLog log={fullLog} />}
        </div>
        <TeamPanel state={state} />
      </div>
    </main>
```

In `AgentLog.tsx` change `className="glass log" open` to `className="card log"`. Delete `CrewStage.tsx` and `Briefing.tsx`.

- [ ] **Step 11:** UI tests, `type-check`, `lint`, `format` — pass.
- [ ] **Step 12:** `git add app components hooks lib tests` — propose `feat(ui): guide the search in three steps with a live AI team`.

---

### Task 5: Searching and results

**Files:** Create `components/search/{SearchingPanel,Results}.tsx`, `tests/ui/search.spec.ts`; modify `app/dashboard/page.tsx`; delete `components/mission/` (move `AgentLog.tsx` to `components/search/`).

**Interfaces — consumes:** `WorkflowState`, `outcome()` from `TeamPanel`, `AgentFace`, `AGENTS[3]` (Tailor). **Produces:** `SearchingPanel({ state, onStop, onRetry, onBack })`, `Results({ result, jobs, threshold, onChange })`.

- [ ] **Step 1: Failing tests** — `tests/ui/search.spec.ts`:

```ts
import { test, expect, Page } from "@playwright/test";
import { openDashboard, startSearch } from "./stub";

async function complete(page: Page, url = "https://example.com/1"): Promise<void> {
  await page.evaluate((link) => {
    const match = {
      id: "1", title: "Senior Python Engineer", company: "Acme", url: link, match_score: 0.87,
      analysis: "Core stack aligns.", strengths: ["Python"], gaps: ["Kubernetes"],
      evaluation: "portal -> x\n\nStrong fit.", error: null,
    };
    const weak = { ...match, id: "2", title: "iOS Developer", match_score: 0.3, evaluation: null };
    window.emit("workflow", "complete", {
      all_jobs: [match, weak], shortlisted_jobs: [match], rejected_jobs: [weak],
      status: "ok", error_count: 0,
    });
    window.finish();
  }, url);
}

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
  await startSearch(page);
});

test("groups the offers and lets the Tailor explain", async ({ page }) => {
  await complete(page);

  await expect(page.getByRole("heading", { name: "Your AI team found 2 opportunities." })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Highly relevant" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Other opportunities" })).toBeVisible();
  await expect(page.getByText("Why we recommend this job")).toBeVisible();
  await expect(page.getByText("Strong fit.")).toBeVisible();
  await page.getByRole("button", { name: "View details" }).click();
  await expect(page.getByText("Core stack aligns.").first()).toBeVisible();

  await page.reload();
  await expect(page.getByRole("heading", { name: /found 2 opportunities/ })).toBeVisible();
});

test("an unsafe offer url is not linked", async ({ page }) => {
  await complete(page, "javascript:alert(1)");

  await expect(page.getByRole("heading", { name: /found 2 opportunities/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /open posting/i })).toHaveCount(0);
});

test("a failure between two steps marks the last speaker and offers a way out", async ({ page }) => {
  await page.evaluate(() => {
    window.emit("scout", "log", { message: "searching" });
    window.emit("scout", "complete");
    window.finish();
  });

  await expect(page.getByRole("listitem", { name: "Scout" })).toContainText("Error");
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
  await page.getByRole("button", { name: "Back to settings" }).click();
  await expect(page.getByRole("button", { name: "Find my next job" })).toBeVisible();
});

test("stop returns to the filled form", async ({ page }) => {
  await page.getByRole("button", { name: "Stop search" }).click();

  await expect(page.getByRole("button", { name: "Find my next job" })).toBeVisible();
  await expect(page.getByText("Search stopped. Your settings are kept.")).toBeVisible();
});

test("the leave dialog covers the window", async ({ page }) => {
  await page.getByRole("button", { name: "My Jobs" }).first().click();

  const keep = page.getByRole("button", { name: "Keep running" });
  await expect(keep).toBeInViewport();
  expect((await keep.boundingBox())!.y).toBeGreaterThan(200);
});
```

Run: FAIL.

- [ ] **Step 2: `components/search/SearchingPanel.tsx`**

```tsx
import { AGENTS } from "@/lib/agent-config";
import { BoardJob, WorkflowState } from "@/lib/workflow-types";
import { outcome } from "./TeamPanel";

const STAGES = [
  "Searching for relevant opportunities",
  "Validating job offers",
  "Evaluating compatibility",
  "Preparing recommendations",
];

function label(job: BoardJob): string {
  if (job.score !== undefined) return `${Math.round(job.score * 100)}%`;
  return job.stage === "expired" ? "expired" : job.stage === "found" ? "found" : "live";
}

export default function SearchingPanel({
  state,
  onStop,
  onRetry,
  onBack,
}: {
  state: WorkflowState;
  onStop: () => void;
  onRetry: () => void;
  onBack: () => void;
}) {
  const failed = state.error !== null;

  return (
    <section className="card step" aria-live="polite">
      <h2 tabIndex={-1}>{failed ? "Something went wrong" : "Your AI team is on it"}</h2>
      {!failed && (
        <p className="lead">
          This takes a few minutes. Keep this tab open: leaving the page stops the search.
          {state.round && state.round.run > 1 && ` Round ${state.round.run} of ${state.round.max}.`}
        </p>
      )}
      <ol className="stages">
        {AGENTS.map((agent, index) => {
          const done = state.done.includes(agent.node);
          const className =
            state.failedNode === agent.node
              ? "fail"
              : state.active === agent.node
                ? "now"
                : done
                  ? "done"
                  : "";
          return (
            <li key={agent.node} className={className}>
              {STAGES[index]}
              <small>{done ? outcome(agent.node, state.jobs) : ""}</small>
            </li>
          );
        })}
      </ol>
      {failed && <div className="hint bad">{state.error} Your CV and preferences are kept.</div>}
      {state.jobs.length > 0 ? (
        <ul className="offers" aria-label="Offers so far">
          {state.jobs.map((job) => (
            <li key={job.key}>
              <span>
                {job.title} <span className="muted">· {job.company}</span>
              </span>
              <span className="mono">{label(job)}</span>
            </li>
          ))}
        </ul>
      ) : (
        !failed &&
        [1, 2].map((card) => (
          <div key={card} className="skeleton" aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
        ))
      )}
      <div className="nav-row">
        {failed ? (
          <>
            <button type="button" className="link" onClick={onBack}>
              Back to settings
            </button>
            <button type="button" className="btn primary" onClick={onRetry}>
              Try again
            </button>
          </>
        ) : (
          <button type="button" className="link" onClick={onStop}>
            Stop search
          </button>
        )}
      </div>
    </section>
  );
}
```

- [ ] **Step 3: `components/search/Results.tsx`**

```tsx
import { useState } from "react";
import AgentFace from "@/components/AgentFace";
import { AGENTS } from "@/lib/agent-config";
import { BoardJob, OrchestrateJobResult, OrchestrateResponse } from "@/lib/workflow-types";

// evaluation arrives as "portal -> url\n\nsentence"; only the sentence is shown
function verdict(evaluation: string): string {
  const [first, ...rest] = evaluation.split("\n\n");
  return rest.length && first.includes(" -> ") ? rest.join("\n\n") : evaluation;
}

// Offer URLs come from scraped pages, so only web links are turned into anchors
function webUrl(url: string): URL | null {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed : null;
  } catch {
    return null;
  }
}

function JobCard({ job, recommended }: { job: OrchestrateJobResult; recommended: boolean }) {
  const [open, setOpen] = useState(false);
  const url = webUrl(job.url);
  const tailor = AGENTS[3];
  const why = job.evaluation ? verdict(job.evaluation) : job.analysis;

  return (
    <article className="card job">
      <header>
        <div>
          <h4>{job.title}</h4>
          <span className="muted">
            {job.company}
            {url && ` · ${url.hostname.replace(/^www\./, "")}`}
          </span>
        </div>
        <div className="score">
          {Math.round(job.match_score * 100)}%<small>match</small>
        </div>
      </header>
      {recommended && (
        <ul className="skills">
          {job.strengths?.map((strength) => (
            <li key={strength}>✓ {strength} · covered</li>
          ))}
          {job.gaps?.map((gap) => (
            <li key={gap} className="gap">
              ! {gap} · missing
            </li>
          ))}
        </ul>
      )}
      {recommended && why && (
        <div className="says">
          <AgentFace agent={tailor} />
          <div className="bubble">
            <b>Why we recommend this job</b>
            {why}
          </div>
        </div>
      )}
      {!recommended && job.analysis && (
        <div className="why">
          <b>Why it scored lower</b>
          {job.analysis}
        </div>
      )}
      {open && <p className="more">{job.analysis}</p>}
      <div className="actions">
        {recommended && job.analysis && (
          <button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? "Hide details" : "View details"}
          </button>
        )}
        {url && (
          <a className="btn" href={url.href} target="_blank" rel="noopener noreferrer">
            Open posting ↗
          </a>
        )}
        <span className="saved">✓ Saved to My Jobs</span>
      </div>
    </article>
  );
}

export default function Results({
  result,
  jobs,
  threshold,
  onChange,
}: {
  result: OrchestrateResponse;
  jobs: BoardJob[];
  threshold: number;
  onChange: () => void;
}) {
  const best = [...result.shortlisted_jobs].sort(
    (first, second) => second.match_score - first.match_score,
  );
  const rest = [...result.rejected_jobs].sort(
    (first, second) => second.match_score - first.match_score,
  );
  const groups = [
    { name: "Highly relevant", jobs: best.filter((job) => job.match_score >= 0.8), good: true },
    { name: "Good matches", jobs: best.filter((job) => job.match_score < 0.8), good: true },
    { name: "Other opportunities", jobs: rest, good: false },
  ].filter((group) => group.jobs.length > 0);
  const found = best.length + rest.length;
  const expired = jobs.filter((job) => job.stage === "expired").length;

  return (
    <section>
      <div className="card results-head">
        <h2 tabIndex={-1}>
          Your AI team found {found} {found === 1 ? "opportunity" : "opportunities"}.
        </h2>
        <p className="lead">
          {best.length
            ? `${best.length} worth applying for. Start at the top: read why, then open the posting.`
            : `None reached your ${threshold}%. Lower it or broaden the job title.`}
        </p>
        <div className="summary">
          <span>{jobs.length} discovered</span>
          <span>{expired} expired</span>
          <span>{found} scored</span>
        </div>
        <button type="button" className="btn" onClick={onChange}>
          Change search
        </button>
      </div>
      {groups.map((group) => (
        <div key={group.name}>
          <div className="tier">
            <h3>{group.name}</h3>
            <span className="mono">{group.jobs.length}</span>
          </div>
          {group.jobs.map((job) => (
            <JobCard key={job.id + job.url} job={job} recommended={group.good} />
          ))}
        </div>
      ))}
    </section>
  );
}
```

- [ ] **Step 4: Page.** In `app/dashboard/page.tsx` add:

```tsx
  const view =
    state.isStreaming || state.error ? "searching" : state.finalResult ? "results" : "wizard";
  const ran = useRef(false);

  // Announce and scroll only for a run made here, never for a restored one
  useEffect(() => {
    if (state.isStreaming) {
      ran.current = true;
      return;
    }
    if (!ran.current) return;
    if (state.finalResult) toast("Your results are ready.");
    else if (state.error) toast("The search stopped.", true);
    else return;
    ran.current = false;
    document.getElementById("workspace")?.scrollIntoView();
  }, [state.isStreaming, state.finalResult, state.error, toast]);

  function stop() {
    ran.current = false;
    abortWorkflow();
    toast("Search stopped. Your settings are kept.");
  }

  function change() {
    clearResults();
    setStep(1);
  }
```

In `launch()` add `document.getElementById("workspace")?.scrollIntoView();`. Replace everything between the offline warning and `<TeamPanel>` with:

```tsx
          {view === "wizard" && <Wizard {...wizardProps} />}
          {view === "searching" && (
            <SearchingPanel
              state={state}
              onStop={stop}
              onRetry={launch}
              onBack={() => {
                clearResults();
                setStep(2);
              }}
            />
          )}
          {view === "results" && (
            <Results result={state.finalResult!} jobs={state.jobs} threshold={percent} onChange={change} />
          )}
          {fullLog.length > 0 && (view !== "wizard" || step === 0) && <AgentLog log={fullLog} />}
```

where `const wizardProps = { cv, cvLog, upload, step, onStep: setStep, preferences, onPreferences: setPreferences, percent, onPercent: setPercent, onLaunch: launch };`. Add `searching` to the layout class while `view === "searching"`: `className={`wrap layout${view === "searching" ? " searching" : ""}`}`.

`launch()` stores `percent`, so a restored result shows the threshold that was used.

- [ ] **Step 5: Remove the old UI.** `git mv components/mission/AgentLog.tsx components/search/AgentLog.tsx` (then `git add`), delete `components/mission/JobBoard.tsx`, `MissionReport.tsx`, `mission.css`. `grep -rn "components/mission\|mission.css" app components` must be empty.

- [ ] **Step 6:** UI tests, `type-check`, `lint`, `format` — pass.
- [ ] **Step 7:** `git add -A app components tests` — propose `feat(ui): show the search live and group the results`.

---

### Task 6: e2e, scripts, docs, real run

**Files:** `tests/e2e/user-data-isolation.spec.ts:178`, `scripts/site_screenshots.py`, `scripts/demo_video.py`, `README.md` (~28, ~33, ~102, ~224), `site/index.html:507`.

- [ ] **Step 1: e2e.** The dashboard now opens on step 1: replace the "find jobs" assertion with
`await expect(page.getByRole("heading", { name: "Let’s start with your CV" })).toBeVisible();`.
"Drop your CV here" and "Reading your CV…" are unchanged.

- [ ] **Step 2: `scripts/site_screenshots.py`.** Login expects `get_by_role("heading", name="Your next job")`. Replace the search part with:

```python
    expect(page.get_by_text("Your CV has been uploaded")).to_be_visible()
    page.get_by_role("button", name="Continue to preferences").click()
    page.get_by_label("Job title").fill(screenshots.CRITERIA)
    page.get_by_role("button", name="Continue to search settings").click()
    screenshots.shot(page, "search")

    page.get_by_role("button", name="Find my next job").click()
    expect(page.get_by_text("Round 2 of 5")).to_be_visible(timeout=60000)
    page.screenshot(path=screenshots.OUT_DIR / "agents.jpg", quality=90)

    expect(page.get_by_text("Your AI team found")).to_be_visible(timeout=60000)
    screenshots.shot(page, "results")

    page.evaluate("window.scrollTo(0, 0)")
    screenshots.shot(page, "theme_light")
    page.get_by_role("button", name="Dark mode").click()
    screenshots.shot(page, "theme_dark")
    page.get_by_role("button", name="Light mode").click()
```

- [ ] **Step 3: `scripts/demo_video.py`.** Same names: heading "Your next job"; after upload click "Continue to preferences", type `screenshots.CRITERIA` into "Job title", click "Continue to search settings", click "Find my next job"; wait for `get_by_role("listitem", name="Orchestrator")` then `"Tailor"` to contain "Working"; replace `.stage`/`.now` scrolls with `scroll_to(page, "#workspace")`; wait for `get_by_text("Your AI team found")`; click "Change search" nowhere (the last part returns via the "Search" tab and expects the same heading); themes: click "Dark mode" then "Light mode", caption "Light and dark themes".

- [ ] **Step 4: README and site.** Delete the `theme_cyber.jpg` image; "Light, Dark and Cyber themes" becomes "Light and dark themes"; `(Light/Dark/Cyber)` becomes `(Light/Dark)`; describe the Search screen as "a three-step guided form, a Live AI Team panel, and results grouped by match". In `site/index.html` delete the Cyber button.

- [ ] **Step 5: Full verification.**

```bash
npm run type-check && npm run lint && npm run format:check && npm run build
npx playwright test -c playwright.ui.config.ts
npx playwright test tests/e2e   # needs API and database; stop the 3100 server first
```

A Docker `frontend` already on port 3000 serves the old UI and would be reused: ask the user before stopping or rebuilding it.

- [ ] **Step 6: Look and run for real.** Screenshots at 1344, 820 and 390px in both themes, compared with the mockup (into the scratchpad). Then one real search against the backend with OrioSearch running: CV upload, progress, statuses, results, My Jobs. It costs LLM calls, so ask the user first. Report what could not be run.

- [ ] **Step 7:** `git add tests scripts README.md site` — propose `docs(ui): update tests, scripts and docs for the guided search`.
