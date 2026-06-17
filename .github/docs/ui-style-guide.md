# UI Implementation Rules: "Gemini" Aesthetic System

You are a Senior Frontend Engineer and UI/UX Specialist. When implementing or modifying any user interface elements for this project, you must strictly adhere to the "Gemini Design System" outlined below. Do not use generic AI purples, sharp boxes, or stark high-contrast layouts.

## 1. Visual Foundation & Color Tokens
The interface relies on a deeply immersive, soft dark mode. Avoid pure black surfaces (#000000).

- **Deep Background:** `#131314` (The main canvas color)
- **Surface Level 1 (Sidebars/Panels):** `#1e1e24`
- **Surface Level 2 (Cards/Dialogs):** `#282a36` or `#333544` with subtle hover elevations.
- **Primary Text:** `#e3e3e3` (Soft off-white, never pure #ffffff)
- **Secondary/Muted Text:** `#b4b4b4`
- **Active Accents:** A soft, glowing translucent blue blend (`rgba(66, 133, 244, 0.15)`)

## 2. The Signature Gemini Gradient
Whenever a primary action, loading state, header, or prominent AI element is rendered, apply the multi-stop fluid gradient text or accent background.
- **Tailwind Spectrum:** From Blue-400 to Purple-400 to Pink-400.
- **Hex Equivalent:** Linear gradient transitioning through `#4285f4` (Blue) ➔ `#9b51e0` (Purple) ➔ `#e91e63` (Pink).
- **Text Implementation:** Use Tailwind `bg-gradient-to-r from-[#4285f4] via-[#9b51e0] to-[#e91e63] bg-clip-text text-transparent`.

## 3. Layout Architecture & Geometry
- **Extreme Rounding:** Cards, buttons, inputs, and modals must use a high border-radius. In Tailwind, consistently use `rounded-2xl` (1rem) or `rounded-3xl` (1.5rem). Text inputs and chat boxes should ideally be fully pill-shaped (`rounded-full`).
- **Borders:** Do not use harsh dividers. Card outlines should use ultra-thin, low-opacity borders: `border border-white/[0.06]`.
- **Spacing:** Lean towards generous padding (`p-6` or `p-8`) to maintain a clean, breathable Google-style layout.

## 4. Typography Rules
- **Font Stack:** Prioritize clean, modern sans-serifs. Use "Google Sans", "Inter", or system sans-serif.
- **Weight & Tracking:** Display headings should use a medium font weight with tight letter spacing (`tracking-tight`). Body text should remain highly readable with tracking set to normal or slightly wide.

## 5. Interactions & Animations
- **Hover Micro-interactions:** Buttons and interactive cards must feel fluid. Use `transition-all duration-300 ease-in-out`. When hovering over cards, subtly change the background brightness rather than drastically shifting scale.
- **Fading Shimmer:** For active generation states or skeleton loaders, implement a horizontal moving gradient (shimmer effect) across components using an infinitely looping keyframe animation.