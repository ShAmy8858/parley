# Design

## Direction

**Product.** Parley talks to a visitor about going solar and turns the conversation into a scored CRM record while they type.

**Character.** Plain-spoken, exact, a little warm.

**World.** Two sheets of paper on a desk: the left one is the conversation, the right one is the intake form a salesperson fills in during a call. The neutrals are paper and pencil, the accent is the colour of a marking pen, and green means "filed". The page around the demo is the same desk: every section is made of those two sheets, the hairline between them and the marks on them.

**Moments.** Two, and both show the same idea.

1. The hero drawing. Real messages from the Roman Urdu test set drift toward the seam between the two sheets. When one arrives, the words a field came from are underlined in Ember, a line carries the value across, and it types into the record. A visitor sees what the product does before they type anything.
2. The console. A field writes itself into the record while its source phrase is underlined in the conversation, and the "Written to CRM" stamp lands when the write is confirmed.

The test-set band, the "How it works" scene and the product shots reuse those parts at rest. Everything else is quiet paper.

**Signature.** When a field is extracted, the exact words it came from are underlined in Ember in the visitor's message, and the record line shows which message it came from. Hovering or focusing either side highlights the other. The same underline appears wherever the page shows a message: the hero drawing, the test-set band, the console and the scene.

**Template test.** Swap the name for another product and the page stops making sense: the hero draws Roman Urdu messages turning into `monthly_bill_pkr` and `roof_ownership`, the band quotes the test set, the console fills a real record and the stamp says it went to the CRM. The PRD's Paper and Ember sit close to the cream-and-terracotta look that generated pages default to, so the rest pushes away from it: there is no serif, the accent is a hairline underline rather than a colour field, and the home page is built from the application's own split and record rather than an editorial layout.

## Tokens

Colours are the PRD's. Two PRD colours fail WCAG AA as small text on Paper, so each has a text variant; the PRD hue stays for its intended non-text job.

| Token | Light | Dark | Use | Contrast on bg (light / dark) |
|---|---|---|---|---|
| `--paper` | `#F6F3EC` Paper | `#161613` | Page, conversation sheet | |
| `--sheet` | `#FBFAF6` | `#1D1D19` | Record sheet, inputs, cards | |
| `--tint` | `#EFEAE0` | `#2A2924` | Hover and source highlight | |
| `--ink` | `#1B1B18` Ink | `#F1EEE6` | Primary text, primary button | 15.6 / 15.6 |
| `--ink-2` | `#66625A` | `#B4AEA2` | Secondary text | 5.48 / 8.22 |
| `--dust` | `#8A857A` Dust | `#8A857A` | Icons, input borders, large muted text only | 3.31 / 4.94 |
| `--rule` | `#DDD7CA` Rule | `#34332D` | Hairlines (decorative) | |
| `--ember` | `#E4572E` Ember | `#EF6B45` | Source underline, focus ring, hot tier mark, the drawing's links | 3.32 / 5.92 (non-text, 3:1 needed) |
| `--ember-text` | `#B83D19` | `#F08A66` | Ember as small text, the primary button's hover fill | 5.09 / 7.37 |
| `--moss` | `#2E7D5B` Moss | `#5DB88C` | Stamp, written-to-CRM marks, a full record in the drawing | 4.51 / 7.51 |
| `--moss-text` | `#256A4C` | `#6CC79A` | Moss as small text | 5.84 / 8.87 |

Dark is designed, not inverted: the sheets become warm charcoal (`#161613`, `#1D1D19`), depth comes from the surface step instead of shadow, and Ember and Moss are lifted so they keep their meaning. The canvas drawing and the owner view's chart read the same values from `src/lib/palette.ts`, which a unit test keeps equal to the CSS.

**Type.** Bricolage Grotesque for headings (600), Instrument Sans for body and chat (400, 500), Spline Sans Mono for field names and values (400, 500). All from Google Fonts, self-hosted by `next/font`.

