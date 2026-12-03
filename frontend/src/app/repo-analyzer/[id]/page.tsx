"use client";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { use, useState, type ReactNode } from "react";
import { PageHeader, QueryView } from "@/components/common";
import { CodeMapTab, QuestsTab, QuizTab } from "@/components/code-explorer";
import { AiNoticeBanner, LocalSourceDetails, PrivacyNote, SourceBadge, StatusStepper } from "@/components/repo-analyzer";
import { ReportTab } from "@/components/repo-report";
import { ReviewDownloads, ReviewTab } from "@/components/repo-review";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useRepoAnalysis } from "@/lib/queries-library";
import { analysisName, isLocalSource } from "@/lib/repo-analysis";
import type { RepoAnalysis } from "@/lib/types";
import { useExplorer, type Explorer } from "@/lib/use-explorer";

interface TabContext { explorer: Explorer; showOnMap: (nodeId: string) => void }

// The code map, quests and quiz (ADR 0014) share one explorer state (visited nodes, selection, saving)
// that lives above the tabs. The graph is only fetched once one of those tabs is opened. When the map
// is missing (older analysis) or unavailable, the tab itself says so and gives the reason.
const TABS: { value: string; label: string; render: (a: RepoAnalysis, ctx: TabContext) => ReactNode }[] = [
  { value: "report", label: "Report", render: (a) => <ReportTab analysis={a} /> },
  { value: "map", label: "Code map", render: (a, c) => <CodeMapTab analysisId={a.id} explorer={c.explorer} /> },
  { value: "quests", label: "Quests", render: (_a, c) => <QuestsTab explorer={c.explorer} onShowOnMap={c.showOnMap} /> },
  { value: "quiz", label: "Quiz", render: (a, c) => <QuizTab analysisId={a.id} explorer={c.explorer} /> },
  // ADR 0015: fetched only when opened (the tab content mounts then); never polled.
  { value: "review", label: "Review", render: (a) => <ReviewTab analysis={a} /> },
];

function AnalysisTabs({ analysis }: { analysis: RepoAnalysis }) {
  const [tab, setTab] = useState(TABS[0].value);
  const [explorerOn, setExplorerOn] = useState(false);
  const explorer = useExplorer(analysis.id, explorerOn);
  const open = (value: string) => { setTab(value); if (value !== TABS[0].value) setExplorerOn(true); };
  const showOnMap = (nodeId: string) => { open("map"); explorer.select(nodeId); };
  return (
    <Tabs value={tab} onValueChange={open}>
      <TabsList aria-label="Analysis views">
        {TABS.map((t) => <TabsTrigger key={t.value} value={t.value}>{t.label}</TabsTrigger>)}
      </TabsList>
      {TABS.map((t) => <TabsContent key={t.value} value={t.value} className="mt-4">{t.render(analysis, { explorer, showOnMap })}</TabsContent>)}
    </Tabs>
  );
}

export default function RepoAnalysisPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const q = useRepoAnalysis(id);
  return (
    <>
      <Link href="/repo-analyzer" className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeft className="size-4" aria-hidden /> All analyses
      </Link>
      <QueryView query={q} rows={8}>
        {(a) => (
          <>
            <PageHeader title={analysisName(a)} actions={<ReviewDownloads analysis={a} variant="menu" />}
              description={<>Repository analysis <SourceBadge kind={a.source_kind} /></>} />
            <PrivacyNote />
            {isLocalSource(a) && <LocalSourceDetails path={a.local_path} />}
            {a.ai_notice?.allowed && <AiNoticeBanner notice={a.ai_notice} />}
            <StatusStepper status={a.status} error={a.error} sourceKind={a.source_kind} />
            {a.status === "done" && <AnalysisTabs analysis={a} />}
          </>
        )}
      </QueryView>
    </>
  );
}
