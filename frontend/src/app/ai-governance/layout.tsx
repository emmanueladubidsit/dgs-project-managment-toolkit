"use client";
import "./ai-governance.css";
import type { ReactNode } from "react";
import { AiGovernanceShell } from "@/components/ai-governance";

export default function AiGovernanceLayout({ children }: { children: ReactNode }) {
  return <AiGovernanceShell>{children}</AiGovernanceShell>;
}
