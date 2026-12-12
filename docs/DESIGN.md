# Design

## Direction

**Product.** Parley talks to a visitor about going solar and turns the conversation into a scored CRM record while they type.

**Character.** Plain-spoken, exact, a little warm.

**World.** Two sheets of paper on a desk: the left one is the conversation, the right one is the intake form a salesperson fills in during a call. The neutrals are paper and pencil, the accent is the colour of a marking pen, and green means "filed".

**Moments.** One: a field writing itself into the record while its source phrase is underlined in the conversation. Everything else is quiet paper.

**Signature.** When a field is extracted, the exact words it came from are underlined in Ember in the visitor's message, and the record line shows which message it came from. Hovering or focusing either side highlights the other. The "Written to CRM" stamp is the second and last thing that moves.

**Template test.** Swap the name for another product and the screen stops making sense: the transcript has Roman Urdu with underlined phrases, the record has `monthly_bill_pkr` and `roof_ownership`, the stamp says it went to the CRM. It does not fall into the cream-serif-terracotta look: there is no serif, the accent is a hairline underline rather than a colour field, and the layout is an application split, not an editorial page.

## Tokens

Colours are the PRD's. Two PRD colours fail WCAG AA as small text on Paper, so each has a text variant; the PRD hue stays for its intended non-text job.

| Token | Light | Dark | Use | Contrast on bg (light / dark) |
|---|---|---|---|---|
| `--paper` | `#F6F3EC` Paper | `#161613` | Page, conversation sheet | |
| `--sheet` | `#FBFAF6` | `#1D1D19` | Record sheet, inputs | |
| `--tint` | `#EFEAE0` | `#2A2924` | Hover and source highlight | |
| `--ink` | `#1B1B18` Ink | `#F1EEE6` | Primary text, primary button | 15.6 / 15.6 |
| `--ink-2` | `#66625A` | `#B4AEA2` | Secondary text | 5.48 / 8.22 |
| `--dust` | `#8A857A` Dust | `#8A857A` | Icons, input borders, large muted text only | 3.31 / 4.94 |
| `--rule` | `#DDD7CA` Rule | `#34332D` | Hairlines (decorative) | |
| `--ember` | `#E4572E` Ember | `#EF6B45` | Source underline, focus ring, hot tier mark | 3.32 / 5.92 (non-text, 3:1 needed) |
| `--ember-text` | `#B83D19` | `#F08A66` | Ember as small text | 5.09 / 7.37 |
| `--moss` | `#2E7D5B` Moss | `#5DB88C` | Stamp, written-to-CRM marks | 4.51 / 7.51 |
| `--moss-text` | `#256A4C` | `#6CC79A` | Moss as small text | 5.84 / 8.87 |

Dark is designed, not inverted: the sheets become warm charcoal (`#161613`, `#1D1D19`), depth comes from the surface step instead of shadow, and Ember and Moss are lifted so they keep their meaning.

**Type.** Bricolage Grotesque for headings (600), Instrument Sans for body and chat (400, 500), Spline Sans Mono for field names and values (400, 500). All from Google Fonts, self-hosted by `next/font`.

| Role | Family | Size | Line height |
|---|---|---|---|
| Display (h1) | Bricolage | `clamp(1.75rem, 1.2rem + 1.8vw, 2.75rem)` | 1.08 |
| h2 | Bricolage | `clamp(1.375rem, 1.1rem + 1vw, 1.875rem)` | 1.15 |
| h3 / sheet titles | Bricolage | 1.125rem | 1.3 |
| Body and chat | Instrument Sans | 1rem (17px on desktop chat) | 1.55 |
| Small | Instrument Sans | 0.875rem | 1.45 |
| Field name and value | Spline Sans Mono | 0.8125rem | 1.5 |

Figures use `tabular-nums`. Headings use `text-wrap: balance`. Sentence case everywhere, no letter-spaced uppercase.

**Spacing.** 4 px grid through Tailwind's default scale. Inside a group 8 to 12 px, between groups 24 to 32 px.

**Shape.** `--radius-sm: 4px` for inputs and buttons, `--radius-md: 8px` for the mobile sheet top corners. The sheets themselves are square: paper edges. No shadows in light except the mobile sheet (`0 -1px 0 var(--rule)` plus a soft 12 px neutral shadow); none in dark.

**Icons.** Lucide, 16 px, stroke 1.75, coloured as their text.

## Motion plan

The PRD wins over the skill's section 8.7 here: "Field values type in over 200 ms. A small stamp lands on the record once the write is confirmed. Nothing else moves." So there is no hero field, no scroll reveal, no smooth scrolling and no fill-button flood. Colour changes on hover and focus are not movement and are allowed (120 to 240 ms, named properties only).

| Motion | Spec | Reduced motion |
|---|---|---|
| Field value types in | `clip-path` wipe in `steps(n)` over 200 ms, n = characters | Appears at once |
| Stamp lands | `transform: scale(1.35) rotate(-8deg)` to `scale(1) rotate(-4deg)`, opacity 0 to 1, 320 ms, `--ease-out` | Appears at once |
| Mobile record sheet | Slides up 240 ms `--ease-out` (a sheet opening is a state change, not decoration) | Fades 120 ms |

