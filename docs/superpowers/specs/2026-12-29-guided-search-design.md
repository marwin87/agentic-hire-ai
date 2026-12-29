# Guided search redesign

Supersedes `2026-12-29-new-theme-design.md`.

## Goal

The user should never wonder what to do next. The Search page becomes a short hero, a
three-step guided form and a visible AI team, followed by a searching state and grouped
results.

The approved reference is **variant B**, `assets/new_theme/mockup/variant-b.html`. Where
this spec and the mockup differ, this spec wins.

## Constraints

- Backend, API, stream protocol and database do not change.
- Only real data. What the backend does not provide is left out, not faked.
- Existing functionality stays.
- No new dependencies. No Tailwind replacement, no component library.

## Look

Bright, calm SaaS: light background, solid white cards with a thin border and soft shadow,
one teal accent, rounded pills. Blur only on the navigation. No gradients except the hero
shade. Space Grotesk and IBM Plex Mono through `next/font`.

The mockup's `:root` and `[data-theme="dark"]` blocks give the values. They go behind the
existing `--color-*` names in `globals.css`.

- Themes: light and dark. **Light becomes the default.** Cyber is removed; a stored `cyber`
  value falls back to light. One button: "Dark mode" or "Light mode".
- Controls have a border of at least 3:1 contrast. Focus is a visible 3px accent outline.
- `prefers-reduced-motion` turns off animation and smooth scrolling.

## Navigation

Sticky bar: logo "Agentic Hire AI", Search, My Jobs (active tab is a filled pill), theme
button, sign out. Under 640px the two tabs move to a bottom bar. The "Workflow in progress"
dialog stays; because the bar is blurred, the dialog must not be rendered inside it.

## Search page

### Hero

About 330px high on desktop. "Your next job. / Found by AI.", the paragraph and three
benefits from the mockup, and the
four cut-outs over the atrium photo.

### Guided form

A progress header "01 Your CV, 02 Preferences, 03 AI Search". One step is visible at a
time. Finished steps are ticked and clickable. Step 2 needs a CV, step 3 needs a CV and a job
title; trying to skip shows why. Focus moves to the step heading.

**Step 1, CV.** Drag and drop or click; PDF or DOCX, 10 MB. States: empty, uploading,
processing, ready, error. While processing, show the latest real line of the CV log (it
reads "Reading your CV…" until there is one) with an indeterminate bar. When ready: "Your CV
has been uploaded successfully." and "Replace". A failed replacement keeps the previous CV
and says so. There is no "remove" (no endpoint) and no extracted-profile section. A returning
user with a CV sees it as ready and can continue.

**Step 2, preferences.** Job title (required), location, work mode, experience level,
employment type, salary (optional), "Anything we should avoid?" (three chips and free text).
A hint asks for the work mode while none is chosen. A live "Your AI team will search for"
line shows the result.

The fields are joined into the one `criteria` string:

`[level] title[, in location][, work mode][, type contract][, salary X][. Avoid: a; b.]`

- Work mode, experience level, employment type and the avoid chips take several choices.
  "No preference" stands alone and adds nothing.
- Several choices are joined with "or"; several levels read "Mid or Senior level" after
  the title, and "Contract" among other types reads "fixed-term".
- The level is not repeated when the title already starts with it.
- "Contract" reads "contract", not "Contract contract".
- Fields are trimmed; empty ones add nothing.

**Step 3, selectivity.** Three presets (40, 60, 80) and a slider (0 to 100, step 5), with a
sentence explaining the chosen value, a summary with "Edit preferences", and the button
"Find my next job" over "Your AI team is ready to start working."

Preferences and threshold are kept in `sessionStorage`, as criteria are today.

### Live AI Team

A side card on desktop; under the form on tablet and phone, and above the panel while
searching.

| Agent | Responsibility shown |
|---|---|
| Scout | Finds relevant job offers. |
| Validator | Checks each offer is live and not expired. |
| Orchestrator | Scores and ranks offers against your CV. |
| Tailor | Explains why each match is worth applying for. |

