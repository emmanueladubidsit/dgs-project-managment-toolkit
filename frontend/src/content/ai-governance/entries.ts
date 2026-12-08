// Reference library entries (ADR 0022, slice 1). Every entry is a summary in our own words of one chapter of the
// "AI Capability Governance" playbook by cyberdudeuk (CC BY 4.0), with attribution. Not official guidance.
// To add or change an entry, follow the steps on the Credits page.
import type { Block, EntryLink, Group, Level, LibraryEntry } from "./types";

export const PLAYBOOK_URL = "https://cyberdudeuk.github.io/ai-capability-governance/";
export const LAUNCHPAD_URL = "https://cyberdudeuk.github.io/";
export const PLAYBOOK_VERSION = "3.4.0";
export const DATE_READ = "December 2026";
export const LICENCE = "CC BY 4.0";

const p = (text: string): Block => ({ type: "paragraph", text });
const ul = (items: string[], heading?: string): Block => ({ type: "list", heading, items });
const table = (caption: string, columns: string[], rows: string[][]): Block => ({ type: "table", caption, columns, rows });

export function attributionFor(chapter: string): string {
  return `Adapted from "${chapter}" in the AI Capability Governance playbook by cyberdudeuk (CC BY 4.0). Changes: summarised and restated. Not official guidance.`;
}

interface Spec {
  id: string; chapter: string; title?: string; group: Group; level: Level; illustrative?: boolean;
  evidenceGrade?: string; summary: Block[]; useItHere: string;
}
function entry(s: Spec): LibraryEntry {
  return {
    id: s.id, title: s.title ?? s.chapter, group: s.group, level: s.level, illustrative: s.illustrative ?? false,
    evidenceGrade: s.evidenceGrade, summary: s.summary, useItHere: s.useItHere,
    source: { title: "AI Capability Governance playbook", url: PLAYBOOK_URL, chapter: s.chapter },
    licence: LICENCE, version: PLAYBOOK_VERSION, dateRead: DATE_READ, attribution: attributionFor(s.chapter),
  };
}

