"use client";
// Data hooks for Knowledge, Methodologies, Documents and Voice.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "./api";
import { useAction } from "./queries";
import { isActive, pollInterval } from "./repo-analysis";
import type {
  CodeGraph, ExplorerProgress, QuizAnswerResult,
  AddedProject, ApproveEdits, BatchResult, ClaudeSettings, Discovery, ProjectsFolder, TrackerRefresh,
  ClaudeSetup, CodeEvent, Connection, Adoption, CategoryTemplate, DocumentRoot, KnowledgeDetail, KnowledgeItem, KnowledgeVersion, MethodologyDetail,
  MethodologySummary, ProjectDeliverable, RepoAnalysis, RepoAnalysisSummary, RepoCreateInput, RepoReview, ProjectDocument, ScannedFile, SearchHit, Suggestion, VoiceNote, VoiceStatus,
} from "./types";

type Q = Record<string, string | boolean | string[] | undefined>;

// ---------------------------------------------------------------- search
export const useSearch = (q: string) =>
  useQuery({ queryKey: ["search", q], queryFn: () => api<SearchHit[]>("/search", { query: { q } }), enabled: q.trim().length >= 2 });

// ---------------------------------------------------------------- knowledge
export const useKnowledgeTemplates = () =>
  useQuery({ queryKey: ["knowledge-templates"], queryFn: () => api<CategoryTemplate[]>("/knowledge/templates"), staleTime: Infinity });
export const useKnowledgeList = (query: Q = {}) =>
  useQuery({ queryKey: ["knowledge", query], queryFn: () => api<KnowledgeItem[]>("/knowledge", { query }) });
export const useKnowledge = (id: string) =>
  useQuery({ queryKey: ["knowledge-item", id], queryFn: () => api<KnowledgeDetail>(`/knowledge/${id}`) });
export const useKnowledgeVersions = (id: string) =>
  useQuery({ queryKey: ["knowledge-versions", id], queryFn: () => api<KnowledgeVersion[]>(`/knowledge/${id}/versions`) });

type KInput = Partial<Omit<KnowledgeItem, "id" | "projects">> & { origin_project_id?: string | null; change_note?: string };
export const useCreateKnowledge = () =>
  useAction((body: KInput) => api<KnowledgeDetail>("/knowledge", { method: "POST", body }), { success: "Knowledge saved." });
export const useUpdateKnowledge = (id: string) =>
  useAction((body: KInput) => api<KnowledgeDetail>(`/knowledge/${id}`, { method: "PATCH", body }), { success: "Knowledge saved." });
export const useKnowledgeAction = (id: string) =>
  useAction(({ path, method = "POST", body, query }: { path: string; method?: string; body?: unknown; query?: Q }) =>
    api<KnowledgeDetail>(`/knowledge/${id}${path}`, { method, body, query: query as never }));
export const useDeleteKnowledge = () =>
  useAction((id: string) => api<void>(`/knowledge/${id}`, { method: "DELETE", query: { confirm: true } }), { success: "Knowledge deleted." });
export const useDeleteRelation = () =>
  useAction((id: string) => api<void>(`/knowledge/relations/${id}`, { method: "DELETE" }));
export const usePromoteWorkLog = () =>
  useAction((logId: string) => api<KnowledgeDetail>(`/knowledge/from-work-log/${logId}`, { method: "POST" }),
    { success: "Saved to Knowledge & Research as a draft." });

// ---------------------------------------------------------------- methodologies
export const useMethodologies = (query: Q = {}) =>
  useQuery({ queryKey: ["methodologies", query], queryFn: () => api<MethodologySummary[]>("/methodologies", { query }) });
export const useMethodology = (id: string) =>
  useQuery({ queryKey: ["methodology", id], queryFn: () => api<MethodologyDetail>(`/methodologies/${id}`), enabled: !!id });
export const useMethodologyVersions = (id: string) =>
  useQuery({ queryKey: ["methodology-versions", id], queryFn: () => api<KnowledgeVersion[]>(`/methodologies/${id}/versions`) });
export const useCreateMethodology = () =>
  useAction((body: Record<string, unknown>) => api<MethodologyDetail>("/methodologies", { method: "POST", body }), { success: "Methodology created." });
