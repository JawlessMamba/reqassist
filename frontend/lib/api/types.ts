// Friendly names for the generated OpenAPI types (lib/api/schema.d.ts, from `npm run gen:api`).
import type { components } from "./schema";

type S = components["schemas"];

export type Me = S["MeOut"];
export type Usage = S["UsageOut"];
export type Project = S["ProjectOut"];
export type ProjectCreate = S["ProjectCreate"];
export type ProjectUpdate = S["ProjectUpdate"];
export type ProjectStatus = Project["status"];
export type Source = S["SourceOut"];
export type SourceTextCreate = S["SourceTextCreate"];
export type SourceUpdate = S["SourceUpdate"];
export type Run = S["RunOut"];
export type RunMode = Run["mode"];
export type Spec = S["SpecOut"];
export type Overview = S["Overview-Output"];
export type OverviewInput = S["Overview-Input"];
export type Requirement = S["RequirementOut"];
export type RequirementCreate = S["RequirementCreate"];
export type RequirementUpdate = S["RequirementUpdate"];
export type RequirementType = Requirement["type"];
export type NfrCategory = NonNullable<Requirement["nfr_category"]>;
export type Priority = Requirement["priority"];
export type ReviewStatus = Requirement["review_status"];
export type Story = S["StoryOut"];
export type StoryCreate = S["StoryCreate"];
export type StoryUpdate = S["StoryUpdate"];
export type Criterion = S["CriterionOut"];
export type Issue = S["IssueOut"];
export type IssueStatus = Issue["status"];
export type Severity = Issue["severity"];
export type Question = S["QuestionOut"];
export type QuestionUpdate = S["QuestionUpdate"];
export type ExportFormat = "pdf" | "docx" | "md" | "csv" | "json";

export const STAGES = [
  { key: "reading", label: "Reading" },
  { key: "extracting", label: "Extracting" },
  { key: "classifying", label: "Classifying" },
  { key: "quality", label: "Checking quality" },
  { key: "stories", label: "Writing stories" },
  { key: "summarizing", label: "Summarizing" },
] as const;

export const TYPE_LABEL: Record<RequirementType, string> = {
  functional: "Functional",
  non_functional: "Non-functional",
  constraint: "Constraint",
  business_rule: "Business rule",
};

export const PRIORITY_LABEL: Record<Priority, string> = {
  must: "Must",
  should: "Should",
  could: "Could",
  wont: "Won't",
};

export const NFR_CATEGORIES: NfrCategory[] = [
  "performance",
  "security",
  "usability",
  "reliability",
  "availability",
  "scalability",
  "maintainability",
  "portability",
  "compliance",
];

export const LANGUAGE_LABEL: Record<string, string> = {
  english: "English",
  urdu: "Urdu",
  roman_urdu: "Roman Urdu",
  mixed: "Mixed",
  unknown: "Unknown",
};