Each has a round head crop, a status dot and a status, all from the stream:

- **Working**: the active node; its latest log line is shown after the status.
- **Completed**: a node that reported completion; with a count taken from the jobs.
- **Error**: the node that was speaking when the run failed. The state gets one new field,
  `failedNode`, because the active node is cleared on error.
- **Waiting**: otherwise.

### Searching

Replaces the form: heading, "This takes a few minutes. Keep this tab open: leaving the page
stops the search.", four stages (searching, validating, evaluating, preparing) and the round
number on a repeat round.

Under the stages: skeleton cards until the first offer arrives, then the offers themselves
with their stage (found, live, expired, score). This keeps what the job board shows today.

"Stop search" returns to step 3 with everything filled in. On failure: the failed stage, the
error message and "Try again". A dropped connection counts as a failure.

### Results

"Your AI team found N opportunities." (N = scored offers), counts (discovered, expired,
scored), "Change search" (clears the results and opens step 2).

| Group | Offers |
|---|---|
| Highly relevant | score at least 80 and at least the threshold |
| Good matches | at least the threshold, under 80 |
| Other opportunities | under the threshold |

Empty groups are hidden. With no recommendation, say so and suggest lowering the threshold.

Recommended card: title, company, site, score, covered and missing skills (`strengths`,
`gaps`), then the Tailor's round avatar speaking a bubble headed "Why we recommend this job"
with `evaluation`. "View details" shows `analysis`. "Open posting" links to the offer, only
for http and https URLs. "Saved to My Jobs" is a label, since offers are saved automatically.

Other card: title, company, site, score, "Why it scored lower" with `analysis`, "Open
posting".

There is no "Save", "Tailor my CV", location or salary: the API has none of them.

A restored result opens straight on this panel.

### Also kept

- The activity log with agent filter and copy, collapsed, full width under both columns, on
  every step and state.
- The "Job search is offline" warning, above the form.

## My Jobs

The same cards and tokens: title, company, score, open, remove. Pagination, "Clear all" with
its confirmation, empty state with "Go to search". Skeletons while loading; a toast after
removing.

## Login and signup

No mockup. Same tokens, cards and fonts, brand "Agentic Hire AI". Behaviour unchanged.

## Feedback

Toasts for: CV ready, search stopped, search failed, results ready, job removed. One at a
time, announced politely. Errors that need action also stay on the page.

## Components

Under `frontend/`:

| Unit | Responsibility |
|---|---|
| `components/search/Hero.tsx` | hero |
| `components/search/Wizard.tsx`, `CvStep`, `PreferencesStep`, `SettingsStep` | guided form |
| `components/search/TeamPanel.tsx` | Live AI Team |
| `components/search/SearchingPanel.tsx` | stages, skeletons, live offers, failure |
| `components/search/Results.tsx`, `JobCard` | grouped results |
| `components/AgentFace.tsx`, `components/Toasts.tsx` | head crop, toasts |
| `lib/criteria.ts` | preferences to `criteria` string |

`useWorkflowStream` and `useCvUpload` stay. `CrewStage`, `Briefing`, `JobBoard`,
`MissionReport`, `Sky` and `mission.css` are removed once replaced; `AgentLog` is restyled.
Images in `public/images/` are replaced by the new cut-outs and the photo, as WebP.

Outside `frontend/`: update `scripts/site_screenshots.py` and `scripts/demo_video.py` for the
new flow and names, and remove Cyber from `README.md` and `site/index.html`.

## Verification

- `npm run type-check`, `npm run lint`, `npm run format:check`.
- Playwright tests with a stubbed backend: the whole journey, upload errors, a failed and a
  stopped run, reload after results, the criteria string, no sideways scrolling at 390px.
- Existing e2e updated for the new names ("Find my next job", brand).
- By eye in both themes at 1344, 820 and 390px, then one real run against the backend.
