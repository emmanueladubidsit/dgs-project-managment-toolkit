"use client";
import { PageHeader } from "@/components/common";
import { SystemDesignNote, SystemDesignWorkspace } from "@/components/system-design";

export default function SystemDesignPage() {
  return (
    <>
      <PageHeader title="System design"
        description="See the architecture a project appears to have, what is missing or risky, and the trade-offs behind its choices. Reading only." />
      <SystemDesignNote />
      <SystemDesignWorkspace />
    </>
  );
}