export const useMethodologyAction = (id: string) =>
  useAction(({ path = "", method = "POST", body, query, success }: { path?: string; method?: string; body?: unknown; query?: Q; success?: string }) =>
    api<MethodologyDetail>(`/methodologies/${id}${path}`, { method, body, query: query as never }).then((r) => {
      if (success) toast.success(success);
      return r;
    }));
export const useFromProject = () =>
  useAction(({ projectId, ...body }: { projectId: string; name: string; kind: string }) =>
    api<MethodologyDetail>(`/methodologies/from-project/${projectId}`, { method: "POST", body }), { success: "Draft created from the project." });
export const useAdoptions = (projectId: string) =>
  useQuery({ queryKey: ["adoptions", projectId], queryFn: () => api<Adoption[]>(`/projects/${projectId}/methodologies`) });
export const useAdopt = () =>
  useAction(({ projectId, ...body }: { projectId: string; methodology_id: string; stage_ids: string[] | null; create_milestones: boolean; create_tasks: boolean; start_date: string | null }) =>
    api<Adoption>(`/projects/${projectId}/methodologies`, { method: "POST", body }),
    { success: (a) => `Adopted: ${a.milestones_created} milestone(s) and ${a.tasks_created} task(s) created.` });
export const useUpdateProjectDeliverable = () =>
  useAction(({ id, ...body }: Partial<ProjectDeliverable> & { id: string }) =>
    api<ProjectDeliverable>(`/project-deliverables/${id}`, { method: "PATCH", body }));
export const useRemoveAdoption = () =>
  useAction((id: string) => api<void>(`/project-methodologies/${id}`, { method: "DELETE" }), { success: "Adoption removed. Its tasks were kept." });

// ---------------------------------------------------------------- documents
export const useDocumentRoots = () => useQuery({ queryKey: ["document-roots"], queryFn: () => api<DocumentRoot[]>("/document-roots") });
export const useDocuments = (query: Q = {}) =>
  useQuery({ queryKey: ["documents", query], queryFn: () => api<ProjectDocument[]>("/documents", { query }) });
export const useDocument = (id: string | null) =>
  useQuery({ queryKey: ["document", id], queryFn: () => api<ProjectDocument>(`/documents/${id}`), enabled: !!id });
export const usePreview = (id: string | null, enabled: boolean) =>
  useQuery({ queryKey: ["preview", id], queryFn: () => api<{ text: string }>(`/documents/${id}/preview`), enabled: !!id && enabled, retry: false });
export const useRegisterRoot = () =>
  useAction((body: { name: string; path: string; project_id: string | null }) => api<DocumentRoot>("/document-roots", { method: "POST", body }),
    { success: "Folder registered (read-only)." });
export const useRemoveRoot = () =>
  useAction((id: string) => api<void>(`/document-roots/${id}`, { method: "DELETE", query: { confirm: true } }),
    { success: "Folder removed from the index. Your files were not touched." });
export function useScan() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (rootId: string) => api<{ files: ScannedFile[]; truncated: boolean; skipped_note: string }>(`/document-roots/${rootId}/scan`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["document-roots"] }),
    onError: (e) => toast.error(errorMessage(e)),
  });
}
export const useRegisterFiles = () =>
  useAction(({ rootId, ...body }: { rootId: string; paths: string[]; project_id: string | null }) =>
    api<ProjectDocument[]>(`/document-roots/${rootId}/register`, { method: "POST", body }),
    { success: (r) => `${r.length} document(s) indexed.` });
export const useCreateDocument = () =>
  useAction((body: Partial<ProjectDocument>) => api<ProjectDocument>("/documents", { method: "POST", body }), { success: "Document added." });
export const useUpdateDocument = () =>
  useAction(({ id, ...body }: Partial<ProjectDocument> & { id: string }) => api<ProjectDocument>(`/documents/${id}`, { method: "PATCH", body }), { success: "Document saved." });
export const useDocumentAction = () =>
  useAction(({ id, path, method = "POST", body }: { id: string; path: string; method?: string; body?: unknown }) =>
    api<ProjectDocument>(`/documents/${id}${path}`, { method, body }));
export const useDeleteDocument = () =>
  useAction((id: string) => api<void>(`/documents/${id}`, { method: "DELETE" }), { success: "Record removed. The file itself was not touched." });

