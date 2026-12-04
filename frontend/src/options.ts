// Static option lists for the profile and job forms (22B). Values stay the
// ones the API contract stores; labels are shown in Brazilian Portuguese. A
// stored value outside a list is kept and offered as it is.
import { label } from "./labels";
import type { PriorityLevel } from "./types";

export interface Option {
  value: string;
  label: string;
}

// ISO 3166-1 alpha-2.
export const COUNTRY_CODES = (
  "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV " +
  "BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES " +
  "ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE " +
  "IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY " +
  "MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU " +
  "NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM " +
  "SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE " +
  "VG VI VN VU WF WS YE YT ZA ZM ZW"
).split(" ");

const regionNames = new Intl.DisplayNames(["pt-BR"], { type: "region" });
const languageNames = new Intl.DisplayNames(["pt-BR"], { type: "language" });

function keep(options: Option[], stored: string): Option[] {
  if (!stored || options.some((option) => option.value === stored)) return options;
  return [{ value: stored, label: stored }, ...options];
}

export function countryOptions(stored: string): Option[] {
  const others = COUNTRY_CODES.filter((code) => code !== "BR")
    .map((code) => ({ value: code, label: regionNames.of(code) ?? code }))
    .sort((a, b) => a.label.localeCompare(b.label, "pt-BR"));
  return keep([{ value: "BR", label: regionNames.of("BR") ?? "Brasil" }, ...others], stored);
}

// Stored as names; the matching projection reads "Inglês" as English.
export const SPOKEN_LANGUAGES = [
  "Português",
  "Inglês",
  "Espanhol",
  "Francês",
  "Alemão",
  "Italiano",
  "Holandês",
  "Japonês",
  "Mandarim",
  "Coreano",
  "Russo",
  "Árabe",
  "Hindi",
  "Libras",
];

export function spokenLanguageOptions(stored: string): Option[] {
  return keep(
    SPOKEN_LANGUAGES.map((name) => ({ value: name, label: name })),
    stored,
  );
}

// Job publication languages are stored as codes.
export const JOB_LANGUAGE_CODES = ["pt-BR", "pt", "en", "es", "fr", "de", "it"];

export function jobLanguageName(code: string): string {
  try {
    return languageNames.of(code) ?? code;
  } catch {
    return code;
  }
}

export function jobLanguageOptions(stored: readonly string[]): Option[] {
  const codes = [...JOB_LANGUAGE_CODES, ...stored.filter((code) => !JOB_LANGUAGE_CODES.includes(code))];
  return codes.map((code) => ({ value: code, label: jobLanguageName(code) }));
}

export function monthOptions(): Option[] {
  const format = new Intl.DateTimeFormat("pt-BR", { month: "long", timeZone: "UTC" });
  return Array.from({ length: 12 }, (_, index) => ({
    value: String(index + 1),
    label: format.format(new Date(Date.UTC(2000, index, 1))),
  }));
}

const TARGET_PRIORITIES: Option[] = [
  { value: "high", label: "Principal" },
  { value: "medium", label: "Também considero" },
];

/** "Principal" and "Também considero"; another stored priority stays available. */
export function targetPriorityOptions(stored: PriorityLevel): Option[] {
  if (TARGET_PRIORITIES.some((option) => option.value === stored)) return TARGET_PRIORITIES;
  return [{ value: stored, label: label(stored) }, ...TARGET_PRIORITIES];
}