| Role | Family | Size | Line height |
|---|---|---|---|
| Hero (h1 on the home page) | Bricolage | `clamp(2.375rem, 1.5rem + 2.8vw, 4rem)`, tracking -0.02em | 1.04 |
| Display (section titles, other pages' h1) | Bricolage | `clamp(1.75rem, 1.2rem + 1.8vw, 2.75rem)` | 1.08 |
| h2 | Bricolage | `clamp(1.375rem, 1.1rem + 1vw, 1.875rem)` | 1.15 |
| h3 / sheet titles | Bricolage | 1.125rem | 1.3 |
| Body and chat | Instrument Sans | 1rem (17px for chat) | 1.55 |
| Small | Instrument Sans | 0.875rem | 1.45 |
| Field name and value | Spline Sans Mono | 0.8125rem | 1.5 |

Figures use `tabular-nums`. Headings use `text-wrap: balance` and paragraphs `text-wrap: pretty`. Sentence case everywhere, no letter-spaced uppercase.

**Spacing and edges.** 4 px grid through Tailwind's default scale. Inside a group 8 to 12 px, between groups 24 to 32 px. Every section uses the same gutter as the header and the console (20 px on phones, 32 px from 768 px up) and runs full width, so content edges line up down the whole page; long text is held to a readable measure instead of the section being centred in a narrower box.

**Shape.** `--radius-sm: 4px` for inputs and buttons, `--radius-md: 8px` for the mobile sheet's top corners and the product shots' top corners. The sheets themselves are square: paper edges. Shadows only where something sits on the paper: the mobile sheet, and the product shots (`--shot-shadow`, soft and neutral). In dark the shots get a hairline instead.

**Icons.** Lucide, 16 px, stroke 1.75, coloured as their text. An arrow only on a link that leaves the site (Source, the runbook).

## Motion plan

The PRD's section 8 says: "Field values type in over 200 ms. A small stamp lands on the record once the write is confirmed. Nothing else moves." The skill's section 8.7 asks for smooth, live marketing pages and draws its own line: marketing surfaces may be rich, while application surfaces where people work get functional motion only. Both are kept by applying each to its own surface (decision 18):

- **The console** is the application, so it moves exactly as the PRD says: values type in, the stamp lands, and on a phone the record sheet slides up. Nothing in it is ambient.
- **The owner view** is a work surface: the chart's bars grow once when it loads and the four figures tween. Nothing else.
- **The home page around the console** is the marketing surface, with the 8.7 patterns below.

One motion language for all three: the same easing and durations, defined as tokens.

`--ease: cubic-bezier(0.16, 1, 0.3, 1)` (entrances, hovers, fills; Tailwind `ease-out`), `--ease-io: cubic-bezier(0.65, 0, 0.35, 1)` (moves between two states), `--dur-press: 120ms`, `--dur-hover: 240ms`, `--dur-type: 200ms`, `--dur-stamp: 320ms`, `--dur-sheet: 240ms`, `--dur-reveal: 480ms`, `--dur-fill: 600ms`, `--dur-hero: 640ms`, `--stagger: 70ms`.

**Application surfaces**

| Motion | Spec | Reduced motion |
|---|---|---|
| Field value types in | `clip-path` wipe in `steps(n)` over 200 ms, n = characters | Appears at once |
| Stamp lands | `transform: scale(1.35) rotate(-8deg)` to `scale(1) rotate(-4deg)`, opacity 0 to 1, 320 ms | Appears at once |
| Mobile record sheet | Slides up 240 ms (a sheet opening is a state change, not decoration) | Fades 120 ms |
| Owner view chart | Bars grow once on load, 700 ms, 35 ms apart | Drawn at once |
| Owner view figures | Tween from the old value to the new one, 1100 ms, when an action changes them (a retry, the queue running); on load they are left as they are | Final figure |

There is no typing-dots indicator. Between sending and the first token the agent's line shows a static "Reading your message" in `--ink-2`, which is replaced by the first token.

**The home page**

| Pattern | Spec | Reduced motion, no JavaScript |
|---|---|---|
| Smooth scrolling | Lenis with in-page anchors. The transcript and record scroll natively (`data-lenis-prevent`). Home page only | Off |
| Hero entrance | Once, on load, over about 1.1 s. Headline words rise through a mask 45 ms apart; the subhead, actions and fact line rise 20 px, 70 ms apart; the drawing scales up from 0.96. 640 ms each. CSS only, so it runs before hydration | Shown at once |
| Hero drawing | A canvas: the three hero visitors' messages from `showcase.json`, read by the rule-based reader at export time. Messages travel at 62 px/s, lean up to 14 px away from the pointer, and a lane stays free until its message has faded. Opens mid-conversation (run ahead until two fields are written). Pauses off screen, in a hidden tab, or with its Pause button. Device pixel ratio capped at 2 | One still frame of the first visitor, also when the browser asks to save data |
| Fill buttons | Two circles grow from opposite corners (the 8.7 recipe). Primary: Ink at rest, floods with `--ember-text`. Secondary: outlined, floods with Ink. Hover only on devices that hover; darkens on press | 1 ms |
| Link underline | Draws in from the left on hover and focus | Instant |
| Heading reveal | Section headings rise word by word through a mask when they enter the view; the full heading is in the page for screen readers | Visible |
| Scroll reveal | Some blocks (intros, cards, the rules table) fade up 24 px once, 70 ms apart within a group | Visible |
| Count-up | 1100 ms, real figures only (40 of 40, the estimate, the score). A figure already on screen when the page loads is not reset to zero | Final figure |
| Marquee | 13 test-set messages with their underlines and fields, a 110 s loop. Pauses on hover, on focus and with its Pause button | Stopped; scrolls by hand |
| Product shots | Rest tilted (6° back, 0.8° turn) and flatten on hover or focus, while the image zooms to 1.04 inside its frame and the external-link arrow nudges | Flat |
| Pinned scene | One per page: "How it works" pins its record beside six steps from 1024 px up, and the step at the middle of the screen sets what the record shows. CSS `position: sticky` and an IntersectionObserver (decision 25). Below 1024 px the record shows its finished state above the steps | The record changes step without transitions. Without JavaScript it shows the finished record |

Content never waits on an animation: the server renders every section visible, and the reveal styles apply only after the motion script marks the page.

## Wireframes

Home page, desktop, 1440 px. Each band is full width with the same 32 px gutter.

```
+--------------------------------------------------------------------------------------+
| [mark] Parley  Lead intake for a solar installer           Try it  How it works  Source ^ |
+-------------------------------------------+------------------------+-----------------+
|                                           | Messages               | Lead record 3/7 |
| Solar enquiries, written into the         |   bijli ka bill 45 hazar ~~~~~~~-> PKR 45,000 |
| CRM while the visitor types               |        apni chhat hai   | roof   own      |
|                                           |   Islamabad ->          | type   house    |
| Parley answers a homeowner in English     |                         | city   -        |
| or Roman Urdu, asks only for ...          |                         | ...             |
| [Talk to Roshni Solar] [See how it works] |                         |                 |
| It reads 40 of 40 messages ...            |                         |   [Pause]       |
+-------------------------------------------+------------------------+-----------------+
| From the test set: what visitors type, the words Parley quotes ...          [Pause] |
| < bill derh lakh tak chala jata hai  monthly_bill_pkr PKR 150,000 | maken apna hai ... > |
+-------------------------------------------+------------------------------------------+
| Talk to Roshni Solar  (fills the viewport, the PRD's 50/50 console)                  |
| Agent / You lines, underlined sources     | Lead record, estimate, score, CRM, stamp |
| [ Type your message ][Send]               |                                          |
+-------------------------------------------+------------------------------------------+
| One message, from the chat to the CRM                                                |
| 1 of 6  A visitor writes the way they talk | +--------------------------------------+ |
|   ...                                      | | You  msg 1  bijli ka bill 45 hazar   | |
| 2 of 6  Reading the message                | |----------------------------------------| |
|   ...  (scrolls past the pinned record)    | | Lead record  ...  [Written to CRM]   | |
+-------------------------------------------+------------------------------------------+
| What sales and the owner get                                                         |
| +------------------------------------------+ +-----------------------------------------+ |
| |  (tilted shot of a finished record)      | |  (tilted shot of the owner view)        | |
| |  A record a salesperson can call from    | |  An owner view that shows what came in  | |
| |  Fill one in                             | |  Read the runbook ^                     | |
| +------------------------------------------+ +-----------------------------------------+ |
+--------------------------------------------------------------------------------------+
| The rules are written down, and tested                                               |
| How a lead is scored (table)              | The Roman Urdu test set  40 of 40 ...    |
+--------------------------------------------------------------------------------------+
| Parley is a portfolio project ...                          Privacy  Source  MIT licence |
+--------------------------------------------------------------------------------------+
```

The console itself, unchanged from the PRD: a 50/50 split with a hairline, the conversation on the left and the record on the right.

```
+---------------------------------------+----------------------------------------+
| Talk to Roshni Solar                  | Lead record                 P-7F3A2C   |
| Parley is the agent answering. ...    | Handed to sales      [Written to CRM]  |
| Roshni Solar is a made-up installer.  |                      (stamp, -4 deg)   |
|---------------------------------------|----------------------------------------|
| Agent    Salaam. What is your monthly | monthly_bill_pkr   PKR 45,000    msg 1 |
|          electricity bill, roughly?   | roof_ownership     own           msg 2 |
| You      bijli ka bill 45 hazar ata   | property_type      house         msg 3 |
|          hai, solar lagwana hai       | city               Islamabad     msg 4 |
|                     ~~~~~~~~ (ember)  | timeline           -                   |
| Agent    45,000 rupay mahana, theek   | name               -                   |
|          hai. Chhat aap ki apni hai?  | phone              -                   |
|                                       |----------------------------------------|
|                                       | Estimate (rough)                       |
|                                       | 7 kW  PKR 0.98 million  2.3 years      |
|                                       |----------------------------------------|
|                                       | Score  -- until confirmed              |
|---------------------------------------| CRM    Contact, deal and note written  |
| [ Type your message           ][Send] |                                        |
| Demo: use made-up details.            |                                        |
+---------------------------------------+----------------------------------------+
```

Mobile, 390 px: the bands stack. The hero text comes first and the drawing sits below it, with the record under the messages. The console fills the screen: the conversation, the composer and a record bar docked at the bottom showing the count; tapping the bar slides the full record up. A source link in the sheet closes it, scrolls to the message and moves focus there.

```
+----------------------------------+
| Talk to Roshni Solar             |
|----------------------------------|
| Agent  Salaam. What is your      |
|        monthly bill, roughly?    |
| You    bijli ka bill 45 hazar    |
|        ~~~~~~~~                  |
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
| Home page | Every section is server-rendered from exported JSON (`src/content`), so it does not wait on the API; only the console does | | | |

## Media

The product shots on the home page (`public/media/record-*.png`, `owner-*.png`) and the README images (`docs/media`) are screenshots of the real app running locally against the demo CRM, with made-up visitors. The record is cropped from the console at 1440 x 900 after the demo script; the owner view is taken at 720 px wide so its text stays legible at card size. Light and dark versions are served by `prefers-color-scheme`.

## Third-party components

| What | Source | Licence |
|---|---|---|
| Radix Dialog (mobile sheet) | `@radix-ui/react-dialog` | MIT |
| Lenis (smooth scrolling on the home page) | `lenis` | MIT |
| Lucide icons | `lucide-react` | ISC |
| Apache ECharts (owner view chart, bar chart only, SVG renderer) | `echarts` | Apache 2.0 |
| Bricolage Grotesque, Instrument Sans, Spline Sans Mono | Google Fonts | SIL OFL 1.1 |

GSAP and ScrollTrigger were considered for the pinned scene and left out: GSAP is free to use but under its own "no charge" licence, not an open-source one, and this repository is MIT throughout (decision 25).

The fill button follows the recipe in the skill's section 8.7. The reference sites' behaviour was matched by eye; none of their code, copy, images or branding is used.

No shadcn/ui components were generated: the interface needs one dialog and a few buttons, which are written directly against the tokens.