Tokens: `--ease: cubic-bezier(0.16, 1, 0.3, 1)` (Tailwind: `ease-out`), `--dur-press: 120ms`, `--dur-hover: 240ms`, `--dur-type: 200ms`, `--dur-stamp: 320ms`.

There is no typing-dots indicator. Between sending and the first token the agent's line shows a static "Reading your message" in `--ink-2`, which is replaced by the first token.

## Wireframes

Desktop, 1440 px: a 50/50 split with a hairline. The console fills the viewport below a slim header; "How it works" follows below the fold.

```
+--------------------------------------------------------------------------------+
| [mark] Parley   Lead intake for a solar installer              How it works   Source -> |
+---------------------------------------+----------------------------------------+
| Talk to Roshni Solar                  | Lead record                 P-7F3A2C   |
| Parley is the agent answering. ...    | Handed to sales      [Written to CRM]  |
| Roshni Solar is a made-up installer.  |                      (stamp, -4 deg)   |
|---------------------------------------|----------------------------------------|
| Agent    Assalam o alaikum. What is   | monthly_bill_pkr   PKR 45,000    msg 1 |
|          your monthly electricity     | roof_ownership     own           msg 2 |
|          bill, roughly?               | property_type      house         msg 3 |
| You      bijli ka bill 45 hazar ata   | city               Islamabad     msg 4 |
|          hai, solar lagwana hai       | timeline           -                   |
|                     ~~~~~~~~ (ember)  | name               -                   |
| Agent    Theek hai. Chhat aap ki apni | phone              -                   |
|          hai ya ghar kiraye par hai?  |----------------------------------------|
|                                       | Estimate (rough)                       |
|                                       | 7 kW  PKR 0.98 million  2.3 years      |
|                                       |----------------------------------------|
|                                       | Score  -- until confirmed              |
|                                       |----------------------------------------|
|---------------------------------------| CRM    Contact, deal and note written  |
| [ Type your message           ][Send] |                                        |
| Demo: use made-up details.            |                                        |
+---------------------------------------+----------------------------------------+
```

Mobile, 390 px: the conversation fills the screen. The record is a sheet docked at the bottom showing the count; tapping it slides the full record up.

```
+----------------------------------+
| [mark] Parley  How it works  Source |
+----------------------------------+
| Talk to Roshni Solar             |
|----------------------------------|
| Agent  Assalam o alaikum. What   |
|        is your monthly bill?     |
| You    bijli ka bill 45 hazar    |
|        ~~~~~~~~                  |
| Agent  Theek hai. Chhat ...      |
|                                  |
|----------------------------------|
| [ Type your message    ][Send]   |
|----------------------------------|
| Lead record   4 of 7 fields   ^  |
+----------------------------------+

Sheet open:
+----------------------------------+
| Lead record                    x |
| P-7F3A2C, 7 of 7 fields, Hot     |
| [Written to CRM]                 |
| monthly_bill_pkr  PKR 45,000     |
| ...                              |
| Estimate, Score, CRM             |
+----------------------------------+
```

Owner view, desktop: a work surface. Four summary figures, conversations by day (a stacked bar chart with a table behind "Show the numbers"), the tier share bar, the queue and fault controls, the outbox table (stuck and dead first, each with Retry), recent handoffs and recent leads. It is not linked from the public header: the owner opens `/admin` and signs in. On a phone the wide tables scroll inside their own box.

The stamp sits in the record's header, not in the CRM block, so it lands in view however far down the record is scrolled (the first render had it below the fold at 1440 x 900).

## States

| View | Loading | Empty | Error | Partial |
|---|---|---|---|---|
| Console | "Waking the server" with real elapsed seconds while `/healthz` is slow; after 90 s it says the server may be down and keeps trying | Agent greeting and three starter messages | A line above the composer says what failed (rate limit, reply cut off, offline); the message goes back into the box to send again | Quota notice when the model is replaced by the rules fallback |
| Record | Field rows show `-` | "Nothing captured yet" and "Fields appear here as the visitor mentions them" | A failed status check keeps the last record and retries with a longer wait | CRM block shows "Retrying, attempt 2 of 5, in 40 s" |
| Owner view | Server-rendered, skeleton not needed | Each list says what will appear in it | "The API did not answer" with the status and a reload link | |

## Third-party components

| What | Source | Licence |
|---|---|---|
| Radix Dialog (mobile sheet) | `@radix-ui/react-dialog` | MIT |
| Lucide icons | `lucide-react` | ISC |
| Apache ECharts (owner view chart, bar chart only, SVG renderer) | `echarts` | Apache 2.0 |
| Bricolage Grotesque, Instrument Sans, Spline Sans Mono | Google Fonts | SIL OFL 1.1 |

No shadcn/ui components were generated: the interface needs one dialog and a few buttons, which are written directly against the tokens.
