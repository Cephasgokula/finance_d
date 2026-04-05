# UX Guidelines

## Purpose

This guide combines two sources:

- the intended experience described in `Finance_Dashboard_UXUI_Design.pdf`
- the current implementation in `app/static/index.html`, `app/static/app.js`, and `app/static/styles.css`

Use it to:

- understand the UX the product is aiming for
- document what the SPA currently does
- identify design gaps that are still open

## Core UX Principles

The UX PDF describes five principles that fit the product well and align with the current implementation:

- trustworthy presentation for financial data
- progressive disclosure by role
- efficiency-first workflows for analysts and admins
- clear visual distinction between positive and negative financial signals
- accessibility through keyboard-friendly controls, readable contrast, and reduced visual noise

## Role-Based Information Architecture

### Implemented navigation

The SPA uses hash-based routing and hides unavailable routes from navigation instead of disabling them.

| Role | Visible routes | Current behavior |
|------|----------------|------------------|
| `VIEWER` | `Dashboard` | Records and Users are hidden |
| `ANALYST` | `Dashboard`, `Records` | Users is hidden |
| `ADMIN` | `Dashboard`, `Records`, `Users` | Full navigation |

If a user manually enters an unsupported route, `handleRouteChange()` redirects them to `#dashboard` and shows a warning toast.

### UX rule

Keep unauthorized actions out of the primary UI. Use redirection and plain-language messaging only as a fallback.

## Current User Journeys

### 1. Login

Current behavior:

- the auth screen shows seeded credentials for all three roles
- the default form is prefilled with the admin account for easy local testing
- successful login stores the session in `localStorage`

Guideline:

- preserve the fast local onboarding flow in development
- remove or environment-gate credential hints in production

### 2. First-login password change

Current behavior:

- `ANALYST` and `VIEWER` users land on a dedicated password-change screen after login
- the app prevents access to the main workspace until the password is updated
- after success, the app clears the session and asks the user to sign in again

Guideline:

- keep this flow isolated and explicit
- avoid rendering blocked workspace content behind an overlay

### 3. Dashboard

Current behavior:

- every role sees a welcome header, role badge, summary metrics, recent activity, and a monthly chart
- the chart redraws on resize
- the SPA loads dashboard summary and monthly data in parallel

Design intent from the UX PDF:

- support monthly and weekly trend toggles
- show richer quick actions for admins
- provide more detailed recent activity for higher-privilege roles

Guideline:

- keep the dashboard readable first
- add interaction density by role, not by one-size-fits-all widgets

### 4. Records

Current behavior:

- viewers cannot access the page
- analysts can list and filter records
- admins can create, edit, and soft-delete records
- filters support type, category, description, date range, and amount range
- create and edit actions use a shared modal form

Design intent from the UX PDF:

- export actions
- row-level detail drawers
- deleted-records view
- undo for soft delete
- bulk actions

Guideline:

- treat the current page as the minimum viable ledger workflow
- add advanced actions progressively without making the baseline table harder to scan

### 5. Users

Current behavior:

- only admins see the page
- admins can create users in a modal
- admins can reset passwords and copy the temporary password
- the frontend refreshes the list after creation or reset

Backend capabilities not yet surfaced cleanly in the current SPA:

- activate or deactivate users with `PATCH /api/v1/users/{id}/status`
- soft-delete users with `DELETE /api/v1/users/{id}`

Design intent from the UX PDF:

- inline or modal editing
- explicit status controls
- confirmation patterns for activation changes

Guideline:

- expose status and lifecycle controls in the UI before adding more decorative polish to admin flows

## Interaction Patterns

### Feedback and messaging

Current implementation uses transient toast messages for:

- login success or failure
- password copy success or fallback warning
- unauthorized route access
- create, update, reset, and delete outcomes

Guideline:

- keep toast text short and action-oriented
- use inline validation inside forms for field issues
- reserve browser confirmation dialogs for destructive actions only until a custom confirmation pattern is added

### Modal behavior

Current implementation:

- uses native `<dialog>` elements for user and record flows
- switches modal panes for create-user and reset-password states
- reuses the record modal for both create and edit

Guideline:

- keep modals focused on one task
- prefill edit forms with existing data
- add unsaved-change protection before expanding record editing further

### Filtering

Current implementation:

- applies filters as a full form submit
- supports clear-all reset
- persists filter values in SPA state during the session

Design intent from the UX PDF:

- active filter chips
- faster filter affordances
- debounced search

Guideline:

- add visible active-filter chips first
- then add debounced description search if table size or latency makes it worthwhile

## Visual Language

### Current frontend palette

The implemented CSS uses a warm editorial palette rather than the colder blue-gray palette from the UX PDF.

Key current tokens in `styles.css`:

- background: warm beige and ivory gradients
- primary action: `--blue`
- positive/accent: `--teal`
- warning/accent: `--amber`
- destructive/accent: `--rose`
- role colors:
  - admin: blue
  - analyst: teal
  - viewer: muted gray

### Typography

Current implementation:

- serif display styling for major headings
- sans-serif body and control text
- large hero headline on the auth screen

Guideline:

- preserve the contrast between editorial headings and practical interface copy
- keep tables and forms visually quieter than landing and hero sections

### Motion

Current implementation includes subtle entrance and hover motion, plus chart redraw behavior.

Design intent from the UX PDF recommends restrained motion:

- page transitions around 300ms
- smooth modal motion
- count-up or progressive reveal for dashboard metrics

Guideline:

- use motion to reinforce hierarchy, not to decorate every control
- prefer short transitions and clear state changes

## Accessibility Guidance

Current strengths:

- semantic form labels are present
- buttons and dialogs use native HTML elements
- inaccessible routes are removed from nav rather than left disabled

Areas to improve:

- make toast announcements reliably perceivable for assistive technology and verify timing for `aria-live="polite"`
- verify keyboard focus management when dialogs open and close
- verify contrast ratios for muted text over translucent panels
- add reduced-motion handling for animated surfaces and chart transitions

## Mobile and Responsive Behavior

Current implementation already uses:

- responsive CSS grids
- flexible panels and wrapped nav pills
- modal and auth layouts that collapse more naturally on narrower screens

Guideline:

- keep record filters vertically stackable on mobile
- prioritize dashboard summary cards and recent activity before charts on small screens
- avoid side-by-side dense tables on phones without horizontal overflow handling

## Implemented vs Planned UX

Use this table when planning follow-up work.

| Area | Implemented now | Planned or suggested next |
|------|------------------|---------------------------|
| Role-aware nav | Yes | Keep |
| Password-change gate | Yes | Keep |
| Monthly chart | Yes | Keep |
| Weekly chart in UI | No | Add route-level toggle using existing API |
| Record CRUD modal | Yes | Add unsaved-change protection |
| Record filters | Yes | Add active chips and optional debounce |
| Export | No | Add for analyst and admin if needed |
| Deleted records view | No | Add admin trash view if restore becomes important |
| Bulk record actions | No | Add only if dataset size justifies it |
| User reset password UI | Yes | Keep |
| User status toggle UI | No | Add using existing backend endpoint |
| User delete UI | No | Add with confirmation and audit-aware messaging |

## UX Recommendations for the Next Iteration

1. Add admin controls for user status updates and soft deletion, because the backend already supports them.
2. Expose the weekly dashboard view, because the backend analytics endpoint is already implemented.
3. Add active-filter chips and a clearer empty-state treatment on the records page.
4. Replace native destructive confirmations with a consistent in-app confirmation pattern.
5. Add explicit accessibility work for focus states, reduced motion, and toast announcements.
