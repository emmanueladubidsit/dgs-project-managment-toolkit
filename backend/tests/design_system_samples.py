"""Realistic LLM-style design-system Markdown, as inline strings (ADR 0017, slice 2a)."""

TABLE = """# Acme Design System

## Colour palette

| Name | Hex | Usage |
| --- | --- | --- |
| Primary | #1A73E8 | Buttons, links |
| Secondary | #5F6368 | Secondary actions |
| Accent | rgb(251, 188, 4) | Highlights |
| Background | #FFFFFF | Page background |
| Surface | #F8F9FA | Cards |
| Text | #202124 | Body text |
| Muted text | #80868B | Captions |
| Border | #DADCE0 | Dividers |
| Success | #188038 | |
| Warning | hsl(36, 100%, 40%) | |
| Error | #D93025 | |
| Info | #1967D2 | |
| Teal 500 | #00897B | |

## Typography

- Heading font: "Montserrat", sans-serif
- Body font: Inter, system-ui, sans-serif
- Mono: 'JetBrains Mono', monospace

| Level | Size | Weight | Line height |
| --- | --- | --- | --- |
| H1 | 2.5rem | 700 | 1.2 |
| H2 | 32px | 700 | 1.25 |
| Body | 16px | 400 | 1.5 |
| Caption | 12px | 400 | 1.4 |

## Spacing
- xs: 4px
- sm: 8px
- md: 16px

## Radii
- sm: 4px
- full: 9999px

## Buttons
- Height: 44px
- Padding: 10px 20px
- Radius: 8px

Tables use striped rows.
Modal width: 600px
Container: 1100px
"""

CSS = """# Brand tokens

Here are the CSS variables:

```css
:root {
  --color-primary: #0F62FE;
  --color-secondary: #393939;
  --color-accent: #FF832B;
  --color-background: #FFF;
  --color-surface: #F4F4F4;
  --color-text: #161616;
  --color-text-secondary: #525252;
  --color-border: #E0E0E0;
  --color-success: #24A148;
  --color-warning: #F1C21B;
  --color-danger: #DA1E28;
  --color-info: #0043CE;
  --font-heading: "IBM Plex Sans", Helvetica, Arial, sans-serif;
  --font-body: 'IBM Plex Sans', sans-serif;
  --font-mono: "IBM Plex Mono", Menlo, monospace;
  --radius-md: 6px;
  --space-4: 16px;
  --shadow-sm: 0 1px 2px rgba(0,0,0,0.12);
  --breakpoint-md: 768px;
  --container-width: 1280px;
}
[data-theme="dark"] {
  --color-background: #161616;
  --color-text: #F4F4F4;
  --color-primary: #78A9FF;
}
```
"""

JSON = """## Tokens

```json
{
  "colors": {
    "primary": "#6200ee",
    "secondary": { "main": "#03dac6" },
    "text": { "primary": "#000000", "secondary": "rgba(0,0,0,0.6)" },
    "background": { "default": "#fafafa", "paper": "#ffffff" },
    "error": "#b00020"
  },
  "typography": { "fontFamily": "Roboto, Helvetica, Arial" },
  "spacing": { "sm": "8px", "md": "16px" }
}
```
"""

PROSE = """# Design language

## Colours
- **Primary** — `#7C3AED` (violet; used for buttons and links)
- **Accent**: #F59E0B
- Page background: #FAFAFA
- Card surface — #FFFFFF
- Body text: #111827
- Muted text: #6B7280
- Border: 1px solid #E5E7EB
- Danger red: #DC2626
- Brand gradient start: #7C3AED

## Dark mode
- Background: #0B1020
- Text: #E5E7EB
- Primary: #A78BFA

## Typography
Headings use Poppins. Body copy is Lato.
- Heading font: Poppins Bold
- Body font: Lato (Google Fonts)
- Line height: 1.6
"""

DARK_TABLE = """# Theme

## Colours

| Token | Light | Dark |
| --- | --- | --- |
| Background | #FFFFFF | #111111 |
| Surface | #F5F5F5 | #1C1C1C |
| Text | #111111 | #F5F5F5 |
| Primary | #0055CC | #6AA3FF |
"""

SPARSE = """# My design system

A calm, friendly look. Use plenty of white space.

Primary colour: #E11D48
"""

MIXED = """# Design System v2

## 1. Colour System

### 1.1 Brand
**Primary Blue** (`#0066CC`): Used for CTAs
**Secondary — Slate**: `#475569`
Accent Orange: rgb(255, 153, 0)

### 1.2 Neutrals
| Role | Colour | Hex | Contrast |
|------|--------|-----|----------|
| Page background | Off white | #FAFAF9 | - |
| Card surface | White | #FFFFFF | - |
| Primary text | Near black | #1C1917 | 16.8:1 |
| Secondary text | Stone | #57534E | 7.5:1 |
| Border | Light stone | #E7E5E4 | - |

### 1.3 Semantic
- Success: Green — #16A34A
- Warning: Amber — #D97706
- Error: Red — #DC2626
- Info: Blue — #2563EB

## 2. Typography
**Font families**
- Display: "Playfair Display", Georgia, serif
- Body: Source Sans 3, sans-serif
- Code: Fira Code

### Type scale
| Style | Size | Weight | Line-height | Letter-spacing |
|---|---|---|---|---|
| Display | 56px | 700 | 1.1 | -0.02em |
| Heading 1 | 40px | 700 | 1.2 | -0.01em |
| Heading 2 | 32px | 600 | 1.25 | 0 |
| Body | 1rem | 400 | 1.6 | 0 |
| Small | 0.875rem | 400 | 1.5 | 0 |

## 3. Spacing
Base unit: 4px. Scale: 4, 8, 12, 16, 24, 32, 48

## 4. Elevation
- Level 1: 0 1px 3px rgba(0,0,0,0.1)
- Level 2: 0 4px 12px rgba(0,0,0,0.15)

## 5. Breakpoints
- Mobile: 0–639px
- Tablet: 640px
- Desktop: 1024px

## 6. Components
### Buttons
- Height: 40px; padding 0 16px; radius 8px
### Inputs
- Border: 1px solid #D6D3D1
### Modal
- Max width: 560px
"""
