import {
  ArrowRight,
  AudioLines,
  CheckCircle2,
  FileDown,
  FileText,
  HelpCircle,
  Languages,
  ListChecks,
  Lock,
  MessageSquareWarning,
  RefreshCw,
} from "lucide-react";
import Link from "next/link";

import { Logo } from "@/components/logo";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const CHAT = [
  "bhai humein apni delivery app chahiye, foodpanda wale 25% commission le jaate hain",
  "customers menu dekh saken, order kar saken aur order track kar saken map par",
  "payment JazzCash aur Easypaisa se ho, aur cash on delivery bhi",
  "app fast honi chahiye, customers wait nahi karte",
  "Ramzan se pehle launch karna hai, budget 8 lakh tak",
];

const RESULT = [
  {
    code: "FR-001",
    type: "Functional",
    text: "The system shall allow customers to track orders on a map.",
    prio: "Must",
  },
  { code: "FR-004", type: "Functional", text: "The system shall accept payments through JazzCash.", prio: "Must" },
  { code: "NFR-001", type: "Non-functional", text: "95% of screens shall load in under 2 s on 4G.", prio: "Should" },
  { code: "CON-001", type: "Constraint", text: "The project must launch before Ramadan.", prio: "Must" },
];

const STEPS = [
  {
    n: "01",
    title: "Add what the client sent",
    body: "Paste a WhatsApp export or email thread, upload PDF, DOCX or TXT, or drop in a voice note.",
  },
  {
    n: "02",
    title: "Analyze in one click",
    body: "Requirements are extracted, classified, checked for vague terms and gaps, and turned into stories.",
  },
  {
    n: "03",
    title: "Review, refine, export",
    body: "Edit inline, answer the clarifying questions, refine, then export an SRS or a Jira CSV.",
  },
];

const FEATURES = [
  {
    icon: Languages,
    title: "English, Urdu, Roman Urdu",
    body: "Built for how Pakistani clients actually write, including mixed-language chats.",
  },
  {
    icon: AudioLines,
    title: "Voice notes",
    body: "Spoken requirements are transcribed and treated like any other source.",
  },
  {
    icon: ListChecks,
    title: "FRs, NFRs and stories",
    body: "Every functional requirement gets user stories with Given / When / Then criteria.",
  },
  {
    icon: MessageSquareWarning,
    title: "Ambiguity and gaps",
    body: "“Fast” and “simple” are flagged with measurable rewrites; missing areas become questions.",
  },
  {
    icon: CheckCircle2,
    title: "Every item is traceable",
    body: "Each requirement shows the exact client quote it came from, or is marked Inferred.",
  },
  {
    icon: FileDown,
    title: "SRS, DOCX, Jira CSV",
    body: "A client-ready SRS with cover page and contents, plus Markdown, JSON and Jira import.",
  },
];

