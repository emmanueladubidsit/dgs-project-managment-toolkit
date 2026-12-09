import { describe, expect, it } from "vitest";
import { DIAGRAM_NODE, layoutDiagram, parseConstraints, reasonProblem, type DiagramNode } from "./system-design";

const blank = { users: "", rps: "", availability: "", dataGb: "" };
const node = (id: string, tier: number): DiagramNode => ({ id, label: id, kind: "x", tier, basis: "stated" });

describe("parseConstraints", () => {
  it("treats blank as not stated", () => expect(parseConstraints(blank)).toEqual({ constraints: {} }));
  it("reads numbers with thousands separators", () => {
    expect(parseConstraints({ users: "10,000", rps: "250.5", availability: "99.9", dataGb: "40" })).toEqual({
      constraints: { users: 10000, requests_per_second: 250.5, availability_target_percent: 99.9, data_gb: 40 },
    });
  });
  it.each([
    [{ ...blank, users: "1.5" }, "Users"], [{ ...blank, users: "-3" }, "Users"], [{ ...blank, rps: "abc" }, "Requests per second"],
    [{ ...blank, dataGb: "0" }, "Data size"], [{ ...blank, availability: "100" }, "Availability target"],
    [{ ...blank, availability: "0" }, "Availability target"],
  ])("refuses %j", (text, label) => {
    const r = parseConstraints(text);
    expect("problem" in r && r.problem).toContain(label);
  });
});

describe("layoutDiagram", () => {
  it("puts tiers in columns left to right and centres shorter ones", () => {
    const p = layoutDiagram([node("clients", 0), node("app", 2), node("db", 3), node("cache", 3), node("queue", 3)]);
    const step = DIAGRAM_NODE.width + DIAGRAM_NODE.gapX;
    expect(p.get("clients")!.x).toBe(0);
    expect(p.get("app")!.x).toBe(step);
    expect(p.get("db")!.x).toBe(2 * step);
    expect(p.get("db")!.y).toBe(0);
    expect(p.get("clients")!.y).toBeGreaterThan(0);
    expect(new Set([...p.values()].map((v) => `${v.x},${v.y}`)).size).toBe(5);
  });
  it("handles no nodes", () => expect(layoutDiagram([]).size).toBe(0));
});

describe("reasonProblem", () => {
  it("needs ten characters once spaces are collapsed", () => {
    expect(reasonProblem("too short")).toMatch(/at least 10/);
    expect(reasonProblem("   a    b   c   ")).toMatch(/at least 10/);
    expect(reasonProblem("Local-only tool.")).toBeNull();
  });
});
