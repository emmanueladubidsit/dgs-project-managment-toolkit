"use client";
import { ImagePrompt } from "@/components/image-prompt";
import { PageHeader } from "@/components/common";

export default function ImagePromptPage() {
  return (
    <>
      <PageHeader title="Image to prompt"
        description="Turn a screenshot, photo or diagram into text, add your own thoughts and copy a ready-to-use prompt for the AI tool of your choice." />
      <ImagePrompt />
    </>
  );
}
