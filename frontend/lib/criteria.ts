export interface Preferences {
  title: string;
  location: string;
  mode: string[];
  level: string[];
  type: string[];
  salary: string;
  avoid: string[];
  avoidMore: string;
}

export const EMPTY_PREFERENCES: Preferences = {
  title: "",
  location: "",
  mode: [],
  level: [],
  type: [],
  salary: "",
  avoid: [],
  avoidMore: "",
};

export const NO_PREFERENCE = "No preference";

const chosen = (values: string[]): string[] => values.filter((value) => value !== NO_PREFERENCE);

// The form used to store one value per group; anything stored is made into a list
export function readPreferences(stored: object): Preferences {
  const merged = { ...EMPTY_PREFERENCES, ...stored };
  const list = (value: string | string[]): string[] => [value].flat().filter(Boolean);
  return {
    ...merged,
    mode: list(merged.mode),
    level: list(merged.level),
    type: list(merged.type),
  };
}

// One level reads as part of the title, unless the title already says it
function withLevel(title: string, levels: string[]): string[] {
  if (levels.length > 1) return [title, `${levels.join(" or ")} level`];
  const [level] = levels;
  if (!level || new RegExp(`\\b${level}\\b`, "i").test(title)) return [title];
  return [`${level} ${title}`];
}

function contract(types: string[]): string {
  if (types.length === 0) return "";
  if (types.length === 1 && types[0] === "Contract") return "contract";
  const names = types.map((type) => (type === "Contract" ? "fixed-term" : type));
  return `${names.join(" or ")} contract`;
}

// Single spaces, and no trailing punctuation to double the separators added below
const clean = (value: string): string =>
  value
    .replace(/\s+/g, " ")
    .trim()
    .replace(/[\s,.;]+$/, "");

// The backend takes one sentence, so the form's fields are joined into it
export function buildCriteria(preferences: Preferences): string {
  const title = clean(preferences.title);
  const location = clean(preferences.location);
  const salary = clean(preferences.salary);
  const parts = [
    ...withLevel(title, chosen(preferences.level)),
    location && `in ${location}`,
    chosen(preferences.mode).join(" or ").toLowerCase(),
    contract(chosen(preferences.type)),
    salary && `salary ${salary}`,
  ].filter(Boolean);
  const avoid = [...preferences.avoid, clean(preferences.avoidMore)].filter(Boolean);
  const excluded = avoid.length ? `. Avoid: ${avoid.join("; ").toLowerCase()}.` : "";
  return parts.join(", ") + excluded;
}