// ---------------------------------------------------------------- voice
export const useVoiceStatus = () => useQuery({ queryKey: ["voice-status"], queryFn: () => api<VoiceStatus>("/voice/status") });
export const useVoiceNotes = () => useQuery({ queryKey: ["voice-notes"], queryFn: () => api<VoiceNote[]>("/voice/notes") });
export const useVoiceNote = (id: string) => useQuery({ queryKey: ["voice-note", id], queryFn: () => api<VoiceNote>(`/voice/notes/${id}`) });
export const useSuggestions = (query: Q) =>
  useQuery({ queryKey: ["suggestions", query], queryFn: () => api<Suggestion[]>("/suggestions", { query }) });

export function useUploadRecording() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ blob, title, projectId }: { blob: Blob; title: string; projectId: string | null }) => {
      const form = new FormData();
      const ext = blob.type.includes("mp4") ? "m4a" : blob.type.includes("ogg") ? "ogg" : "webm";
      form.append("audio", blob, `recording.${ext}`);
      form.append("title", title);
      if (projectId) form.append("project_id", projectId);
      const res = await fetch("/api/voice/notes", { method: "POST", body: form });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error(data?.error?.message ?? "The recording could not be uploaded.");
      return data as VoiceNote;
    },
    onSuccess: () => { qc.invalidateQueries(); toast.success("Transcribed."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
}
export const useCreateTextNote = () =>
  useAction((body: { title: string; text: string; project_id: string | null }) => api<VoiceNote>("/voice/notes/text", { method: "POST", body }), { success: "Note saved." });
export const useUpdateVoiceNote = (id: string) =>
  useAction((body: Partial<VoiceNote>) => api<VoiceNote>(`/voice/notes/${id}`, { method: "PATCH", body }), { success: "Saved." });
export const useDeleteVoiceNote = () =>
  useAction((id: string) => api<void>(`/voice/notes/${id}`, { method: "DELETE" }), { success: "Note deleted." });
export const useDeleteAudio = (id: string) =>
  useAction(() => api<VoiceNote>(`/voice/notes/${id}/audio`, { method: "DELETE" }), { success: "Recording deleted." });
export const useTransform = (id: string) =>
  useMutation({
    mutationFn: (body: { output: string; text?: string }) =>
      api<{ output: string; label: string; text: string | null; needs_ai: boolean; message: string | null }>(`/voice/notes/${id}/transform`, { method: "POST", body }),
    onError: (e) => toast.error(errorMessage(e)),
  });
export const useSaveAsUpdate = (id: string) =>
  useAction((body: { kind: string; entry_date: string; text: string }) => api<{ work_log_id: string }>(`/voice/notes/${id}/save-as-update`, { method: "POST", body }),
    { success: "Recorded as an update." });
export const useExtractSuggestions = (id: string) =>
  useAction(() => api<Suggestion[]>(`/voice/notes/${id}/suggestions`, { method: "POST" }),
    { success: (r) => (r.length ? `${r.length} suggestion(s) to review.` : "No new suggestions found.") });
export const useSuggestionAction = () =>
  useAction(({ id, action, body }: { id: string; action: "approve" | "reject" | "defer" | "edit"; body?: unknown }) =>
    action === "edit"
      ? api<Suggestion>(`/suggestions/${id}`, { method: "PATCH", body })
      : api<Suggestion>(`/suggestions/${id}/${action}`, { method: "POST", body: body ?? {} }));

// ---------------------------------------------------------------- connected codebases & Claude
export const useConnection = (projectId: string) =>
  useQuery({ queryKey: ["connection", projectId], queryFn: () => api<Connection | null>(`/projects/${projectId}/connection`) });
export const useCodeEvents = (projectId: string, enabled: boolean) =>
  useQuery({ queryKey: ["code-events", projectId], queryFn: () => api<CodeEvent[]>(`/projects/${projectId}/code-events`), enabled, refetchInterval: 30_000 });
export const useConnect = (projectId: string) =>
  useAction((body: { path: string; accept_claude: boolean; auto_sync: boolean; progress_patterns?: string[] }) =>
    api<Connection>(`/projects/${projectId}/connection`, { method: "PUT", body }), { success: "Folder connected and synced (read-only)." });
export const useDisconnect = (projectId: string) =>
  useAction(() => api<void>(`/projects/${projectId}/connection`, { method: "DELETE" }), { success: "Folder disconnected. Your files were not touched." });
export const useSyncNow = (projectId: string) =>
  useAction(() => api<{ new_commits: number; suggestions: number; uncommitted_changes: number; files_changed: number }>(`/projects/${projectId}/sync`, { method: "POST" }),
    { success: (r) => `Synced: ${r.new_commits} new commit(s), ${r.suggestions} suggestion(s).` });
export const useSaveEventAsUpdate = () =>
  useAction((id: string) => api<{ work_log_id: string }>(`/code-events/${id}/save-as-update`, { method: "POST" }), { success: "Recorded as a progress update." });
// ---------------------------------------------------------------- project tracker & discovery (ADR 0010)
export const useRefreshTracker = (projectId: string) =>
  useAction(() => api<TrackerRefresh>(`/projects/${projectId}/tracker/refresh`, { method: "POST" }), {
    success: (r) => {
      const code = [
        r.new_commits ? `${r.new_commits} new commit(s)` : "",
        r.files_changed ? `${r.files_changed} edited file(s)` : "",
      ].filter(Boolean).join(", ");
      const n = r.milestones + r.tasks + r.updates + r.work_logs;
      const tracker = !r.file
        ? "no tracker file found"
        : n ? `${n} new tracker item(s) to review` : "tracker file unchanged";
      return `Code: ${code || "no new changes"}. Tracker: ${tracker}.`;
    },
  });
export const useApproveBatch = () =>
  useAction((items: ({ id: string } & ApproveEdits)[]) => api<BatchResult>("/suggestions/approve-batch", { method: "POST", body: { items } }), {
    success: (r) => (r.failed ? `Approved ${r.approved}; ${r.failed} need your attention.` : `Approved ${r.approved}.`),
  });
export const useProjectsFolder = () => useQuery({ queryKey: ["projects-folder"], queryFn: () => api<ProjectsFolder>("/settings/projects") });
export const useSaveProjectsFolder = () =>
  useAction((body: { root: string; create?: boolean }) => api<ProjectsFolder>("/settings/projects", { method: "PUT", body }), { success: "Projects folder saved." });
export const useDiscovery = (enabled: boolean) =>
  useQuery({ queryKey: ["project-discovery"], queryFn: () => api<Discovery>("/project-discovery"), enabled });
export const useAddDiscovered = () =>
  useAction((body: { path: string; name?: string }) => api<AddedProject>("/project-discovery/add", { method: "POST", body }), {
    success: (r) => `“${r.name}” added and connected${r.pending ? ` — ${r.pending} tracker item(s) to review` : ""}.`,
  });
export const useStartProject = () =>
  useAction((body: { name: string; folder_name?: string; description?: string }) => api<AddedProject>("/project-discovery/start", { method: "POST", body }), {
    success: (r) => `“${r.name}” created with a tracker and CLAUDE.md.`,
  });
export const useTrackerInstructions = () =>
  useQuery({ queryKey: ["tracker-instructions"], queryFn: () => api<{ claude_md: string; tracker_dir: string }>("/tracker/instructions"), staleTime: Infinity });
export const useClaudeSettings = () => useQuery({ queryKey: ["claude-settings"], queryFn: () => api<ClaudeSettings>("/claude/settings") });
export const useSaveClaudeSettings = () =>
  useAction((body: Partial<ClaudeSettings>) => api<ClaudeSettings>("/claude/settings", { method: "PUT", body }).then((r) => ({ r, body })),
    { success: ({ r, body }) => body.allow_file_writes !== undefined
      ? (r.allow_file_writes ? "The browser extension may now write files (after your preview)." : "File writes from the browser extension are switched off.")
      : (r.allow_outbound ? "Claude Code may now read workspace tasks." : "Workspace tasks are no longer shared with Claude Code.") });
export const useClaudeSetup = () => useQuery({ queryKey: ["claude-setup"], queryFn: () => api<ClaudeSetup>("/claude/setup"), staleTime: Infinity });
export const usePrivacyNames = () => useQuery({ queryKey: ["privacy-names"], queryFn: () => api<{ name: string; replacement: string }[]>("/privacy/names") });
export const useSavePrivacyNames = () =>
  useAction((body: { name: string; replacement: string }[]) => api<unknown>("/privacy/names", { method: "PUT", body }), { success: "Privacy rules saved." });

// ---------------------------------------------------------------- repository analyzer (ADR 0013)
export const useRepoAnalyses = () =>
  useQuery({
    queryKey: ["repo-analyses"],
    queryFn: () => api<RepoAnalysisSummary[]>("/repo-analyses"),
    // keep the list's status chips fresh while anything is still running
    refetchInterval: (q) => (q.state.data?.some((a) => isActive(a.status)) ? 3000 : false),
  });
export const useRepoAnalysis = (id: string) =>
  useQuery({
    queryKey: ["repo-analysis", id],
    queryFn: () => api<RepoAnalysis>(`/repo-analyses/${id}`),
    enabled: !!id,
    refetchInterval: (q) => pollInterval(q.state.data?.status),
  });
export const useCreateRepoAnalysis = () =>
  useAction((body: RepoCreateInput) => api<RepoAnalysis>("/repo-analyses", { method: "POST", body }),
    { success: "Analysis started.", silent: true });
/** The review is fetched only when its tab is first opened (`enabled`), and never polled. */
export const useRepoReview = (id: string, enabled = true) =>
  useQuery({
    queryKey: ["repo-review", id],
    queryFn: () => api<RepoReview>(`/repo-analyses/${id}/review`),
    enabled: enabled && !!id,
    refetchOnWindowFocus: false,
  });
export const useWaiveFinding = (analysisId: string) =>
  useAction(({ key, reason, owner }: { key: string; reason: string; owner: string }) =>
    api<unknown>(`/repo-analyses/${analysisId}/review/findings/${key}/waiver`, { method: "PUT", body: { reason, owner: owner.trim() || null } }),
    { success: "Finding waived." });
export const useUnwaiveFinding = (analysisId: string) =>
  useAction((key: string) => api<unknown>(`/repo-analyses/${analysisId}/review/findings/${key}/waiver`, { method: "DELETE" }),
    { success: "Waiver removed." });
export const useDeleteRepoAnalysis = () =>
  useAction((id: string) => api<void>(`/repo-analyses/${id}`, { method: "DELETE" }),
    { success: "Analysis deleted.", silent: true });
export const usePasteRepoAnswer = (id: string) =>
  useAction((manual_response: string) =>
    api<RepoAnalysis>(`/repo-analyses/${id}/paste`, { method: "POST", body: { manual_response } }),
    { success: "Answer recorded as an AI draft awaiting review.", silent: true });

// ---------------------------------------------------------------- code map explorer (ADR 0014)
// The graph is large and does not change while you look at it, so it is fetched once and never polled.
export const repoGraphKey = (id: string) => ["repo-graph", id] as const;
export const repoProgressKey = (id: string) => ["repo-progress", id] as const;

export const useRepoGraph = (id: string, enabled = true) =>
  useQuery({
    queryKey: repoGraphKey(id),
    queryFn: () => api<CodeGraph>(`/repo-analyses/${id}/graph`),
    enabled: enabled && !!id,
    staleTime: Infinity, refetchOnWindowFocus: false, refetchInterval: false, retry: false,
  });
export const useRepoProgress = (id: string, enabled = true) =>
  useQuery({
    queryKey: repoProgressKey(id),
    queryFn: () => api<ExplorerProgress>(`/repo-analyses/${id}/progress`),
    enabled: enabled && !!id,
    staleTime: Infinity, refetchOnWindowFocus: false, refetchInterval: false, retry: false,
  });
/** Replaces the saved visited list. The server answers with XP, level and quest steps; the cache keeps that view. */
export const useSaveRepoProgress = (id: string) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (visited: string[]) =>
      api<ExplorerProgress>(`/repo-analyses/${id}/progress`, { method: "PUT", body: { visited } }),
    onSuccess: (data) => qc.setQueryData(repoProgressKey(id), data),
  });
};
export const useAnswerQuiz = (id: string) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ qid, choice }: { qid: string; choice: number }) =>
      api<QuizAnswerResult>(`/repo-analyses/${id}/quiz/${encodeURIComponent(qid)}/answer`, { method: "POST", body: { choice } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: repoProgressKey(id) }), // XP is recomputed on the server
  });
};
export const usePasteExplanations = (id: string) =>
  useAction((manual_response: string) =>
    api<{ ai: unknown }>(`/repo-analyses/${id}/explanations/paste`, { method: "POST", body: { manual_response } }),
    { success: "Explanations recorded as AI drafts awaiting review.", silent: true });
