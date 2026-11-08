# Regression guardrails

Generalized lessons distilled from a review of past sessions where a proposed fix or rewrite turned out to be poor, hacky, or had to be redone. No project-specific file paths, session IDs, commit hashes, or ticket numbers — these are meant to apply to any future work, not to document one incident.

The recurring shape behind the costliest failures: **label existing code a "hack" → rewrite it with confidence → validate only against your own assumptions → the user finds the regression your validation didn't cover.** The fix isn't to rewrite more carefully — it's to widen what counts as "validated" before calling something done.

---

## 1. Understand before you delete

Before removing or rewriting something you've judged to be a "hack" or a workaround, figure out *why it's there*. A rule scoped to a specific breakpoint or condition can look like a rare edge case handler when it's actually the effective style for the most common case (e.g. the rule that "only" applies at one width is in fact what desktop users see). Deleting it on the assumption that it's dead weight silently removes the real behavior, not a redundant one.

Practical check: before deleting a scoped rule, verify what would render without it, at the specific widths/conditions it targets — don't reason from the rule's *name* or its apparent narrowness.

## 2. Your own validation has known blind spots

Automated checks and browser-automation validation run in the agent's own environment. They routinely miss:
- Real touch-device interaction (tap targets, event bubbling/containment logic that behaves differently than mouse clicks)
- Variance across specific tablet/intermediate resolutions, as opposed to the few breakpoints the agent thought to test
- The user's actual device/browser/environment, which can differ from the automation harness in ways that matter for timing- or viewport-sensitive code

Treat "I validated it and it passed" as necessary, not sufficient. When a change touches responsive layout, touch interaction, or timing-sensitive behavior, explicitly test the awkward middle cases (not just the smallest and largest breakpoints) before calling it done.

## 3. Watch for circular sizing dependencies in CSS

A `calc(100% + Npx)` (or equivalent) applied to an element whose size already derives from its own container can create a feedback loop inside a grid or flex layout — the element grows, which grows the container, which grows the element again, compounding into runaway sizes. If an element needs to visually overflow its container, take it out of layout flow (e.g. a scoped `position: absolute`) rather than compensating with arithmetic on an in-flow size.

## 4. Don't stack a patch on top of a wrong threshold

When a fixed numeric assumption (a breakpoint, a margin, a compensating padding value) doesn't cover the real case, the usual root cause is that the number itself is wrong — not that it needs a second patch layered on top. Adding a compensating rule to paper over an incorrect threshold usually means both rules need to be revisited once the real number is found, and the patch should be removed rather than kept alongside the corrected value.

## 5. Be conservative around components coupled to a protected fixed element

Some layout changes can inadvertently push, cover, or hide a fixed-position element that serves a critical, protected function (a legal disclosure drawer, a persistent overlay, anything explicitly marked "do not modify"). For this class of problem:
- Prefer a mechanism already proven elsewhere (e.g. a JS-computed reservation of space) over a CSS-only, static-breakpoint approach — static breakpoints tend to hide load-timing races and don't generalize across the full range of viewport sizes.
- Never modify the protected element itself to accommodate a change elsewhere; solve it entirely on the side that's actually changing.
- If a first CSS-only attempt at this class of problem fails once, treat that as a signal to change approach rather than trying to patch the same static-breakpoint strategy again.

## 6. Spike composite data shapes against schema constraints before planning

When a builder/CMS/visual-editing system has a restricted schema (for example, only allowing a single field type per array item, or rejecting nested composite objects), don't discover this after writing a full implementation plan around a richer shape. Run a small feasibility spike — try to actually save the proposed data shape in the target system — before committing a plan to it. If the spike fails, the fallback (a different data mechanism, e.g. child slots instead of a composite array) should be decided consciously, not discovered mid-implementation.

## 7. Respect the direction of generated config

When hand-editing a config file that's normally generated/exported from a live system's database state, never run the export command immediately after the manual edit — the live system's state will silently overwrite what you just wrote, discarding the edit with no error. The safe order is: apply the edit as data in the live system (import/apply it), verify it took effect, and only then export/regenerate the file from that live state.

## 8. Structural refactors can silently break interactive states

Changing the markup/DOM structure of a component (not just its static styling) can break hover, focus, or other interactive states even when the CSS rules governing those states are completely untouched — the breakage comes from cascade, stacking-context, or coverage side effects of the new structure (e.g. a resized element now visually covers what used to be visible underneath it). After any structural/markup refactor, explicitly re-check interactive states, not just the static appearance — a diff showing the relevant CSS is unchanged is not proof the interactive behavior still works.

## 9. Synthetic paths don't always exercise the real code path

A literal or synthetic input that mimics an error condition (e.g. a URL path that looks like a status code) can be served by different code than the real condition it resembles, and can return a different status entirely. When verifying a fix for an error condition, test both the synthetic-looking input and the condition that actually triggers it in production — don't assume they're equivalent just because they look the same to a human.

---

## Before declaring a risky change done

- Named the rule/element you're removing and confirmed why it existed, not just that it looked redundant.
- Tested beyond the breakpoints/cases you assumed mattered, including touch and mid-range viewport sizes where relevant.
- If you added a compensating value on top of another value, checked whether the underlying number was actually wrong instead.
- If a protected/fixed element could be affected, confirmed the fix lives entirely on the other side and doesn't touch it.
- If you're introducing a new data shape into a constrained system, confirmed via a small spike that it's supported.
- If you hand-edited a generated config file, confirmed the apply/verify/export order rather than exporting immediately.
- After a structural refactor, re-checked interactive states, not just static layout.
- If testing an error-path fix, checked the real trigger condition, not only a synthetic stand-in for it.
