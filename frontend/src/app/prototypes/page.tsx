"use client";
import { PageHeader } from "@/components/common";
import { Prototypes } from "@/components/prototypes";

export default function PrototypesPage() {
  return (
    <>
      <PageHeader title="Prototype builder"
        description="Build a clickable prototype from your design system: pick a starter, arrange components in an outline, preview it safely and download one self-contained HTML file. Nothing is saved until you choose Keep." />
      <Prototypes />
    </>
  );
}
