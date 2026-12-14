import type { Metadata } from "next";
import Link from "next/link";

import { ContactLink, LegalPage, List, Section } from "@/components/features/legal/LegalPage";

export const metadata: Metadata = { title: "Terms of service" };

export default function TermsPage() {
  return (
    <LegalPage title="Terms of service" updated="14 December 2026">
      <Section title="The service">
        <p>
          ReqAssist is a free university course project that helps you turn client conversations into software
          requirements. It is provided as is, without any guarantee of availability, accuracy or fitness for a
          particular purpose, and it may change or stop at any time.
        </p>
      </Section>

      <Section title="Your content">
        <List
          items={[
            "You keep all rights to what you upload and to the results generated from it.",
            "Only upload material you are allowed to share, and do not upload anything illegal or harmful.",
            "AI output can be wrong or incomplete. Review every requirement before you rely on it or send it to a client.",
          ]}
        />
      </Section>

      <Section title="Fair use">
        <List
          items={[
            "Each account has a free daily analysis limit so the shared AI quota lasts for everyone.",
            "Do not try to access other users' data, overload the service or get around its limits.",
            "We may suspend accounts that break these terms.",
          ]}
        />
      </Section>

      <Section title="Privacy">
        <p>
          How we handle your data is described in the{" "}
          <Link href="/privacy" className="rounded-sm text-accent hover:text-accent-hover">
            privacy policy
          </Link>
          .
        </p>
      </Section>

      <Section title="Contact">
        <p>
          Questions: <ContactLink />.
        </p>
      </Section>
    </LegalPage>
  );
}
