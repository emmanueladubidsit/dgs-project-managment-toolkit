import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import AiGovernancePage from "@/app/ai-governance/page";
import AiGovernanceCreditsPage from "@/app/ai-governance/credits/page";
import AiGovernanceLayout from "@/app/ai-governance/layout";
import { NAV } from "@/components/app-shell";
import { ENTRIES } from "@/content/ai-governance/entries";
import { STORAGE_KEY } from "@/content/ai-governance/options";

const renderLibrary = () => render(<AiGovernanceLayout><AiGovernancePage /></AiGovernanceLayout>);
beforeEach(() => { window.localStorage.removeItem(STORAGE_KEY); });

describe("navigation", () => {
  it("lists AI governance under Knowledge", () => {
    const knowledge = NAV.find((g) => g.group === "Knowledge")!;
    expect(knowledge.items.some((i) => i.href === "/ai-governance" && i.label === "AI governance")).toBe(true);
  });
});

describe("library page", () => {
  it("shows all entries, a counter and a contents list", () => {
    renderLibrary();
    expect(screen.getByRole("heading", { level: 1, name: /AI governance reference library/ })).toBeInTheDocument();
    expect(screen.getAllByRole("status")[0]).toHaveTextContent("15 of 15 entries");
    const contents = screen.getByRole("navigation", { name: "Contents" });
    expect(within(contents).getAllByRole("link")).toHaveLength(15);
    expect(screen.getByText(/not official GOV.UK guidance/i)).toBeInTheDocument();
  });

  it("filters by search, group and level and updates the counter and contents", async () => {
    const user = userEvent.setup();
    renderLibrary();
    await user.type(screen.getByLabelText("Search"), "kill switch");
    expect(screen.getAllByRole("status")[0]).toHaveTextContent("1 of 15 entries");
    expect(within(screen.getByRole("navigation", { name: "Contents" })).getAllByRole("link")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    await user.selectOptions(screen.getByLabelText("Group"), "Data");
    expect(screen.getAllByRole("status")[0]).toHaveTextContent("1 of 15 entries");
    await user.selectOptions(screen.getByLabelText("Level"), "Beginner");
    expect(screen.getAllByRole("status")[0]).toHaveTextContent("0 of 15 entries");
    expect(screen.getByText(/No entries match/)).toBeInTheDocument();
  });

  it("expands and collapses entries and shows attribution, source, licence and use-it-here", async () => {
    const user = userEvent.setup();
    const { container } = renderLibrary();
    const first = container.querySelector("details#can-i-use-ai") as HTMLDetailsElement;
    expect(first.open).toBe(false);
    await user.click(screen.getByRole("button", { name: "Expand all" }));
    expect(first.open).toBe(true);
    expect(within(first).getByText("Use it here")).toBeInTheDocument();
    expect(first.textContent).toContain('Adapted from "Can I use AI for this?" in the AI Capability Governance playbook by cyberdudeuk (CC BY 4.0).');
    expect(first.textContent).toContain("Licence: CC BY 4.0");
    const link = within(first).getByRole("link", { name: /Can I use AI for this\?/ });
    expect(link).toHaveAttribute("href", "https://cyberdudeuk.github.io/ai-capability-governance/");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    await user.click(screen.getByRole("button", { name: "Collapse all" }));
    expect(first.open).toBe(false);
  });

  it("labels illustrative and proposed material in words, not colour alone", async () => {
    const user = userEvent.setup();
    renderLibrary();
    await user.click(screen.getByRole("button", { name: "Expand all" }));
    expect(screen.getAllByText("Illustrative").length).toBeGreaterThanOrEqual(3);
    expect(screen.getAllByText("Playbook grade: Proposed")).toHaveLength(3);
  });

  it("lists the related projects with links and the project's-own-page licence note", async () => {
    const user = userEvent.setup();
    const { container } = renderLibrary();
    await user.click(screen.getByRole("button", { name: "Expand all" }));
    const d = container.querySelector("details#related-public-projects") as HTMLElement;
    expect(within(d).getAllByRole("link", { name: /opens in a new tab/ }).length).toBeGreaterThanOrEqual(6);
    expect(d.textContent).toContain("shown on the project's own page");
  });

  it("has a sensible heading order and labelled controls", () => {
    const { container } = renderLibrary();
    const levels = Array.from(container.querySelectorAll("h1,h2,h3,h4")).map((h) => Number(h.tagName[1]));
    expect(levels[0]).toBe(1);
    for (let i = 1; i < levels.length; i++) expect(levels[i] - levels[i - 1]).toBeLessThanOrEqual(1);
    expect(container.querySelectorAll("h3")).toHaveLength(ENTRIES.length);
    for (const el of Array.from(container.querySelectorAll("input,select"))) {
      const id = el.getAttribute("id");
      const labelled = (id && container.querySelector(`label[for="${id}"]`)) || el.closest("label");
      expect(labelled, `unlabelled control ${el.outerHTML}`).toBeTruthy();
    }
    expect(container.querySelectorAll("fieldset legend")).toHaveLength(2);
    for (const t of Array.from(container.querySelectorAll("table"))) expect(t.querySelector("caption")).toBeTruthy();
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("link[rel=stylesheet], script[src]")).toBeNull();
  });
});

describe("display options in the section", () => {
  it("applies and remembers theme and density on the wrapper only", async () => {
    const user = userEvent.setup();
    const { container, unmount } = renderLibrary();
    const root = container.querySelector(".ag-root")!;
    expect(root).toHaveAttribute("data-ag-theme", "default");
    expect(root).toHaveAttribute("data-ag-density", "standard");
    await user.click(screen.getByRole("radio", { name: "High contrast" }));
    await user.click(screen.getByRole("radio", { name: "Comfortable" }));
    expect(root).toHaveAttribute("data-ag-theme", "high-contrast");
    expect(root).toHaveAttribute("data-ag-density", "comfortable");
    expect(JSON.parse(window.localStorage.getItem(STORAGE_KEY)!)).toEqual({ theme: "high-contrast", density: "comfortable" });
    expect(document.documentElement.getAttribute("data-ag-theme")).toBeNull();
    unmount();
    const again = renderLibrary();
    const root2 = again.container.querySelector(".ag-root")!;
    expect(root2).toHaveAttribute("data-ag-theme", "high-contrast");
    expect(screen.getByRole("radio", { name: "High contrast" })).toBeChecked();
  });
});

describe("credits page", () => {
  it("states source, licences, what was and was not adopted, caveats, the font position and how to update", () => {
    const { container } = render(<AiGovernanceLayout><AiGovernanceCreditsPage /></AiGovernanceLayout>);
    expect(screen.getByRole("heading", { level: 1, name: "Credits and licences" })).toBeInTheDocument();
    const text = container.textContent ?? "";
    for (const s of ["cyberdudeuk", "CC BY 4.0", "MIT", "3.4.0", "December 2026", "not official GOV.UK guidance", "not a standard for your own organisation",
      "What was adopted", "What was not adopted", "Figtree", "pending", "How to update", "Public Good Works", "own page"]) expect(text).toContain(s);
    expect(screen.getByRole("heading", { name: "Chapters summarised (14)" })).toBeInTheDocument();
    const levels = Array.from(container.querySelectorAll("h1,h2,h3")).map((h) => Number(h.tagName[1]));
    for (let i = 1; i < levels.length; i++) expect(levels[i] - levels[i - 1]).toBeLessThanOrEqual(1);
  });
});
