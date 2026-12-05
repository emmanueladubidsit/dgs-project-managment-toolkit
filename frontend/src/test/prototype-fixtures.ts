// A trimmed component registry and sample documents for the Prototype builder tests. The shape follows
// GET /design-components; only what the tests need is included.
import type { ComponentDef, DesignDocument, DocumentSummary, PropDef, Registry, Spec } from "@/lib/design-document";

export const P = (name: string, label: string, kind: string, extra: Partial<PropDef> = {}): PropDef => ({
  name, label, kind, options: null, default: null, required: false, maxLength: null, ...extra,
});
const SPACE = ["none", "xs", "sm", "md", "lg", "xl", "2xl"];
const ROLES = ["primary", "secondary", "accent", "background", "surface", "text", "muted_text", "border", "success", "warning", "danger", "info"];
const SHOW_IF = P("show_if", "Show only when state key is set", "text", { maxLength: 31, pattern: "^!?[a-z][a-z0-9_]{0,29}$", inline: false, multiline: false });
const STATE_KEY = "^[a-z][a-z0-9_]{0,29}$";

const comp = (type: string, label: string, category: string, props: PropDef[], over: Partial<ComponentDef> = {}): ComponentDef => ({
  type, label, category, description: `${label} description.`, props: [...props, SHOW_IF],
  allowed_children: [], min_children: 0, max_children: 0, allowed_parents: null, actions: {}, ...over,
});

export const COMPONENTS: ComponentDef[] = [
  comp("stack", "Stack", "layout", [
    P("align", "Align items", "enum", { options: ["start", "center", "end", "stretch"] }),
    P("gap", "Gap", "space", { options: SPACE }),
    P("background", "Background", "color-role", { options: ROLES }),
  ], { allowed_children: ["stack", "heading", "text", "button", "input", "navbar", "table", "chart", "image", "modal", "tabs"], max_children: 50, actions: { load: ["show_toast"] } }),
  comp("heading", "Heading", "content", [
    P("text", "Text", "text", { required: true, maxLength: 20, pattern: null, inline: false, multiline: false }),
    P("level", "Level", "number", { default: 2, min: 1, max: 6, integer: true }),
    P("align", "Align", "enum", { options: ["start", "center", "end"], default: "start" }),
  ]),
  comp("text", "Text", "content", [
    P("text", "Text", "text", { required: true, maxLength: 2000, pattern: null, inline: true, multiline: true, help: "Supports **bold**." }),
  ]),
  comp("button", "Button", "inputs", [
    P("label", "Label", "text", { required: true, maxLength: 60, pattern: null, inline: false, multiline: false }),
    P("full_width", "Full width", "bool", { default: false }),
  ], { actions: { click: ["navigate", "open_modal", "show_toast"] } }),
  comp("input", "Input", "inputs", [
    P("label", "Label", "text", { required: true, maxLength: 80, pattern: null, inline: false, multiline: false }),
    P("name", "State key", "text", { required: true, maxLength: 30, pattern: STATE_KEY, inline: false, multiline: false }),
    P("match", "Must match input", "node-ref", { ref_types: ["input"] }),
  ], { actions: { change: ["show_toast"] } }),
  comp("navbar", "Top navigation bar", "navigation", [
    P("brand", "Brand", "text", { required: true, maxLength: 60, pattern: null, inline: false, multiline: false }),
    P("items", "Links", "list", {
      max_items: 2, item_max_length: null,
      item_fields: [
        P("label", "Label", "text", { required: true, maxLength: 40, pattern: null, inline: false, multiline: false }),
        P("screen", "Screen", "screen-ref"),
        P("href", "Link", "link"),
      ],
    }),
  ], { allowed_children: ["button"], max_children: 4 }),
  comp("list", "List", "content", [
    P("items", "Items", "list", { required: true, max_items: 30, item_max_length: 200, item_fields: null }),
  ]),
  comp("table", "Table", "data", [
    P("caption", "Caption", "text", { required: true, maxLength: 120, pattern: null, inline: false, multiline: false }),
    P("columns", "Columns", "list", { required: true, max_items: 12, item_fields: [P("label", "Label", "text", { required: true, maxLength: 40, pattern: null, inline: false, multiline: false })] }),
    P("rows", "Rows", "table-data", { max_items: 200 }),
  ]),
  comp("chart", "Chart", "data", [
    P("title", "Title", "text", { required: true, maxLength: 80, pattern: null, inline: false, multiline: false }),
    P("chart_type", "Chart type", "enum", { options: ["bar", "line", "pie", "donut"], default: "bar" }),
    P("data", "Data", "chart-data", { required: true }),
  ]),
  comp("image", "Image", "content", [
    P("image_id", "Image", "image-ref", { help: "An image uploaded with POST /api/design-images." }),
    P("alt", "Alt text", "text", { maxLength: 160, pattern: null, inline: false, multiline: false, help: "Required unless the image is decorative." }),
    P("decorative", "Decorative (no alt text needed)", "bool", { default: false }),
    P("fit", "Fit", "enum", { options: ["cover", "contain"], default: "cover" }),
    P("width", "Width", "enum", { options: ["auto", "full", "narrow", "medium", "wide"], default: "full" }),
    P("caption", "Caption", "text", { maxLength: 160, pattern: null, inline: false, multiline: false }),
  ]),
  comp("modal", "Dialog", "surfaces", [P("title", "Title", "text", { required: true, maxLength: 80, pattern: null, inline: false, multiline: false })],
    { allowed_children: ["text", "button"], max_children: 2 }),
  comp("tabs", "Tabs", "navigation", [], { allowed_children: ["tab"], min_children: 1, max_children: 8 }),
  comp("tab", "Tab", "navigation", [P("label", "Label", "text", { required: true, maxLength: 40, pattern: null, inline: false, multiline: false })],
    { allowed_children: ["text"], max_children: 50, allowed_parents: ["tabs"] }),
];

