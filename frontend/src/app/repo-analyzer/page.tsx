"use client";
import { PageHeader } from "@/components/common";
import { AnalysisHistory, NewAnalysisForm, PrivacyNote } from "@/components/repo-analyzer";

export default function RepoAnalyzerPage() {
  return (
    <>
      <PageHeader title="Repository analyzer"
        description="Paste a public GitHub link, or choose a repository you have cloned on this computer, to get its structure, tech stack, a rule-based review and a draft account of what it does and how it could be adopted." />
      <PrivacyNote />
      <NewAnalysisForm />
      <h2 className="mb-2 text-sm font-semibold">History</h2>
      <AnalysisHistory />
    </>
  );
}