const CHAPTER_ENTRIES: LibraryEntry[] = [
  entry({
    id: "can-i-use-ai", chapter: "Can I use AI for this?", title: "Can I use AI for this? A first sort",
    group: "Decide", level: "Beginner",
    summary: [
      p("The playbook begins with the task rather than the product. How much care a use needs depends on what the AI can see, produce and do, not on which company built it. Five quick questions give a first sort. It is a routing aid, not an approval."),
      ul([
        "Would the result decide, or directly alter, someone's rights, safety or access to a service?",
        "Does the work involve personal data or officially sensitive material?",
        "Can the AI act, run on a timetable or chain several steps without you present?",
        "Does an already-approved tool cover this job?",
        "Could an ordinary rule, form or automation do it dependably?",
      ], "Five questions (\"not sure\" is a valid answer)"),
      p("Any route other than an approved tool ends in a recorded use case."),
      ul([
        "Generative output is fluent and can be wrong, so check it in proportion to the stakes.",
        "One product may use several models and may swap them without changing its name.",
        "Anything the tool can reach can be surfaced, including titles and file names.",
        "An agent that takes actions moves the risk boundary.",
        "Oversight only works when the reviewer has the skill, the evidence and the authority to stop the work.",
        "The same model reached by a different route is a different thing to govern.",
      ], "Six things to know first"),
    ],
    useItHere: "Put these five questions to any new AI use in this workspace before relying on it, for example a Claude Code agent working on a project or an image sent to an outside vision service. The optional assistant only suggests, which is why question 3 usually answers itself.",
  }),
  entry({
    id: "evidence-before-assertion", chapter: "Evidence before assertion",
    group: "Decide", level: "Intermediate",
    summary: [
      p("Reported benefits of AI assistants vary widely, and the playbook argues the spread mostly reflects how each study was designed rather than which tool was used. Self-reported surveys give the highest figures, comparison-group studies sit in the middle, and a small pilot with no baseline shows the least. So it advises never averaging such numbers and always asking how a figure was measured."),
      p("It lists four things that stop a pilot becoming a governed service:"),
      ul([
        "Permissions that were never tidied, so the AI exposes what users could already reach.",
        "No inventory of agents.",
        "Costs that depend on how a builder designs a feature, so they are hard to predict.",
        "Human effort for redesign, support and checking that nobody has funded.",
      ]),
      p("For coding assistants it reports both a large claimed saving in one trial and a measured slowdown for experienced developers on mature code, while those developers still felt faster. Self-assessment is unreliable in both directions. The playbook also records contrary evidence deliberately and warns that an AI-written research draft can hide references that look right but cannot be verified."),
      table("Evidence labels", ["Label", "Meaning"], [
        ["Verified fact", "Supported by official or primary sources"],
        ["Organisation-reported", "Reported by the body itself, not independently measured"],
        ["Supplier claim", "Reliable for product terms, interested for value"],
        ["Interpretation", "A judgement drawn from cited evidence"],
        ["Recommendation", "A proposed action, not established practice"],
        ["Unresolved", "Evidence incomplete or conflicting"],
      ]),
    ],
    useItHere: "The register planned in this ADR uses these same six labels so a guess is never shown as a fact. Treat anything the assistant or a prototype AI draft tells you as a hypothesis until you have checked it.",
  }),
  entry({
    id: "capability-classes", chapter: "Capability classes",
    group: "Design and build", level: "Beginner",
    summary: [
      p("There are three ways of using the same models, and each fails differently, so name the class before choosing controls. Most real deployments mix all three."),
      table("The three classes", ["", "Generative", "Agentic", "Declarative"], [
        ["What you supply", "A prompt and sources", "A goal, tools and authority", "Instructions, sources and constraints as configuration"],
        ["Who picks the path", "The person", "The agent, inside guardrails", "The platform, inside the declaration"],
        ["What changes", "Nothing until someone acts", "Systems and records directly", "Whatever the declaration allows"],
        ["Typical failure", "Wrong content is believed", "A wrong action is taken", "A wrong specification is running"],
        ["Controls that matter", "Quality checks, provenance, review", "Least privilege, approval gates, logs, rollback", "Version control, a named owner, change review, regression tests"],
      ]),
      p("Three questions pick the class: does it change anything outside the conversation, who decides the steps, and can its effects be undone without a person. The class sets which controls matter most; it does not decide whether the work is allowed."),
      p("In a mixed system, the declaration is the artefact under change control, the model drafts and reasons inside its limits, and only declared actions may run, each with its permission and audit trail. Record the class beside the purpose and authority."),
    ],
    useItHere: "AI drafts in the prototype builder and the assistant are generative: the risk is accepting wrong text. A Claude Code agent that edits files on a project is agentic: the risk is scope and reversibility. Agent instruction files such as CLAUDE.md are declarative, so review them like code.",
  }),
  entry({
    id: "criticality-and-gates", chapter: "Criticality & gates",
    group: "Assure and govern", level: "Intermediate", illustrative: true,
    summary: [
      p("The playbook scores an AI use on ten dimensions, each from 1 (very low) to 5 (very high), and the total sets how much governance it needs. Scores should always be shown with reasons, never as a bare grade."),
      ul(["Usage and adoption", "Audience and reach", "Business impact", "Decision impact", "Data and information", "Autonomy", "Irreversibility", "Integration and dependencies", "Risk and compliance", "Public consequence"], "The ten dimensions"),
      table("Total score to tier", ["Total", "Tier", "Governance"], [
        ["12 to 20", "Low", "Monitor, light governance, accountable owner"],
        ["21 to 30", "Moderate", "Standard governance, regular reviews and quality checks"],
        ["31 to 40", "High", "Stronger assurance and monitoring, human oversight required"],
        ["41 to 50", "Very high", "Enterprise-level governance, audit and continuity"],
      ]),
      p("Reminders: heavy use is not the same as high criticality, light use can still be business critical, reassess when things change, and when unsure apply the stricter level. Use the lowest tier that achieves the outcome. Oversight follows a chain from source owner through agent owner, reviewer, decision-maker and service owner to independent audit and redress, with named people at each step."),
    ],
    useItHere: "This is the scoring method slice 2 of the register will use. The bands come from a UK public-sector playbook and are an illustrative starting point; they are not a standard for your own organisation, which may re-band them.",
  }),
  entry({
    id: "assurance-tiers", chapter: "Assurance tiers",
    group: "Assure and govern", level: "Advanced", illustrative: true,
    summary: [
      p("The playbook offers two illustrative tools, both meant to be checked against evidence rather than used to score named bodies. One is a seven-stage maturity model for organisations. The other is six assurance tiers for agents, where the controls grow as autonomy grows. Too much control stalls adoption; too little leaves hidden exposure."),
      table("Six agent tiers", ["Tier", "Kind of agent", "Controls to expect"], [
        ["1", "Personal assistant for one accountable user", "Acceptable-use rules, tidy permissions, human checking, retention guidance"],
        ["2", "Personal or team agent", "A registered owner, approved sources, test prompts, a sharing gate"],
        ["3", "Reusable departmental agent", "Several named owners, service level, change control, retirement plan"],
        ["4", "Operational agent acting on records or systems", "Its own identity, least privilege, action logs, rollback, monitoring"],
        ["5", "Agent affecting rights, access or safety", "Impact and equality assessments, transparency, redress, independent assurance"],
        ["6", "Autonomous or multi-agent", "Sandbox, short-lived credentials, a kill switch, behaviour monitoring"],
      ]),
      p("A two-question tier finder sets the tier at intake: what may the agent do without asking, and what can be undone if it goes wrong. For the maturity model, collect evidence of named owners, repeatable gates and measured outcomes, not just licences bought. It looks across leadership, people, technology, data, security, suppliers, finance and shared learning."),
    ],
    useItHere: "A Claude Code agent allowed to edit and run commands on a project sits around tier 4 on this scale, so the permission rules and logs in this workspace matter more than for a read-only suggestion feature.",
  }),
  entry({
    id: "autonomy-boundaries", chapter: "Autonomy boundaries",
    group: "Operate and oversee", level: "Intermediate",
    summary: [
      p("Autonomy is something you grant deliberately, not a default. The playbook uses six levels from low to high autonomy, and names the human role at each level so oversight is never merely implied. Level 2, for example, is \"recommend\": the agent suggests options or drafts and the user reviews and decides."),
      ul(["Low risk to people", "Outcomes that can be reversed", "Good quality data", "Clear objectives", "Strong monitoring"], "Factors that allow more autonomy"),
      ul(["High impact or risk", "Outcomes that cannot be undone", "Sensitive data", "Uncertain surroundings", "Weak monitoring"], "Factors that call for less"),
      p("Other things to weigh are legal exposure, data sensitivity, complexity, how often it runs and public trust."),
      p("Guardrails stay on at every level, and there should be ways to escalate and override. The playbook counts these as a tick-list, for example seven guardrails and four override controls, and wants named owners, clear responsibility for decisions and traceable actions."),
      p("The rule of thumb: raise autonomy only when the value outweighs the risk, the controls are working and a human can step in."),
    ],
    useItHere: "In this workspace AI suggests and you decide, which is the recommend level. If you give a coding agent wider permissions on a project, treat that as moving up a level and tick off the guardrails first.",
  }),
  entry({
    id: "oversight-principles", chapter: "Human oversight principles",
    group: "Operate and oversee", level: "Intermediate", evidenceGrade: "Proposed",
    summary: [
      p("This chapter sets out ten principles for keeping people in charge of AI-assisted work. The playbook grades every one as a design proposal for review, not policy or established practice. Its main message is that oversight is a skill to build and measure, not a box to tick."),
      ul([
        "The human directs and the AI works inside bounds the person sets.",
        "Match control strength to consequence: assist, recommend or determine.",
        "Attention is limited, so reduce what reaches a person through triage and risk-based friction.",
        "Measure whether oversight works; attendance at training is not evidence.",
        "Measure the system in aggregate, never individual people.",
        "Proven oversight is what justifies giving the AI more freedom.",
        "Verify, never fabricate: label anything modelled, estimated or unconfirmed.",
        "Using AI to compensate for a barrier is assistive; using it to replace judgement you could form invites skill loss.",
        "Disclose AI help at a level that fits the audience.",
        "Say in advance what evidence would change your mind.",
      ], "The ten principles, paraphrased"),
    ],
    useItHere: "Principles 7 and 9 apply directly: label AI drafts as drafts, and keep your own structure and final choices when you use the assistant or the prototype builder's AI drafts.",
  }),
  entry({
    id: "oversight-controls", chapter: "Oversight controls",
    group: "Operate and oversee", level: "Advanced", evidenceGrade: "Proposed",
    summary: [
      p("This chapter of the playbook catalogues thirty oversight controls. The text available when this library was prepared contained only the introduction, so this entry describes the way the catalogue is organised and does not reproduce the controls themselves."),
      p("Each control is placed on three axes:"),
      ul([
        "The layer: who applies the control.",
        "The purpose: whether it prevents a problem, detects one, or helps recover.",
        "The weakest kind of deployment it suits: assist, recommend or determine.",
      ]),
      p("Like the principles, the controls are design proposals for review and are not presented as policy or established practice. Reading the original chapter is the way to see the individual controls."),
      p("A sensible way to use that structure is to ask, for any AI use, which controls are missing from each of the three purposes. A use with plenty of preventive controls but nothing that detects or recovers is thinner than it looks."),
    ],
    useItHere: "Until the original chapter is read in full, use the prevent, detect and recover split as a checklist prompt when you review an AI use here.",
  }),
  entry({
    id: "verifying-ai-work", chapter: "Verifying AI-assisted work",
    group: "Operate and oversee", level: "Intermediate", evidenceGrade: "Proposed",
    summary: [
      p("This chapter covers checking AI-assisted research, analysis and documents before anyone relies on them. The text available for this library gave the headings of its practices (evidence handling, security and privacy, delivery and a self-check pattern) and three failure patterns, which are the parts summarised here."),
      ul([
        "Hidden data travelling with a file: a spreadsheet or extra tab carries more personal data than the sender realised, because the handling label stayed behind in a register. The playbook cites two public incidents, one military and one police.",
        "Synthetic data presented as real: an assistant described invented events as genuine output, and an early draft of a tool repeated it. Anything generated must be labelled as such on its face.",
        "Typed figures drifting from the data: a number keyed in by hand differed from the one calculated from the underlying data. Compute totals, do not type them.",
      ], "Three failure patterns"),
      p("The common lesson is that checking has to be built into the process at the point of release, not left to goodwill."),
    ],
    useItHere: "When the assistant or a prototype AI draft produces a figure or a claim, recompute it from the source and label unchecked output. Remove personal data from anything before it leaves the workspace.",
  }),
  entry({
    id: "control-plane-and-evidence", chapter: "Control plane & evidence",
    group: "Assure and govern", level: "Intermediate",
    summary: [
      p("The playbook describes a shared \"control plane\": consistent principles, assurance proportionate to risk, and reusable parts. Evidence and transparency records sit alongside because they show that each control actually works."),
      ul(["Principles and risk", "Information and data", "Security and privacy", "Human oversight", "Accessibility and inclusion", "Cost and budgeting", "Sustainability", "Transparency and records", "Monitoring and assurance", "Change and lifecycle"], "Ten control areas"),
      ul([
        "A statement of what AI did in a document, decision or message",
        "The sources an output relied on",
        "Who verified it, against what, and when",
        "How AI informed a decision and who made it",
        "Provenance and review of AI-written code",
        "A log of what an agent did and why",
        "Configuration, approvals and test results",
      ], "Evidence records worth keeping"),
      p("Unsanctioned \"shadow\" use falls away when requesting a sanctioned option is faster than evading the rules. Labels on AI-sent messages must not be removed where transparency is required. Claims about products and suppliers are graded Verified, Corroborated, Reported, Proposed or Unresolved."),
    ],
    useItHere: "Keep a note of who checked an AI-assisted output and what they checked it against. In this workspace, the Credits page and entry attributions are a small example of an evidence and transparency record.",
  }),
  entry({
    id: "risks-and-mitigations", chapter: "Risks & mitigations",
    group: "Assure and govern", level: "Beginner",
    summary: [
      p("The playbook lists eight risks for AI agents acting as digital workers, and insists that accountability stays with people. Its residual ratings assume the listed controls are in place and working."),
      table("Eight risks", ["Risk", "Residual", "Main controls"], [
        ["Inaccurate or invented output", "Low", "Trusted sources, citations, confidence limits, human review"],
        ["Data privacy and leakage", "Low", "Classification, least privilege, masking, logging"],
        ["Automation bias and over-reliance", "Medium", "Human decisions, clear prompts, challenge culture, escalation"],
        ["Over-authorisation and scope creep", "Medium", "Least privilege, separating capability from authority, approval of new actions"],
        ["Bias and fairness", "Medium", "Fairness checks, diverse testing, appeal routes"],
        ["Security threats and misuse", "Medium", "Secure design, input guardrails, threat modelling"],
        ["Drift and performance decline", "Low", "Continuous evaluation, alerts, revalidation"],
        ["Accountability and governance gaps", "Low", "Named owners, documentation, clear escalation"],
      ]),
      p("Each risk is paired with monitoring, such as sampling outputs, reviewing permissions, tracking review rates and rehearsing incidents. Eight foundational principles reduce every risk: human accountability, lawful and ethical use, transparency, security and privacy by design, inclusion, measurement, adaptation and good records."),
    ],
    useItHere: "Automation bias and over-authorisation are the most relevant here: it is easy to accept an assistant's draft unread, and easy to let a coding agent keep permissions it no longer needs.",
  }),
  entry({
    id: "registers-and-lifecycle", chapter: "Registers & lifecycle",
    group: "Assure and govern", level: "Advanced", illustrative: true,
    summary: [
      p("The playbook proposes one trustworthy register of AI agents that people can find, govern and act on. It gives an illustrative blueprint of eighteen fields, and a smaller four-group record is the minimum."),
      ul(["Identity and version", "Purpose", "Ownership", "Users and audience", "Platform and model", "Data sources", "Access and permissions", "Sharing", "Risk and criticality", "Controls and assurance", "Usage and performance", "Cost", "Integrations", "Monitoring", "Change and release", "Support", "Benefits", "Retirement"], "The eighteen field groups"),
      p("Status values are Active, In review, Planned, Retired and Draft. An agent moves through seven stages: idea, build, share, assess, approve, operate and review."),
      p("Three registers work together over shared services such as access management, metadata, audit and search: an information asset register, a data catalogue and the agent register. A control-tower view then shows status, usage, risk spread, owners, spend, quality and sharing, and raises alerts, for example for an agent with no active owner or one not reviewed in over sixty days."),
    ],
    useItHere: "Slice 2 will keep a much smaller register for this workspace's own AI uses. Use this chapter to decide which extra fields, such as a named owner and a review date, you actually want.",
  }),
  entry({
    id: "failure-and-recovery", chapter: "Failure & recovery",
    group: "Operate and oversee", level: "Beginner",
    summary: [
      p("The playbook treats failures as raw material for improvement. It describes a loop of nine stages, where the last feeds back into the first so every failure produces learning. The first stage is detecting and identifying that something has gone wrong."),
      ul(["Wrong or misleading output", "Outdated or incorrect data sources", "Odd prompt or model behaviour", "User confusion or misuse", "System or integration failure", "A policy or compliance breach"], "Typical triggers"),
      ul(["Errors and unexpected outputs", "User feedback", "Monitoring and alerts", "Quality checks"], "Ways to detect a problem"),
      p("Five values guide the response: surface issues quickly, own and act on problems, capture and share lessons, keep strengthening, and respond in proportion to risk. Good signs are early detection, contained risk, root causes dealt with, stronger controls and fewer repeats."),
      p("What helps: leadership backing, clear roles, sound policies, quality data, security by design, monitoring, skilled teams, an open feedback culture and supporting tools."),
    ],
    useItHere: "If an AI draft is wrong or an agent does something unexpected on a project, note what triggered it, what you did and what changed afterwards. The project tracker and the knowledge area are suitable places for those notes.",
  }),
  entry({
    id: "data-and-information-governance", chapter: "Data & information governance",
    group: "Data", level: "Intermediate",
    summary: [
      p("An AI tool can surface, summarise and act on whatever it can reach, so data governance decides what it should reach and treats what it produces as records."),
      ul([
        "Every source has an owner, and someone senior accepts the leftover risk.",
        "Classification travels with content into prompts, indexes and outputs.",
        "Data protection duties such as lawful basis, impact assessment and transfers apply.",
        "Grounding sources must be authoritative, current and fit for the decision.",
        "Titles, file names and metadata can surface; being discoverable is not the same as being allowed.",
        "Prompts, outputs, transcripts and agent logs are records with retention rules.",
        "Least privilege, with oversharing cleaned up and shared contexts tested.",
        "Sharing agreements and boundaries support trusted reuse.",
      ], "Eight themes"),
      table("What AI creates is information too", ["Item", "Handling"], [
        ["Prompts", "Keep where they shaped a decision or published output"],
        ["Outputs", "Drafts until a person verifies them; keep the checked version with a note of AI involvement"],
        ["Recordings and transcripts", "Set consent and retention before recording starts"],
        ["Agent logs", "Keep for audit; the owner can read them"],
        ["Indexes and embeddings", "Derived copies that inherit the source's classification"],
        ["Test data and results", "Evidence for the decision record"],
      ]),
    ],
    useItHere: "This workspace stores everything locally. Before connecting a folder or sending text or an image to an outside AI service, decide whether the content is something you are allowed to share, and keep AI outputs marked as drafts until you have checked them.",
  }),
];