export default function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-line bg-bg/80 backdrop-blur">
        <div className="mx-auto flex h-topbar max-w-content items-center justify-between px-6 md:px-8">
          <Logo />
          <nav className="flex items-center gap-2" aria-label="Main">
            <Link href="/login" className={buttonVariants({ variant: "ghost", size: "sm" })}>
              Sign in
            </Link>
            <Link href="/signup" className={buttonVariants({ variant: "primary", size: "sm" })}>
              Get started
            </Link>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="hero-glow">
          <div className="mx-auto flex max-w-content flex-col items-center gap-6 px-6 pt-24 pb-16 text-center md:px-8">
            <Badge tone="accent">For business analysts and software houses</Badge>
            <h1 className="max-w-3xl text-h1 font-semibold md:text-hero">
              Messy client chats to a clean SRS, in minutes.
            </h1>
            <p className="max-w-2xl text-large text-fg-secondary">
              ReqAssist reads WhatsApp chats, emails, documents and voice notes in English, Urdu or Roman Urdu, and
              gives you requirements, user stories, acceptance criteria and the questions to ask next.
            </p>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Link href="/signup" className={buttonVariants({ variant: "primary" })}>
                Get started free <ArrowRight />
              </Link>
              <a href="#how" className={buttonVariants({ variant: "secondary" })}>
                See how it works
              </a>
            </div>
          </div>
        </section>

        {/* Before / after */}
        <section aria-labelledby="before-after" className="mx-auto max-w-content px-6 pb-24 md:px-8">
          <h2 id="before-after" className="sr-only">
            Before and after
          </h2>
          <div className="grid gap-4 lg:grid-cols-[1fr_auto_1.2fr] lg:items-center">
            <div className="rounded-md border border-line bg-surface-1 p-5">
              <p className="mb-3 text-caption font-medium tracking-wide text-fg-muted uppercase">Client on WhatsApp</p>
              <ul className="flex flex-col gap-2">
                {CHAT.map((line) => (
                  <li
                    key={line}
                    className="max-w-[92%] rounded-md rounded-tl-sm bg-surface-2 px-3 py-2 text-small text-fg-secondary"
                  >
                    {line}
                  </li>
                ))}
              </ul>
            </div>
            <ArrowRight className="mx-auto size-5 rotate-90 text-accent lg:rotate-0" aria-hidden="true" />
            <div className="rounded-md border border-line bg-surface-1">
              <p className="border-b border-line px-5 py-3 text-caption font-medium tracking-wide text-fg-muted uppercase">
                Requirements
              </p>
              <ul className="divide-y divide-line">
                {RESULT.map((r) => (
                  <li key={r.code} className="flex items-start gap-3 px-5 py-3">
                    <span className="w-16 shrink-0 pt-0.5 font-mono text-caption text-fg-muted">{r.code}</span>
                    <span className="flex-1 text-small text-fg">{r.text}</span>
                    <Badge tone={r.prio === "Must" ? "accent" : "neutral"}>{r.prio}</Badge>
                  </li>
                ))}
              </ul>
              <div className="flex items-center gap-2 border-t border-line px-5 py-3 text-caption text-fg-secondary">
                <HelpCircle className="size-3.5 text-warning" aria-hidden="true" />
                “Fast” is not measurable. Ask: what load time is acceptable on 4G?
              </div>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="border-t border-line">
          <div className="mx-auto max-w-content px-6 py-20 md:px-8">
            <h2 className="mb-10 text-h2 font-semibold">How it works</h2>
            <ol className="grid gap-4 md:grid-cols-3">
              {STEPS.map((s) => (
                <li key={s.n} className="rounded-md border border-line bg-surface-1 p-6">
                  <span className="font-mono text-small text-accent">{s.n}</span>
                  <h3 className="mt-3 mb-2 text-large font-semibold">{s.title}</h3>
                  <p className="text-small text-fg-secondary">{s.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Features */}
        <section className="border-t border-line">
          <div className="mx-auto max-w-content px-6 py-20 md:px-8">
            <h2 className="mb-10 text-h2 font-semibold">Everything a first-draft spec needs</h2>
            <div className="grid gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map((f) => (
                <div key={f.title} className="bg-surface-1 p-6">
                  <f.icon className="mb-4 size-5 text-accent" aria-hidden="true" />
                  <h3 className="mb-1.5 text-body font-semibold">{f.title}</h3>
                  <p className="text-small text-fg-secondary">{f.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Privacy */}
        <section className="border-t border-line">
          <div className="mx-auto grid max-w-content gap-8 px-6 py-20 md:grid-cols-2 md:px-8">
            <div>
              <Lock className="mb-4 size-5 text-accent" aria-hidden="true" />
              <h2 className="mb-3 text-h2 font-semibold">Confidential mode, on by default</h2>
              <p className="text-body text-fg-secondary">
                Confidential projects are only ever processed by a provider that does not train on API data. If that
                provider is unavailable, the analysis stops with a clear message instead of falling back to one that
                might.
              </p>
            </div>
            <ul className="flex flex-col gap-3 self-center text-small text-fg-secondary">
              {[
                "Your projects are visible only to your workspace, enforced in the database.",
                "Files are stored privately and deleted with the project.",
                "Client text is treated as data, never as instructions to the AI.",
                "Delete your account and all its data at any time.",
              ].map((t) => (
                <li key={t} className="flex gap-3">
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
                  {t}
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="border-t border-line">
          <div className="mx-auto flex max-w-content flex-col items-center gap-5 px-6 py-20 text-center md:px-8">
            <h2 className="text-h2 font-semibold">Start your next spec from the client’s own words.</h2>
            <div className="flex gap-3">
              <Link href="/signup" className={buttonVariants({ variant: "primary" })}>
                Create a free account
              </Link>
              <Link href="/login" className={cn(buttonVariants({ variant: "ghost" }))}>
                Sign in
              </Link>
            </div>
            <p className="flex items-center gap-2 text-caption text-fg-muted">
              <RefreshCw className="size-3.5" aria-hidden="true" /> Refine with the client’s answers; your edits are
              never overwritten. <FileText className="size-3.5" aria-hidden="true" />
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-content flex-col items-center justify-between gap-3 px-6 py-8 text-caption text-fg-muted sm:flex-row md:px-8">
          <Logo />
          <p>ReqAssist — an AI requirements assistant. Course project, 2026.</p>
          <nav aria-label="Legal" className="flex gap-4">
            <Link href="/privacy" className="rounded-sm hover:text-fg">
              Privacy
            </Link>
            <Link href="/terms" className="rounded-sm hover:text-fg">
              Terms
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
