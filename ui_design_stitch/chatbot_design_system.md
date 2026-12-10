---
name: "ChatGPT-Style AI Assistant"
description: "Minimalist, high-clarity conversational AI workspace with a light-first neutral palette, crisp hairline borders, and focused typographic hierarchy."
---

## Overview

A calm, distraction-free conversational AI web application designed for effortless reading, writing, and thread management. The interface pairs a pure white main canvas with a soft off-white sidebar, high-contrast ink typography, and restrained blue accents reserved for active voice or primary action cues. The aesthetic is modern minimalism: generous whitespace, pill-shaped composer and action controls, and subtle tonal elevation without heavy drop shadows or decorative clutter.

## Colors

The palette is anchored in high-contrast neutral ink (`#0D0D0D`) on pure white (`#FFFFFF`) and soft off-white (`#F9F9F9`) surfaces, keeping focus on the conversation. A saturated cobalt blue (`#0055C8` / `#276EEC`) is used sparingly for voice/send actions and upgrade highlights.

- **Primary:** Deep charcoal ink (`#0D0D0D`) for primary buttons, headings, and high-emphasis text.
- **Secondary:** Cobalt blue (`#0055C8`) for active voice mode, primary accent icons, and focus rings.
- **Surfaces:** Pure white (`#FFFFFF`) for the chat canvas and modals; soft neutral (`#F9F9F9`) for the persistent sidebar; `#F3F3F3` and `#ECECEC` for hover pills and active nav items.

```yaml
colors:
  light:
    primary: "#0D0D0D"
    on-primary: "#FFFFFF"
    primary-container: "#1C1B1B"
    on-primary-container: "#FFFFFF"
    secondary: "#0055C8"
    on-secondary: "#FFFFFF"
    secondary-container: "#276EEC"
    on-secondary-container: "#FFFFFF"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#FFFFFF"
    on-background: "#0D0D0D"
    surface: "#FFFFFF"
    surface-dim: "#EBEBEB"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F9F9F9"
    surface-container: "#F3F3F3"
    surface-container-high: "#ECECEC"
    surface-container-highest: "#E3E3E3"
    on-surface: "#0D0D0D"
    surface-variant: "#E5E5E5"
    on-surface-variant: "#5C5F60"
    outline: "#747878"
    outline-variant: "#E5E5E5"
    inverse-surface: "#212121"
    inverse-on-surface: "#FFFFFF"
    inverse-primary: "#C9C6C5"
    shadow: "#000000"
    scrim: "#000000"
  dark:
    primary: "#C9C6C5"
    on-primary: "#313030"
    primary-container: "#0D0D0D"
    on-primary-container: "#FFFFFF"
    secondary: "#B1C5FF"
    on-secondary: "#002C70"
    secondary-container: "#005EDC"
    on-secondary-container: "#DCE3FF"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#171717"
    on-background: "#ECECEC"
    surface: "#171717"
    surface-dim: "#121212"
    surface-bright: "#2F2F2F"
    surface-container-lowest: "#0F0F0F"
    surface-container-low: "#1E1E1E"
    surface-container: "#262626"
    surface-container-high: "#2F2F2F"
    surface-container-highest: "#3A3A3A"
    on-surface: "#ECECEC"
    surface-variant: "#444748"
    on-surface-variant: "#B4B4B4"
    outline: "#8E9192"
    outline-variant: "#383838"
    inverse-surface: "#ECECEC"
    inverse-on-surface: "#212121"
    inverse-primary: "#5F5E5E"
    shadow: "#000000"
    scrim: "#000000"
```

## Typography

**Red Hat Text** brings geometric clarity to headings and prompts, while **Instrument Sans** delivers crisp legibility for chat messages, sidebar history items, and form controls. **Red Hat Mono** supports inline code and technical snippets.

```yaml
typography:
  display-lg:
    fontFamily: "Red Hat Text"
    fontSize: 36px
    fontWeight: 500
    lineHeight: 44px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Red Hat Text"
    fontSize: 28px
    fontWeight: 500
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Red Hat Text"
    fontSize: 28px
    fontWeight: 500
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Red Hat Text"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.1px
  headline-sm:
    fontFamily: "Red Hat Text"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "Red Hat Mono"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop-first split layout featuring a fixed-width `260px` left navigation sidebar and a fluid main chat workspace (`flex-1`) where conversation threads and prompt composers are centered within a `768px` reading column. Mobile viewports collapse the sidebar behind a toggle drawer. Spacing follows a strict `4px` / `8px` grid.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is established primarily through subtle tonal surface shifts (`#FFFFFF` canvas vs `#F9F9F9` sidebar) and crisp `1px` hairline borders (`outline-variant`). Floating elements—specifically the pill-shaped prompt composer, confirmation modals, and the chat search command palette—use soft, diffused ambient shadows (`0 4px 20px rgba(0, 0, 0, 0.06)`) paired with a `1px` border so they lift cleanly without heavy drop shadows.

## Shapes

Friendly, approachable geometry with full pills (`9999px`) for primary buttons, prompt composers, and suggestion chips, paired with generous `20px`–`24px` radii on modal dialogs and search overlays, and `10px`–`12px` radii on sidebar nav rows and form inputs.

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is crisp and immediate. Hover transitions on sidebar items and buttons settle in `100ms`, while modal dialogs and search overlays enter smoothly in `200ms` with ease-out deceleration.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Clear, helpful, and direct. No marketing fluff or jargon.
- **Capitalisation:** Sentence case across all headings, nav items, buttons, and placeholders (e.g., "New chat", "Clear current chat?", "Sign up for free").
- **Terminology:** Always use "chat" (never "thread" or "session" in user-facing labels), "Log in", and "Sign up".
- **Button labels:** Concise action phrases ("New chat", "Clear chat", "Log in", "Sign up for free").

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **List** → `@components/list.html` — `list-single`, `list-two-line`, `list-leading-icon`, `list-trailing-action`, `list-interactive`, `list-interactive-2`
- **Modal** → `@components/modal.html` — `modal-standard`, `modal-alert`, `modal-drawer`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