const DIRECTORY_LINKS: EntryLink[] = [
  { label: "AI Capability Governance and Implementation", url: PLAYBOOK_URL, note: "The playbook this library summarises." },
  { label: "Data Asset Management capability playbooks", url: LAUNCHPAD_URL, note: "Listed on the Public Good Works launchpad." },
  { label: "Public Sector Data Quality Commons", url: LAUNCHPAD_URL, note: "Listed on the Public Good Works launchpad." },
  { label: "DCAT-AP-UK (proposed, not endorsed)", url: LAUNCHPAD_URL, note: "A proposal for a data catalogue profile; it is not endorsed." },
  { label: "The Knowledge Web", url: LAUNCHPAD_URL, note: "Listed on the Public Good Works launchpad." },
  { label: "NDL PubSec MCP", url: LAUNCHPAD_URL, note: "Listed on the Public Good Works launchpad." },
];

const DIRECTORY_ENTRY: LibraryEntry = {
  id: "related-public-projects", title: "Directory of related public projects", group: "Decide", level: "Beginner",
  illustrative: false,
  summary: [
    p("The Public Good Works launchpad lists a number of public-sector data and AI projects by the same author. This directory names only the ones relevant to AI governance and data, and each links to the launchpad, where the project's own page shows its licence. Licences differ between projects and some are not open, so read each project's own page before reusing anything from it, and treat a missing licence as a reason not to reuse."),
    p("The launchpad's own code is under the MIT licence and its text is under CC BY 4.0. Nothing from these projects has been copied into this workspace, and no licence is stated here that has not been confirmed."),
  ],
  useItHere: "Use this list as a signpost for further reading. Before adopting anything from a listed project, read the licence shown on that project's own page.",
  links: DIRECTORY_LINKS,
  source: { title: "Public Good Works launchpad", url: LAUNCHPAD_URL, chapter: "Public Good Works launchpad" },
  licence: "Launchpad text CC BY 4.0 (code MIT); each project's licence is shown on the project's own page",
  version: "Launchpad as read in December 2026", dateRead: DATE_READ,
  attribution: "Directory compiled from the Public Good Works launchpad by cyberdudeuk (text CC BY 4.0). Changes: names listed and described briefly. Each project's own licence applies. Not official guidance.",
};

export const ENTRIES: LibraryEntry[] = [...CHAPTER_ENTRIES, DIRECTORY_ENTRY];

export const CAVEAT_NOT_OFFICIAL = "This is not official GOV.UK guidance. The playbook says so itself, and so does this library.";
export const CAVEAT_BANDS = "Scoring bands and tiers come from a UK public-sector playbook. They are a defensible starting point, not a standard for your own organisation, and you can re-band them.";
