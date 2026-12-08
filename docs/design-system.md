# Design system

Dark, calm and dense: black and grey surfaces with one orange accent, borders instead of shadows, and Geist type. Tokens live in [frontend/styles/globals.css](../frontend/styles/globals.css) as CSS variables and are mapped to Tailwind in `@theme inline`. Components use only Tailwind classes built from these tokens; no hex colors or arbitrary values. `/dev/tokens` in the running app previews every token and component variant.

## Color

| CSS variable | Tailwind name | Value | Use |
| --- | --- | --- | --- |
| `--bg` | `bg` | `#0A0A0A` | App background |
| `--surface-1` | `surface-1` | `#111111` | Cards, sidebar, panels |
| `--surface-2` | `surface-2` | `#171717` | Inputs, hovered rows, nested cards |
| `--surface-3` | `surface-3` | `#1F1F1F` | Popovers, menus, active row |
| `--border` | `line` | `#262626` | Default borders and dividers |
| `--border-strong` | `line-strong` | `#333333` | Hovered borders, table header lines |
| `--text-primary` | `fg` | `#EDEDED` | Body text, headings |
| `--text-secondary` | `fg-secondary` | `#A1A1A1` | Labels, metadata |
| `--text-muted` | `fg-muted` | `#6B6B6B` | Placeholders, disabled |
| `--accent` | `accent` | `#FF6A1A` | Primary buttons, focus ring, active tab, key highlights |
| `--accent-hover` | `accent-hover` | `#FF8540` | Hovered primary button |
| `--accent-subtle` | `accent-subtle` | `rgba(255,106,26,0.12)` | Selected rows, accent badge background |
| `--accent-fg` | `accent-fg` | `#0A0A0A` | Text on orange |
| `--success` | `success` | `#22C55E` | Approved, completed |
| `--warning` | `warning` | `#EAB308` | Medium severity (yellow, distinct from the accent) |
| `--danger` | `danger` | `#EF4444` | Errors, high severity, destructive actions |
| `--info` | `info` | `#60A5FA` | Informational badges, "Inferred" tag |

Border colors are named `line` and `line-strong` in Tailwind so they read as `border-line`, not `border-border`.

Badges:
- Requirement types: Functional is a grey outline; Non-functional is an info-blue outline; Constraint is muted solid.
- Priorities: Must is accent-subtle with orange text; Should is grey; Could is muted; Won't is muted and struck through.

## Typography

- UI font Geist Sans (fallback Inter, system-ui). Mono font Geist Mono (fallback JetBrains Mono) for codes like `FR-012`, token counts and numbers.
- Scale, as Tailwind `text-*` utilities:

  | Token | Size / line height | Use |
  | --- | --- | --- |
  | `caption` | 12 / 16 | Metadata, badges |
  | `small` | 13 / 20 | Secondary text, table cells |
  | `body` | 14 / 22 | Default |
  | `large` | 16 / 24 | Lead text |
  | `h3` | 20 / 28 | Section headings |
  | `h2` | 24 / 32 | Page headings |
  | `h1` | 32 / 40 | Landing sections |
  | `hero` | 48 / 56 | Landing hero |

- Weights: 400 body, 500 labels and buttons, 600 headings. Letter spacing −0.01em from 24 px up.

## Layout

- 4 px base unit; spacing steps 4, 8, 12, 16, 24, 32, 48, 64.
- App shell: sidebar 240 px (collapsible to 56 px, remembered per browser), top bar 56 px, content max width 1200 px with 32 px side padding.
- Project workspace: tabs Sources, Overview, Requirements, Stories, Issues & Questions, History, Export, kept in the URL (`?tab=`). A 420 px drawer on the right shows the selected requirement.
- Radius: 6 px inputs and badges (`rounded-sm`), 10 px cards and buttons (`rounded-md`), 14 px modals (`rounded-lg`).
- Elevation: borders, no shadows. Popovers and modals only: `shadow-pop` (`0 8px 24px rgba(0,0,0,0.5)`).
- Breakpoints: mobile below 768 px (the sidebar becomes a sheet, tables become cards), tablet 768–1024 px, desktop above 1024 px (the primary target).

## Components

Primitives in [frontend/components/ui](../frontend/components/ui) are built on Radix UI with class-variance styling, in the shadcn pattern but written for these tokens:

| Component | Variants |
| --- | --- |
| `Button` | primary (orange), secondary (surface + border), ghost, destructive (red outline), destructive-solid; sizes sm, md, icon. `loading` shows a spinner and keeps the width. |
| `Input`, `Textarea`, `Select`, `Field` | Label above, hint or error below, accent focus ring |
| `Badge`, `TypeBadge`, `PriorityBadge`, `SeverityBadge` | As listed under Color |
| `Card`, `Skeleton`, `ErrorBanner`, `EmptyState` | The four screen states |
| `DialogContent`, `SheetContent` | Modals and the right-hand drawer |
| `Switch`, `Tabs`, `Menu`, `Tooltip` | Radix-based, keyboard accessible |

## Screen states

Every data screen implements four states:

| State | Pattern |
| --- | --- |
| Empty | Icon, one-line explanation, one primary action (for example "Add your first source") |
| Loading | Skeletons shaped like the content (shimmer), never a blank page; the analysis shows a six-step stepper with `aria-live` |
| Success | The data; edits autosave after 1 s with a "Saving… / Saved" indicator |
| Error | Plain-language message with a retry; quota errors show the reset time in Pakistan time |

## Motion and accessibility

- Short, soft motion: 150–250 ms with `ease-out-soft`. Rows rise in with a small stagger, drawers slide in, and the active analysis step pulses.
- `prefers-reduced-motion` turns animations off.
- Every input has a label, everything works by keyboard, focus rings use the accent, and AI text is rendered as plain text.
