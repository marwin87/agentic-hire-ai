import { test, expect } from "@playwright/test";
import { buildCriteria, EMPTY_PREFERENCES, readPreferences } from "../../lib/criteria";

const build = (changes: Partial<typeof EMPTY_PREFERENCES>): string =>
  buildCriteria({ ...EMPTY_PREFERENCES, ...changes });

test("title only, trimmed", () => {
  expect(build({ title: "  Python Developer " })).toBe("Python Developer");
});

test("all fields", () => {
  expect(
    build({
      title: "Python Developer",
      level: ["Senior"],
      location: "Warsaw",
      mode: ["Remote"],
      type: ["B2B"],
      salary: "25k PLN",
      avoid: ["No relocation"],
      avoidMore: " no gambling ",
    }),
  ).toBe(
    "Senior Python Developer, in Warsaw, remote, B2B contract, salary 25k PLN. Avoid: no relocation; no gambling.",
  );
});

test("no preference adds nothing, level is not doubled, contract reads once", () => {
  expect(
    build({ title: "Senior Dev", level: ["Senior"], mode: ["No preference"], type: ["Contract"] }),
  ).toBe("Senior Dev, contract");
  expect(build({ title: "Dev", level: ["No preference"], type: ["No preference"] })).toBe("Dev");
});

test("a level is matched as a whole word anywhere in the title", () => {
  expect(build({ title: "Python Tech Lead", level: ["Lead"] })).toBe("Python Tech Lead");
  expect(build({ title: "Middleware Engineer", level: ["Mid"] })).toBe("Mid Middleware Engineer");
});

test("stray spaces and punctuation leave no doubled marks", () => {
  expect(
    build({ title: "Python   Developer, ", location: "Warsaw, ", avoidMore: "no gambling." }),
  ).toBe("Python Developer, in Warsaw. Avoid: no gambling.");
});

test("several choices per group are all named", () => {
  expect(
    build({
      title: "Developer",
      level: ["Mid", "Senior"],
      mode: ["Remote", "Hybrid"],
      type: ["B2B", "Permanent", "Contract"],
    }),
  ).toBe(
    "Developer, Mid or Senior level, remote or hybrid, B2B or Permanent or fixed-term contract",
  );
});

test("choices saved as single values by the previous form still work", () => {
  expect(readPreferences({ title: "Dev", mode: "Remote", level: "", type: "B2B" })).toEqual({
    ...EMPTY_PREFERENCES,
    title: "Dev",
    mode: ["Remote"],
    type: ["B2B"],
  });
});
