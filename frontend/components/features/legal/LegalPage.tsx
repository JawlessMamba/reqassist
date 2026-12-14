import Link from "next/link";
import type { ReactNode } from "react";

import { Logo } from "@/components/logo";

export const CONTACT_EMAIL = "mh.ansari1000@gmail.com";

/** Shared frame for the public privacy and terms pages. */
export function LegalPage({ title, updated, children }: { title: string; updated: string; children: ReactNode }) {
  return (
    <div className="min-h-screen bg-bg">
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-content items-center justify-between px-6 py-4 md:px-8">
          <Logo />
          <Link href="/login" className="rounded-sm text-small text-fg-secondary hover:text-fg">
            Sign in
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-2xl space-y-8 px-6 py-12 md:px-8">
        <div>
          <h1 className="text-h2 font-semibold text-fg">{title}</h1>
          <p className="mt-2 text-small text-fg-muted">Last updated {updated}</p>
        </div>
        {children}
      </main>
    </div>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3 text-body text-fg-secondary">
      <h2 className="text-large font-semibold text-fg">{title}</h2>
      {children}
    </section>
  );
}

export function List({ items }: { items: ReactNode[] }) {
  return (
    <ul className="list-disc space-y-1 pl-5">
      {items.map((item, i) => (
        <li key={i}>{item}</li>
      ))}
    </ul>
  );
}

export function ContactLink() {
  return (
    <a href={`mailto:${CONTACT_EMAIL}`} className="rounded-sm text-accent hover:text-accent-hover">
      {CONTACT_EMAIL}
    </a>
  );
}
