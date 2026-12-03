"use client";
import { PageHeader } from "@/components/common";
import { DesignSystems } from "@/components/design-systems";

export default function DesignSystemsPage() {
  return (
    <>
      <PageHeader title="Design systems"
        description="Paste a design system written as Markdown. A local, rule-based reader (no AI, no network) turns it into a theme you can check before you keep it." />
      <DesignSystems />
    </>
  );
}
