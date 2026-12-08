import type { Metadata } from "next";

import { ProjectsPage } from "@/components/features/projects/ProjectsPage";

export const metadata: Metadata = { title: "Projects" };

export default function Page() {
  return <ProjectsPage />;
}
