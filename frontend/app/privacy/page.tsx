import type { Metadata } from "next";

import { ContactLink, LegalPage, List, Section } from "@/components/features/legal/LegalPage";

export const metadata: Metadata = { title: "Privacy policy" };

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy policy" updated="14 December 2026">
      <Section title="Who we are">
        <p>
          ReqAssist is a university course project by Muhammad Harmain Ansari. It turns client conversations and
          documents into software requirements. Contact: <ContactLink />.
        </p>
      </Section>

      <Section title="What we collect">
        <List
          items={[
            "Your account: email address and name. If you sign in with Google, we receive your name, email address and profile picture from Google. We never see your Google password.",
            "What you add to projects: pasted text, uploaded documents and voice notes, and the requirements, stories and questions generated from them.",
            "Usage counts: how many analyses you run per day, with token counts and timings, to enforce the free daily limit.",
          ]}
        />
      </Section>

      <Section title="How we use it">
        <List
          items={[
            "To run the analyses you ask for and to show, edit and export the results.",
            "To keep your data private to your account. Other users cannot see your projects.",
            "We do not sell your data, show ads, or use your content to train models.",
          ]}
        />
      </Section>

      <Section title="Who processes it">
        <List
          items={[
            "Supabase stores your account, projects and files (database and private file storage).",
            "Groq runs the AI analysis and voice transcription. Its API terms say API inputs are not used to train models.",
            "Google Gemini is used as a fallback only for projects where you turn confidential mode off. Confidential mode is on by default.",
            "Vercel hosts the website and Render hosts the API.",
          ]}
        />
      </Section>

      <Section title="How long we keep it, and deleting it">
        <p>
          We keep your data until you delete it. Deleting a source or project removes it and its files. Settings →
          Delete account removes your account, every project, every uploaded file and your sign-in. Server logs contain
          ids, sizes and timings only, never the text of your sources.
        </p>
      </Section>

      <Section title="Questions">
        <p>
          Email <ContactLink /> to ask about your data or to have it deleted.
        </p>
      </Section>
    </LegalPage>
  );
}