export const REGISTRY: Registry = {
  spec_version: 1,
  limits: { max_spec_bytes: 1048576, max_nodes: 2000, max_depth: 8, max_screens: 40, max_actions_per_node: 6, max_title_length: 120 },
  id_pattern: "^[a-z0-9_-]{1,40}$", state_key_pattern: STATE_KEY,
  kinds: ["text", "enum", "bool", "number", "list", "table-data", "chart-data", "color-role", "space", "screen-ref", "link", "node-ref", "image-ref"],
  settings: [
    { name: "viewport", kind: "enum", options: ["desktop", "tablet", "phone"], default: "desktop" },
    { name: "wireframe_default", kind: "bool", default: false },
    { name: "show_controls", kind: "bool", default: true },
    { name: "web_fonts", kind: "bool", default: false },
    { name: "page_size", kind: "enum", options: ["A4", "Letter"], default: "A4" },
    { name: "orientation", kind: "enum", options: ["portrait", "landscape"], default: "portrait" },
    { name: "margins", kind: "enum", options: ["narrow", "normal", "wide"], default: "normal" },
  ],
  vocabularies: { colour_roles: ROLES, space: SPACE, events: ["click", "change", "submit", "load"] },
  categories: ["layout", "content", "navigation", "inputs", "surfaces", "data"],
  root_types: ["stack"],
  components: COMPONENTS,
  actions: [
    { type: "navigate", label: "Go to screen", description: "Shows another screen.", params: [P("screen", "Screen", "screen-ref", { required: true })] },
    { type: "open_modal", label: "Open dialog", description: "Opens a modal.", params: [P("target", "Dialog", "node-ref", { required: true, ref_types: ["modal"] })] },
    { type: "show_toast", label: "Show message", description: "Shows a toast.", params: [
      P("text", "Message", "text", { required: true, maxLength: 120, pattern: null, inline: false, multiline: false }),
      P("kind", "Kind", "enum", { options: ["info", "success", "warning", "danger"], default: "info" }),
    ] },
  ],
};

export const SPEC: Spec = {
  version: 1, title: "Dashboard", settings: { viewport: "desktop", wireframe_default: false, show_controls: true, web_fonts: false },
  screens: [
    { id: "home", name: "Home", root: { id: "root", type: "stack", children: [
      { id: "h1", type: "heading", props: { text: "Hello", level: 2 } },
      { id: "t1", type: "text", props: { text: "Body copy" } },
      { id: "b1", type: "button", props: { label: "Go" }, actions: [{ on: "click", type: "navigate", screen: "other" }] },
      { id: "nav", type: "navbar", props: { brand: "Brand", items: [{ label: "Home", screen: "home" }] } },
      { id: "in1", type: "input", props: { label: "Email", name: "email" } },
      { id: "li", type: "list", props: { items: ["One", "Two"] } },
      { id: "tbl", type: "table", props: { caption: "People", columns: [{ label: "Name" }, { label: "Age" }], rows: [["Ann", "31"]] } },
      { id: "ch", type: "chart", props: { title: "Sales", chart_type: "bar", data: { categories: ["A", "B"], series: [{ name: "S", values: [1, 2] }] } } },
      { id: "mod", type: "modal", props: { title: "Dialog" }, children: [{ id: "mt", type: "text", props: { text: "Inside" } }] },
    ] } },
    { id: "other", name: "Other", root: { id: "root2", type: "stack" } },
  ],
};

export const summary = (over: Partial<DocumentSummary> = {}): DocumentSummary => ({
  id: "d1", name: "Sales dashboard", design_system_id: null, design_system_name: null, detached: false, uses_defaults: true,
  title: "Dashboard", screens: 2, components: 10, created_at: "2026-12-03T09:00:00Z", updated_at: "2026-12-03T10:00:00Z", ...over,
});
export const fullDoc = (over: Partial<DesignDocument> = {}): DesignDocument => ({ ...summary(), spec: SPEC, ...over });
