"use client";
import { AiUsePage } from "@/components/ai-register-use";

export default function AiRegisterUsePage({ params }: { params: Promise<{ id: string }> }) {
  return <AiUsePage params={params} />;
}
