# New theme: the atrium

> **Superseded** by `docs/superpowers/specs/2026-12-29-guided-search-design.md`. Do not implement.

## Goal

Restyle the web UI to match `../../../assets/demo-page.jpeg`: four agents standing in a
glass atrium, glass panels, cyan accent. The approved reference is **variant A** of the
mockup, `assets/new_theme/mockup/index.html` with `fx.js`. `variant-b.html` was rejected.

The backend, the API, the stream protocol and the workflow state do not change.

## Scope

In: Search (dashboard), My Jobs, login, signup, navigation, themes, agent images.

Out: backend, regenerating README screenshots, the demo video and the site media.

## Visual system

| Token | Dark | Light |
|---|---|---|
| Page background | `#0d141b` | `#e7eef2` |
| Text / muted | `#f2f7fa` / `#b6c4ce` | `#0f1c26` / `#46596a` |
| Accent (fill) / accent text | `#62d8ec` / `#7fe3f3` | `#0e8fa8` / `#07687c` |
| Control border | light glass edge | `#6f8798` (at least 3:1 on the panels) |

The mockup's `:root` blocks hold the full set. They replace the values behind the existing
`--color-*` names in `globals.css`, so Tailwind classes keep working.

- Fonts: Space Grotesk for text, IBM Plex Mono for labels, both through `next/font`,
  replacing Geist.
- Panels: translucent, blurred, 1px light edge, 16px radius.
- One accent. The four per-agent colours (`--agent-*`) and the colour change on the working
  agent go away.
- **The Cyber theme is removed.** The toggle becomes one button that names the other theme
  ("Light" or "Dark"). A stored `cyber` value falls back to dark.

## Search page

### The scene

A 16:9 stage holds the photo, the agents, their labels and the hero text, all positioned in
percentages, so feet stay on the floor at any window size.

- Stage width is `min(100%, 178vh)` and centred, so it is never taller than the window.
  Any side gap shows the same photo, shaded. (Not in the mockup: it covers wide, short
  windows.)
- Agent order follows the pipeline: Scout, Validator, Orchestrator, Tailor. The robot is
  clearly smaller than the people.
- Each agent has contact shadows under feet, treads and desk base.
- Labels sit in one row at a fixed height: name, and under it the status.
- Hero text: the eyebrow "AI // Agent network", the heading "Autonomous job search", one
  sentence and the agents-status pill. No buttons.
- The navigation floats over the top of the stage.

### States

| State | Scene | Below the scene |
|---|---|---|
| Before a search, and after Clear | full | form |
| Running | full | form, status line, job board, log |
| Finished (result present) | lower band (16:6), hero text hidden | form, status line, job board, results, log |
| Stopped or failed | full | form, status line, whatever was collected |

- The status line also shows whenever it has something to report before a search (CV being
  read, errors). The log appears as soon as it has a line, so CV progress stays visible.
- A result restored after reload opens straight in the finished state, with no animation and
  no scrolling.
- After a run made on this page, the scene collapses, then the page scrolls to the results.
- The "search is offline" warning sits above the form.
- When the hero text is hidden, the `h1` stays in the document for screen readers.

The form, job board, results and log keep their current content, texts and behaviour; only
their styling changes.

### Run animations

- **Working agent:** full colour with a soft cyan outline; the others dim. Its label has a
  lit frame with a flash running along it.
- **Live text:** the status under the name shows that agent's latest log line (one line,
  truncated), or its verb ("Searching", "Checking", "Scoring", "Writing") when it has none.
  Otherwise "Done" or "Waiting".
- **Handover:** job chips fly from the previous agent to the next, up to four, taken from
  `state.jobs`. Into Scout they arrive from above, including on a repeat round. When an
  offer is expired, a red chip drops from the Validator.
- Job cards and results fade in.
- `prefers-reduced-motion` turns all of it off.

Removed: scan beam, floor rings and strips, spotlight, wires, sparks, per-agent instruments
and the hologram log above the agents.

### Narrow screens (under 1000px)

The hero text stacks above the stage, the form and results become one column, and the job
board two columns (one under 640px). The finished state does not shrink the stage. Under
640px labels show names only; the status line carries the live text.

## My Jobs, login, signup

No mockup exists for these. They reuse the tokens, panels and fonts over the same photo with
a heavier shade and no agents. Structure, texts and behaviour stay.

## Files

| File | Change |
|---|---|
| `app/globals.css` | new tokens, drop Cyber, page background |
| `app/layout.tsx` | fonts, theme bootstrap without Cyber, remove `Sky` |
| `components/mission/Sky.tsx` | delete |
| `components/mission/CrewStage.tsx` | becomes the scene; loses effects and instruments |
| `components/mission/mission.css` | rewritten for the new look |
| `app/dashboard/page.tsx` | heading, states, scene outside the centred column |
| `app/dashboard/layout.tsx` | floating navigation, logo "Agentic Hire AI" |
| `components/ThemeToggle.tsx`, `context/theme.tsx` | two themes, one button |
| `lib/agent-config.ts` | per-agent position, size and shadow points |
| `app/dashboard/jobs/page.tsx`, `app/login`, `app/signup` | restyle |
| `public/images/` | four new cut-outs and the background, as WebP |

Paths are under `frontend/`. The cut-outs come from `assets/new_theme/mockup/img/` and keep
the current file names. The Tailor's face crop in the results needs new offsets.

Outside `frontend/`:

- `scripts/site_screenshots.py`, `scripts/demo_video.py`: new heading, no Cyber, new
  status texts.
- `README.md` and `site/index.html`: remove the mentions of Cyber.

Keep the class names `.stage`, `.agent` and `.working`, with each label inside its `.agent`
element: the two scripts rely on them.

## Verification

- `npm run type-check`, `npm run lint`, `npm run format:check`.
- Playwright e2e. Accessible names stay ("Find jobs", "Search again", "Job criteria",
  "Drop your CV here"), except the brand: the login heading test must accept
  "Agentic Hire AI".
- By eye in both themes at 1344×800, 1920×900 and 420px: feet on the floor, labels never
  covered, control borders visible, a full run, a reload after a run, Clear, Stop.
