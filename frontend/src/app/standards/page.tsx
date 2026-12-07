"use client";
import { PageHeader } from "@/components/common";
import { StandardsNote, StandardsWorkspace } from "@/components/standards";

export default function StandardsPage() {
  return (
    <>
      <PageHeader title="Project standards"
        description="Review a connected project, see what standards it lacks, and preview the instructions folder a coding agent would follow. This step only reads and previews; nothing is written to your project." />
      <StandardsNote />
      <StandardsWorkspace />
    </>
  );
}
