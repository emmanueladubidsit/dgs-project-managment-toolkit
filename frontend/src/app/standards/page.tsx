"use client";
import { PageHeader } from "@/components/common";
import { StandardsNote, StandardsWorkspace } from "@/components/standards";

export default function StandardsPage() {
  return (
    <>
      <PageHeader title="Project standards"
        description="Review a connected project, see what standards it lacks, and preview the instructions folder a coding agent would follow. Reviewing and previewing only read; writing happens only after you confirm Apply, and Undo reverses it." />
      <StandardsNote />
      <StandardsWorkspace />
    </>
  );
}
