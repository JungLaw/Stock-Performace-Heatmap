## Summary WILLR Signals
:small[[ToC](#toc-willr)| [Full Signal rules](#willr14-rule-translation) | [Secondary Metrics](#secondary-metrics) | Related: [Williams R% (original notes)](#williams-r-original-notes) & [Understanding Williams %R](#understanding-williams-r)]

**Williams %R (WILLR)** measures where the latest closing price sits within its own recent high-low price range.
- A reading near :gray-background[0] means a close near the recent high; a reading near :gray-background[-100] means a close near the recent low.
- A reading of :gray-background[-50] means the close is halfway between them. It does not measure the stock's percentage return or tell you whether price has already reversed.

The app uses WILLR(5), WILLR(14) and WILLR(20). The number in parentheses is the range lookback in trading observations. WILLR(14) is the balanced reference setting used throughout this guide. The three settings share the same range-position calculation but have different [primary Signal rules](#comparison-of-the-three-williams-r-settings).

|Bucket|What it answers|Indicators|
|---|---|---|
|**Momentum / oscillators**|Overbought/oversold, turning points|RSI, Stochastic, MACD, ROC, **Williams %R**, CCI, UO, DPO|
|**Trend direction**|Which way, and is there even a trend?|SMA, EMA, HMA|
|**Trend strength**|Is the trend strong enough to trust?|ADX|
|**Volatility**|How big are the swings, right now?|Bollinger Bands, ATR|
|**Volume / money flow**|Is real participation behind the move?|CMF, MFI, VWMA|
|**Sentiment / power balance**|Who's winning, bulls or bears?|Bull Bear Power|

**Start here:** The cell background identifies the project's five-state **Signal**. The printed number identifies today's range position. Additional font colors and symbols identify separate developments. Read the [Rule](#reading-rule-context-interpretation-and-bottom-line-together) for why the Signal qualified, then the **Context Interpretation** and **Bottom-line** to understand how the evidence fits together. A Buy or Strong Buy identifies a contrarian extreme, not an instruction to buy or proof that price has bottomed. Sell and Strong Sell identify high-end stretch or rollover, not a guarantee of decline.

### Primary Signal Summary
(:small[[Parent](#summary-willr-signals) | [Detailed WILLR(14) rules](#willr14-rule-translation) | [Other settings](#comparison-of-the-three-williams-r-settings)])

**WILLR(14) — primary / balanced setting**

| Signal | Literal trigger | Layman's translation | Rule logic | Bottom-line |
|---|---|---|---|---|
| [**Strong Buy (+2)**](#strong-buy-willr) | :blue-background[WILLR < -90] now and 3 of last 4 readings below -90 | Price has repeatedly closed very near its recent low and is still there. | Current extreme plus four-observation persistence (one interruption allowed). | Persistent extreme-low condition; not confirmed recovery. |
| [**Buy (+1)**](#buy-willr) | :blue-background[WILLR < -97] or both last 2 below -90, with the four-observation helper result below 3 | Price is exceptionally close to the low now or has stayed close for two readings. | Severity OR short persistence; longer Strong Buy persistence has not qualified. | Extreme-low condition. |
| [**Neutral (0)**](#neutral-willr) | :blue-background[-90 ≤ WILLR < -7] OR :blue-background[-97 ≤ WILLR < -90] with neither persistence route qualified | Price may be in the broad non-extreme range **or** very low without enough severity/persistence. | Two paths; Neutral is not necessarily the midpoint. | Not qualified for a directional primary Signal. |
| [**Sell (−1)**](#sell-willr) | :blue-background[WILLR ≥ -7], unless Strong Sell qualifies | Price is very near the recent high. | Current level alone is sufficient. | Extreme-high condition; price need not be falling. |
| [**Strong Sell (−2)**](#strong-sell-willr) | :blue-background[WILLR ≥ -5] and current WILLR strictly below previous WILLR | Price is still very near the high, but its relative position has begun retreating. | High-end severity plus one-observation rollover. Overrides Sell. | Extreme-high rollover; not confirmed price reversal. |

The counts include today. The literal rules use the unrounded readings and observed-row history; incomplete count windows return a helper fallback of zero, not a measured count of zero. See [exact boundaries and incomplete history](#willr-exact-boundaries-and-missing-values).

**Other settings at a glance**

| Signal | WILLR(5) — severity | WILLR(20) — broader range and persistence |
|---|---|---|
| Strong Buy | ≤ −97 | < −99.9 OR current < −90 with 3 of last 4 below −90 |
| Buy | −97 < WILLR ≤ −95 | Current < −85 and both last 2 below −85, excluding both Strong Buy paths |
| Neutral | −95 < WILLR < −5 | −85 ≤ WILLR < −10, or insufficient qualification at a lower reading |
| Sell | ≥ −5, unless Strong Sell | ≥ −10, unless Strong Sell |
| Strong Sell | ≥ −5 and falls from prior observation | ≥ −5 and falls from prior observation |

For complete executable expressions and distinctions, see [Comparison of the Three Williams %R Settings](#comparison-of-the-three-williams-r-settings). A valid score may be Neutral even when an extreme or a new secondary event is important. Missing is not Neutral.

### Summary Important WILLR Patterns
(:small[[Parent](#summary-willr-signals) | [Ten investigation tiers](#willr-priority-summary-what-deserves-attention-first) | [Most important specific patterns](#willr-at-a-glance-combinations) | **[Visual lookup](#willr-visual-pattern-lookup)**])

These representative cells show the actual display channels. Values are examples, not threshold ranges; the Signal depends on the selected period and history. A plain number can require hover evidence to distinguish patterns.

| Priority family | What it looks like | What it tells you / inspect next |
| --- | --- | --- |
| **1** — Misleading apparent relief | ${\fcolorbox{#006400}{#006400}{\textcolor{#40E0D0}{\textsf{−96.56}}}}$ / ${\fcolorbox{#8B0000}{#8B0000}{\textcolor{#A000A0}{\textsf{−4.20}}}}$ | Apparent improvement from a low, or apparent retreat from a high, is not supported by actual price. Rolling High/Low and price movement; [Example A](#example-a-spy-strong-buy-while-price-continues-falling). |
| **2** — Structural conflict | ${\fcolorbox{#90EE90}{#90EE90}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−99.32}}}}$ / ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#FFFFFF}{\textsf{−4.00}}\textcolor{#000060}{\textsf{ ◆}}}}$ | The contrarian extreme and the new oscillator development point against each other. Origin, reaction break, intervening extremes; [Example J](#example-j-spy-buy-with-bearish-midpoint-crossing). |
| **3** — Compatible events in Neutral | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−36.87}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ / ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−54.86}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | Two different oscillator questions are answered in the same direction. Check actual Price direction and broader trend; [Example F](#example-f-spy-simultaneous-bullish-events), [Example I](#example-i-spy-bearish-structural-development). |
| **4** — Structural event lacks price confirmation | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#40E0D0}{\textsf{−37.00}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ / ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#A000A0}{\textsf{−63.00}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | Oscillator structure improves while price falls, or deteriorates while price rises. [Moving-range mechanics](#pricewillr-alignment-and-moving-range-context); [visual lookup](#willr-visual-pattern-lookup). |
| **5** — Ongoing pressure | ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−98.00}}}}$ / ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#FFFFFF}{\textsf{−2.00}}}}$ | An extreme can intensify during a strong trend. [Extreme-zone duration](#extreme-zone-entry-persistence-and-exit), EMA/SMA and ADX. |
| **6** — Structure without midpoint | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−54.13}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ / ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−38.00}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | A reaction break does not require a midpoint crossing. [Reaction level](#momentum-failure-without-a-midpoint-crossing); [Example E](#example-e-aapl-confirmed-bullish-momentum-failure-without-midpoint-crossing). |
| **7** — Qualified crossing | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−33.13}}}}$ / ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−92.47}}}}$ | Range-half transition is not necessarily a retest pattern. Fresh/repeated/intervening-extreme context; [Example D](#example-d-spy-bullish-midpoint-crossing). |
| **8** — Zone development | ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−99.32}}}}$ (hover: re-entry) | An extreme can start, continue, ease or recur. Actual duration, boundaries; [Example H](#example-h-extreme-zone-entry-persistence-and-exit). |
| **9** — Early structural change | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−74.88}}}}$ (hover: Developing) | An unsuccessful retest and first turn occurred without a strict reaction break. Reaction reference; [Example G](#example-g-developing-momentum-failure). |
| **10** — Routine or incomplete | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−42.00}}}}$ (or unavailable) | No annotation is not proof that all tests were eligible. [Rule and eligibility](#willr-secondary-metric-eligibility-and-missing-history). |

**Priority is information value, not a tested ranking of returns.** Use the [specific-pattern reference](#willr-at-a-glance-combinations) for the most important bullish, bearish, early and conflicting combinations. The [visual lookup](#willr-visual-pattern-lookup) covers additional common patterns. The colored cells in the tables are documentation representations; the PNG illustrations reproduce the accepted app alignment colors.

### Heatmap Cell Annotation Legend
(:small[[Parent](#summary-willr-signals) | [Full cell guide](#how-to-read-a-willr-heatmap-cell)])

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/heatmap_annotation_legend.png" alt="WILLR heatmap cell annotation legend. Illustrative values; the fixed alignment font colors match the app." width="500">
    <p><em>Figure 1. WILLR heatmap cell annotation legend. Illustrative values; the fixed alignment font colors match the app.</em></p>
</div>

| What appears                                                                         | What it means                                                                                                                                | What it does not mean                                   |
| ------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Background fill                                                                      | Primary Signal: +2 dark green, +1 light green, 0 gray, −1 light red, −2 dark red                                                             | Expected return or a new event                          |
| Numeric value                                                                        | Current WILLR on a −100 to 0 scale                                                                                                           | Percentage stock return or Signal score                 |
| ${\textcolor{Magenta}{\textsf{Magenta value}}}$                                      | [Bearish WILLR bias](#pricewillr-alignment-and-moving-range-context): Price rising / WILLR falling                                           | Formal pivot-based divergence or price reversal         |
| ${\textcolor{DarkCyan}{\textsf{Turquoise value}}}$                                   | [Bullish WILLR bias](#pricewillr-alignment-and-moving-range-context): Price falling / WILLR rising                                           | Proof price is recovering                               |
| $\large{\textcolor{black}{\textsf{▲}}}$ / $\large{\textcolor{black}{\textsf{▼}}}$    | Qualified bullish/bearish **[Midpoint Crossing](#midpoint-crossings-50)** on this date                                                       | Every ordinary crossing of −50                          |
| $\large{\textcolor{DodgerBlue}{\textsf{◆}}}$ / $\large{\textcolor{Red}{\textsf{◆}}}$ | Confirmed bullish/bearish **[Momentum Failure](#williams-r-momentum-failure)** on this date                                                  | Developing pattern, stock-price breakout or extra score |
| Hover-only fields                                                                    | Developing Momentum Failure, [extreme-zone lifecycle](#extreme-zone-entry-persistence-and-exit), flat/moving relationship and dated evidence | Additional background or numeric font marks             |

The numeric font colors are fixed across the five backgrounds (production magenta #A000A0 and turquoise #40E0D0). The written legend uses more legible documentation colors; arrow/diamond shades adapt to dark and light Signal backgrounds. All three annotation channels can coexist, but their meanings stay separate.

### Secondary Metrics at a Glance
(:small[[Parent](#summary-willr-signals) | [Full mechanics and examples](#secondary-metrics)])

| Secondary evidence    | Question it answers                                                                               | Information value                                                                            | Read more                                                                |
| --------------------- | ------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| Midpoint Crossing     | Did WILLR enter the opposite half of the range after a recent extreme?                            | A relative positioning transition, including whether it is fresh or repeated.                | [−50 mechanics](#midpoint-crossings-50)                                  |
| Momentum Failure      | Did WILLR recover from an extreme, fail to reproduce it, then turn or break a reaction reference? | Developing pattern versus completed oscillator structure; may precede a midpoint transition. | [Stages and confirmation](#williams-r-momentum-failure)                  |
| Price/WILLR Alignment | Did price and WILLR move together or differently today?                                           | Separates actual price movement from changing range position.                                | [Moving-range mechanics](#pricewillr-alignment-and-moving-range-context) |
| Extreme-zone Context  | Is an extreme new, continuing, ending or returning?                                               | Adds chronological context even when the primary background is unchanged.                    | [Zone lifecycle](#extreme-zone-entry-persistence-and-exit)               |

### Six Step WILLR Reading Workflow
(:small[[Parent](#summary-willr-signals) | For more information, see: [Practical WILLR Reading Workflow and Worked Examples](#practical-willr-reading-workflow-and-worked-examples)])

| Step | Read | Question |
|---|---|---|
| **1** | Period, value and background | Which range is this, where did price close, and which Signal qualified? |
| **2** | Rule | What actual severity, persistence or rollover produced the score? |
| **3** | Font color, triangle, diamond | Did a disagreement or dated event qualify? |
| **4** | Hover event dates and values | Can I reconstruct the origin, crossing, retest or structural break? |
| **5** | Price/WILLR direction, rolling boundaries and zone duration | Is price confirming the oscillator, or is its apparent movement a relative-range effect? Is an extreme persisting? |
| **6** | Context Interpretation and Bottom-line | How do the facts fit together, including any tension? |

### Guide Map
(:small[[Parent](#summary-willr-signals)])

| I want to… | Go to… |
|---|---|
| Recognize an important pattern | [Patterns to recognize immediately](#the-willr-patterns-you-should-recognize-immediately) · [Most important specific patterns](#willr-at-a-glance-combinations) · [Visual pattern lookup](#willr-visual-pattern-lookup) |
| Decode an unfamiliar cell | [How to read a cell](#how-to-read-a-willr-heatmap-cell) |
| Understand the hover | [Hover field reference](#understanding-the-willr-hover) |
| Understand a triangle, diamond, colored value or zone line | [Secondary Metrics](#secondary-metrics) |
| Understand how WILLR is calculated | [Understanding Williams %R](#understanding-williams-r) |
| Reconstruct a five-state decision | [WILLR(14) Rule Translation](#willr14-rule-translation) |
| Compare 5/14/20 | [Comparison of the three settings](#comparison-of-the-three-williams-r-settings) |
| Reconcile combined evidence | [Combination reference](#how-to-interpret-willr-patterns-and-combinations) |
| Walk through an observation | [Worked examples](#practical-willr-reading-workflow-and-worked-examples) |
| Find complementary indicators and limits | [Use with and safeguards](#willr-value-added-use-complementary-indicators-and-safeguards) |

---

## The WILLR Patterns You Should Recognize Immediately
:small[[Back to top](#summary-willr-signals) | Related: [How to Interpret WILLR Patterns and Combinations](#how-to-interpret-willr-patterns-and-combinations)]

The Signal is a **condition**; a colored number is a **one-session relationship**; a triangle or diamond marks a **dated oscillator development**. A persistent extreme is not itself a new event. The important distinction is whether the new evidence supports, qualifies or contradicts what you might initially infer from the background.

### WILLR Priority Summary What Deserves Attention First
(:small[[Parent](#the-willr-patterns-you-should-recognize-immediately) | [Specific patterns](#willr-at-a-glance-combinations) | [Visual lookup](#willr-visual-pattern-lookup)])

These ten tiers prioritize investigation, not predictive power. A Tier 3 pattern with same-direction price movement and independently corroborated trend may be more informative for a directional question than a Tier 2 conflict. Conversely, the conflict may deserve immediate attention when an apparent opportunity is misleading.

| Tier | Pattern | Layman’s reading | What to examine next |
| --- | --- | --- | --- |
| **1 — Misleading apparent relief** | Buy/Strong Buy + bullish WILLR bias (turquoise); Sell/Strong Sell + bearish WILLR bias (magenta) | Apparent improvement from a low, or apparent retreat from a high, is not supported by actual price. | Rolling High/Low and price movement; [Example A](#example-a-spy-strong-buy-while-price-continues-falling). |
| **2 — Structural conflict** | Buy/Strong Buy + bearish Midpoint Crossing or confirmed bearish Momentum Failure; Sell + bullish Midpoint Crossing or confirmed bullish Momentum Failure | The contrarian extreme and the new oscillator development point against each other. | Origin, reaction break, intervening extremes; [Example J](#example-j-spy-buy-with-bearish-midpoint-crossing). |
| **3 — Compatible events in Neutral** | Neutral + bullish Midpoint Crossing ▲ and confirmed bullish Momentum Failure ◆; or bearish Midpoint Crossing ▼ and confirmed bearish Momentum Failure ◆ | Two different oscillator questions are answered in the same direction. | Check actual Price direction and broader trend; [Example F](#example-f-spy-simultaneous-bullish-events), [Example I](#example-i-spy-bearish-structural-development). |
| **4 — Structural event lacks price confirmation** | Bullish Midpoint Crossing ▲ and/or confirmed bullish Momentum Failure ◆ with turquoise value; bearish Midpoint Crossing ▼ and/or confirmed bearish Momentum Failure ◆ with magenta value | Oscillator structure improves while price falls, or deteriorates while price rises. | [Moving-range mechanics](#pricewillr-alignment-and-moving-range-context); [visual lookup](#willr-visual-pattern-lookup). |
| **5 — Ongoing pressure** | Buy/Strong Buy while WILLR and price fall; Sell while WILLR and price rise | An extreme can intensify during a strong trend. | [Extreme-zone duration](#extreme-zone-entry-persistence-and-exit), EMA/SMA and ADX. |
| **6 — Structure without midpoint** | Confirmed bullish or bearish Momentum Failure ◆, no same-date triangle | A reaction break does not require a midpoint crossing. | [Reaction level](#momentum-failure-without-a-midpoint-crossing); [Example E](#example-e-aapl-confirmed-bullish-momentum-failure-without-midpoint-crossing). |
| **7 — Qualified crossing** | Bullish ▲ or bearish ▼ Midpoint Crossing without a confirmed diamond | Range-half transition is not necessarily a retest pattern. | Fresh/repeated/intervening-extreme context; [Example D](#example-d-spy-bullish-midpoint-crossing). |
| **8 — Zone development** | Extreme-zone Context: entry, persistence, exit or re-entry (hover) | An extreme can start, continue, ease or recur. | Actual duration, boundaries; [Example H](#example-h-extreme-zone-entry-persistence-and-exit). |
| **9 — Early structural change** | Developing bullish or bearish Momentum Failure (hover; no diamond) | An unsuccessful retest and first turn occurred without a strict reaction break. | Reaction reference; [Example G](#example-g-developing-momentum-failure). |
| **10 — Routine or incomplete** | No qualified event displayed, or history unavailable | No annotation is not proof that all tests were eligible. | [Rule and eligibility](#willr-secondary-metric-eligibility-and-missing-history). |

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/priority_tiers_1_5.png" alt="Priority tiers 1–5. Example cell appearances and the evidence required beyond the visual marks." width="500">
    <p><em>Priority tiers 1–5. Example cell appearances and the evidence required beyond the visual marks.</em></p>
</div>

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/priority_tiers_6_10.png" alt="Priority tiers 6–10. Hover-only context is shown separately; a cell alone cannot establish it." width="500">
    <p><em>Priority tiers 6–10. Hover-only context is shown separately; a cell alone cannot establish it.</em></p>
</div>

### WILLR At a Glance Combinations
(:small[[Parent](#the-willr-patterns-you-should-recognize-immediately) | [Visual pattern lookup](#willr-visual-pattern-lookup) | [Research basis](#willr-research-basis-and-evidence-limits)])

$\large{\textsf{Patterns you must not overlook}}$

**For directional interpretation, the most compelling oscillator structure is a completed reaction break plus a qualified midpoint transition with price moving in the same direction.** That describes richer evidence, not a statistically proven strongest trade. Both oscillator events use the same WILLR series; they are not independent confirmations. A single confirmed reaction break may be informative before the midpoint; a fresh midpoint crossing can occur without a retest.

**For risk and contradiction, the key patterns are the ones that expose a misleading extreme or a lack of price agreement.** For earlier shifts, developing patterns and Neutral bias deserve attention but do not establish a turn. The broader price trend is necessary to distinguish potential trend continuation from potential reversal/countertrend; this guide does not add a new trend filter to WILLR.

| Pattern / objective | What it looks like | Tier | How to interpret | Evidence / next check |
| --- | --- | --- | --- | --- |
| **P01 — Bullish transition** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−36.87}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ | 3 | Bullish Midpoint Crossing and confirmed bullish Momentum Failure, with Price rising. Especially informative after a pullback within an independently established uptrend. | [SPY sequence](#example-f-spy-simultaneous-bullish-events); check trend/price structure. |
| **P02 — Bearish transition** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−54.86}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | 3 | Bearish Midpoint Crossing and confirmed bearish Momentum Failure, with Price falling. Particularly useful after a rebound within an independently established downtrend. | [SPY sequence](#example-i-spy-bearish-structural-development); check trend/price structure. |
| **P03 — Bullish structure before midpoint** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−54.13}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ | 6 | Confirmed bullish Momentum Failure while below −50, with price rising. A reaction break can appear before recovery into the upper half. | [AAPL sequence](#example-e-aapl-confirmed-bullish-momentum-failure-without-midpoint-crossing). |
| **P04 — Bearish structure before midpoint** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−38.00}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | 6 | Confirmed bearish Momentum Failure while above −50, with price falling (illustrative). It can precede a move into the lower half. | [Bearish mechanics](#bearish-momentum-failure). |
| **P05 — Bullish pullback recovery** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−33.13}}}}$ | 7 | Qualified bullish Midpoint Crossing after oversold, price rising. If the broader uptrend is independently established, investigate trend resumption rather than assuming a reversal. | [SPY sequence](#example-d-spy-bullish-midpoint-crossing); [crossing context](#willr-midpoint-crossing-contexts). |
| **P06 — Bearish rebound failure** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−92.47}}}}$ | 7 | Qualified bearish Midpoint Crossing after overbought, price falling. In a broader downtrend this can be renewed weakness, not necessarily a new reversal. | [SPY bearish crossing](#midpoint-crossing-worked-examples). |
| **P07 — Bullish structure, price contradicts** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#40E0D0}{\textsf{−37.00}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ | 4 | Bullish Midpoint Crossing and confirmed bullish Momentum Failure but price falls (illustrative). The moving range can explain apparent recovery. | [Moving-range context](#pricewillr-alignment-and-moving-range-context); [Example A](#example-a-spy-strong-buy-while-price-continues-falling). |
| **P08 — Bearish structure, price contradicts** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#A000A0}{\textsf{−63.00}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | 4 | Bearish Midpoint Crossing and confirmed bearish Momentum Failure but price rises (illustrative). Do not mistake oscillator deterioration for a price reversal. | [Moving-range context](#pricewillr-alignment-and-moving-range-context); [Example C](#example-c-aapl-neutral-with-bearish-willr-bias). |
| **P09 — Oversold relief illusion** | ${\fcolorbox{#006400}{#006400}{\textcolor{#40E0D0}{\textsf{−96.56}}}}$ | 1 | Strong Buy or Buy with bullish WILLR bias. Price is still falling; relative improvement can arise from a lower rolling low or high. | [SPY comparison](#example-a-spy-strong-buy-while-price-continues-falling). |
| **P10 — Overbought rollover illusion** | ${\fcolorbox{#8B0000}{#8B0000}{\textcolor{#A000A0}{\textsf{−4.20}}}}$ | 1 | Strong Sell or Sell with bearish WILLR bias. WILLR falls but price rises. Strong Sell requires actual oscillator rollover, not price rollover. | [AAPL range mechanism](#example-c-aapl-neutral-with-bearish-willr-bias) (Neutral analog). |
| **P11 — Contrarian low + renewed downside** | ${\fcolorbox{#90EE90}{#90EE90}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−99.32}}}}$ | 2 | Buy or Strong Buy with a bearish Midpoint Crossing or confirmed bearish Momentum Failure. Extreme-low classification is not evidence of a bottom. | [SPY Buy + ▼](#example-j-spy-buy-with-bearish-midpoint-crossing). |
| **P12 — Contrarian high + renewed upside** | ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#FFFFFF}{\textsf{−4.00}}\textcolor{#000060}{\textsf{ ◆}}}}$ | 2 | Sell with bullish Midpoint Crossing and/or confirmed bullish Momentum Failure (illustrative). Strong Sell is impossible on a bullish turn. | [Restrictions](#willr-combinations-that-cannot-qualify). |
| **P13 — Early bullish shift, no price recovery** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#40E0D0}{\textsf{−59.57}}}}$ | Context* | Neutral with bullish WILLR bias, no confirmed event necessarily present. Relative positioning improves; price has not recovered. | [SPY comparison](#example-b-spy-neutral-with-bullish-willr-bias). |
| **P14 — Early bearish shift, price still rises** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#A000A0}{\textsf{−51.56}}}}$ | Context* | Neutral with bearish WILLR bias, no confirmed event necessarily present. Relative positioning deteriorates; price has not declined. | [AAPL comparison](#example-c-aapl-neutral-with-bearish-willr-bias). |
| **P15 — Developing turn** | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−74.88}}}}$ | 9 | Neutral; hover reports Developing bullish or bearish Momentum Failure. A first turn after failed retest is earlier than a reaction break; no diamond yet. | [SPY developing](#example-g-developing-momentum-failure); [bearish mechanics](#bearish-momentum-failure). |
| **P16 — Extreme persists or deepens** | ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−98.00}}}}$ / ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#FFFFFF}{\textsf{−2.00}}}}$ | 5 / 8 | Strong Buy with price and WILLR falling; or Sell with both rising (illustrative). Investigate continuation; neither is a confirmed reversal. | [Extreme positioning](#extreme-positioning-exhaustion-versus-continuation). |
| **P17 — Early relief or rollover with price agreement** | ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−94.00}}}}$ / ${\fcolorbox{#8B0000}{#8B0000}{\textcolor{#FFFFFF}{\textsf{−4.00}}}}$ | Context* | Buy/Strong Buy while price and WILLR rise, or Sell/Strong Sell while both fall (illustrative). Price supports movement away from an extreme but the primary extreme remains. This is not confirmed Momentum Failure. | [Strong Buy](#strong-buy-willr) and [Strong Sell](#strong-sell-willr); [zone context](#extreme-zone-entry-persistence-and-exit). |
| **P18 — Extreme exit then recurrence** | ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−99.32}}}}$ | 8 | Strong Buy in this 5-session example after a one-session exit and re-entry. Hover chronology distinguishes recurrence from persistence. | [SPY sequence](#example-h-extreme-zone-entry-persistence-and-exit). |

*Context: important cross-tier extension, not a literal Tier 1/4/5 qualification. Neutral bias alone is not a structural event; same-direction price rollover alone is not a developing or confirmed Momentum Failure. IDs P01–P18 refer to the same patterns in the [visual lookup](#willr-visual-pattern-lookup).

### How to Prioritize Important WILLR Patterns
(:small[[Parent](#the-willr-patterns-you-should-recognize-immediately) | [Research basis](#willr-research-basis-and-evidence-limits)])

| Question | Prefer to inspect | Why |
|---|---|---|
| Is an earlier extreme resolving? | P01/P02, then P03/P04 or P05/P06 | A completed oscillator pattern or midpoint transition supplies new evidence beyond location. Price agreement adds context. |
| Is this a continuation after a pullback or rebound? | P05/P06 or P01/P02 with an independently established broader trend | In a prevailing uptrend, recovery after a pullback is different from trying to identify a bottom in a downtrend; bearish mirror for downtrends. |
| Is the apparent recovery misleading? | P07–P12 | These expose disagreements or structural conflict that may invalidate an initial reading of the background. |
| Is an early shift emerging? | P13–P15 | Inspect moving range or the reaction level; neither colored text nor developing-only evidence is confirmation. |
| Is the existing extreme intensifying, easing or recurring? | P16–P18; also primary Rule | Compare actual price, WILLR direction and zone history. |

This is a flexible **question-driven** priority hierarchy, not a trading strategy or a measured ranking of outcomes. Do not equate a Strong Buy score with a higher probability of recovery; and do not treat the number of annotations as extra votes.

### Questions Worth Asking After a WILLR Pattern Appears
(:small[[Parent](#the-willr-patterns-you-should-recognize-immediately)])

- Did price move in the same direction?
- Did the high-low range change?
- Was the earlier extreme recent, repeated or interrupted?
- Did WILLR break its reaction reference, or only turn away from a retest?
- Did the primary Signal reflect severity, persistence or rollover?

If these questions remain unclear, read the [hover](#understanding-the-willr-hover) before reaching a conclusion.

---

## How to Read a WILLR Heatmap Cell
:small[[Back to top](#summary-willr-signals) | Related: [Heatmap Cell Annotation Legend](#heatmap-cell-annotation-legend) | [Hover reference](#understanding-the-willr-hover)]

### Read the WILLR Background Number and Symbols Separately
(:small[[Parent](#how-to-read-a-willr-heatmap-cell)])

| Layer | Where to look | Correct reading |
|---|---|---|
| Signal | Fill color and hover Signal/Rule | Rulebook classification, not price direction. |
| Value | Center number | Relative location of Close in its selected lookback range. |
| Font color | Center number color | Strict opposing one-session Price/WILLR movement. |
| Triangle | Left of value | Qualified −50 transition today. |
| Diamond | Right of value | Confirmed Momentum Failure today. |
| Hover | Pointer over cell | Verified chronological evidence and interpretation. |

### Understanding Multiple Annotations on the Same WILLR Cell
(:small[[Parent](#how-to-read-a-willr-heatmap-cell) | Related: [Combination reference](#how-to-interpret-willr-patterns-and-combinations)])

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/heatmap_cell_anatomy.png" alt="Anatomy of an illustrative three-annotation WILLR cell." width="500">
    <p><em>Figure 2. Anatomy of an illustrative three-annotation WILLR cell.</em></p>
</div>

A hypothetical Neutral reading of −42.00 with turquoise font, ▲ and a bullish diamond means the oscillator crossed −50 after an earlier oversold reading and completed a bullish pattern, yet actual price fell.
- These are not three independent votes.
- The two events use the same oscillator; the font conveys price disagreement. The background remains Neutral.

### Examples That Prevent Common WILLR Misreadings
(:small[[Parent](#how-to-read-a-willr-heatmap-cell)])

| Cell | Correct reading | Do not conclude |
|---|---|---|
| −94, Neutral WILLR(14) | Very low, but not severe/persistent enough under the exact rules. | Neutral means close is halfway between high and low. |
| −94, Strong Buy WILLR(14) | Current below −90 and 3 of 4 below −90. | Price is rising or has bottomed. |
| −42 with ▲ | A qualified upward crossing of −50 today. | Every future cell should have ▲. |
| −54 with ${\textcolor{DodgerBlue}{\textsf{◆}}}$ | Confirmed bullish Momentum Failure below midpoint is possible. | A diamond requires ▲. |
| Blank / unavailable | No verified initialized observation or missing evidence. | Zero or Neutral. |

### When a WILLR Cell Has No Visual Annotation
(:small[[Parent](#how-to-read-a-willr-heatmap-cell)])

No symbol means no **validated event shown on that date**. It does not rule out an unfinished pattern, a persistent extreme, an ordinary crossing that lacked prior extreme history, or unavailable evidence. A default number does not by itself establish price agreement. Hover Trend, Rule and Context are the better references.

---

## Understanding the WILLR Hover
:small[[Back to top](#summary-willr-signals) | See Also: [Secondary Metrics](#secondary-metrics) | [Worked examples](#practical-willr-reading-workflow-and-worked-examples)]

The hover is a compact evidence trail. **Rule explains the classification; Context Interpretation describes what's happening beneath the number; Bottom-line synthesizes those observations.** The fields are deliberately not interchangeable.

### WILLR Hover Field Map
(:small[[Parent](#understanding-the-willr-hover)])

| Field as displayed | What you see | Why it matters / learn more |
|---|---|---|
| Value | Current WILLR; available Price and Vol | Separates range location from closing price and trading activity. |
| Δ vs prior day | WILLR change in pps and relative %; corresponding Price and Vol changes | [Units and arithmetic](#willr-daily-change-units-and-trend). |
| Trend | Rising/Falling/Unchanged or unavailable for WILLR and available price/volume | One-observation direction, not an established longer-term trend. |
| Signal | Primary state | [Five-state rules](#willr14-rule-translation). |
| Rule | Evidence explaining the authoritative Signal | Current boundary, counts and/or prior reading; fallback if unavailable. |
| Midpoint Crossing *(conditional)* | Direction, previous/current WILLR, prior extreme date/value, repeated/opposite context if applicable | [Reconstruct the event](#midpoint-crossings-50). |
| Momentum Failure *(conditional)* | Developing/Confirmed, extreme date/value, retest and reaction reference, strict break amount if confirmed | [Reconstruct the pattern](#williams-r-momentum-failure). |
| Price/WILLR Alignment *(conditional)* | Bullish/Bearish WILLR bias or One unchanged; rolling boundary context when available | [Moving ranges](#pricewillr-alignment-and-moving-range-context). |
| Extreme-zone Context *(conditional)* | Entry, exit, re-entry and/or consecutive session count | [Zone lifecycle](#extreme-zone-entry-persistence-and-exit). |
| Context Interpretation | Prioritized relationships among validated events, range position and price | Explains the evidence beyond the score. |
| Bottom-line | Concise synthesis of Signal and material developments | Highlights agreement or lack of confirmation without changing score. |
| Notes *(heatmaps only)* | Variant-specific primary thresholds, when Rule is verified | Quick summary; consult exact rules for history and equality. |
| Definition *(heatmaps only)* | One-line range-position definition | Static reminder. |
| How to Read *(heatmaps only)* | Font colors, triangles and diamonds | [Legend](#heatmap-cell-annotation-legend). |

Visibility: the Rolling Signals Heatmap, SCD Single Indicator and SCD Multiple Indicators share these analytical fields. The **Single Indicator Value Trend Chart** reuses the analytical hover without Notes, Definition or How to Read. Its −20, −50 and −80 reference lines are retained; the heatmap markers are not added to that chart. The separate Price Trend Chart is unaffected.

### WILLR Daily Change Units and Trend
(:small[[Parent](#understanding-the-willr-hover)])

WILLR is a relative range-position measure expressed on a negative percentage scale. The absolute difference is in **percentage points (pps)**, not stock-price return. Relative change uses the magnitude of yesterday's reading as denominator so improving negative numbers have positive signed changes.

$$\Delta W = W_t-W_{t-1},\qquad \text{relative change}=100\times\frac{W_t-W_{t-1}}{|W_{t-1}|}.$$

| Suppose… | Arithmetic | Interpretation |
|---|---|---|
| −65.31 → −42.95 | +22.36 pps; +22.36 ÷ 65.31 × 100 ≈ +34.2% | Relative range positioning improved; not a 34.2% price return. |
| −20 → −25 | −5 pps; −25% relative | WILLR fell even though both readings are negative. |
| −10 → 0 | +10 pps; +100% relative | Close now at range high. |
| 0 → −5 | −5 pps; relative % omitted | Prior denominator is zero. |
| Same displayed number but tiny unrounded change | May appear 0.00 pps; direction can still be rising/falling | Read the full-precision caveat; no invented equality. |

Price has its own currency and relative % changes. Vol is trading volume, often shown in millions (M), and its own daily change; it does not enter the WILLR formula or event tests. If prior inputs are unavailable, do not infer a change. Trend compares current and prior observations, not a long-term trend.

### Reading Rule Context Interpretation and Bottom-line Together
(:small[[Parent](#understanding-the-willr-hover) | Related: [Complete worked hover](#complete-worked-willr-hover-example)])

| Field | Question answered | Example |
|---|---|---|
| Rule | Why exactly is the background this color? | WILLR(20) below −90 with 3 of last 4 below −90 → Strong Buy. |
| Context Interpretation | What important development isn't apparent from the score? | WILLR rose despite falling price as the rolling low moved down. |
| Bottom-line | What does the combined evidence tell me? | Strong Buy identifies an extreme; relative improvement has not established price recovery. |

These explanatory examples paraphrase the evidence. They do not introduce a second classification engine. A contrarian Buy state can coexist with a bearish event, while a Neutral state can accompany two bullish events. Read the specific evidence rather than treating the words Buy, Sell or Neutral as a forecast.

### Understanding Dates in the WILLR Hover
(:small[[Parent](#understanding-the-willr-hover)])

| Date or term | Plain-language meaning |
|---|---|
| Cell / event date | The session for which the displayed number and any newly recognized event belong. |
| Prior observation | The preceding eligible observation used for the change or rule; secondary context requires the adjacent expected session. |
| Originating extreme date | Latest earlier qualifying oversold/overbought reading for the event episode. |
| Reaction high/low date | The earlier oscillator reference established after leaving the extreme. |
| Retest date | Session when the pullback low or rebound high was observed before turning away. |
| Confirmation date | First session on which a strict break qualifies; no later evidence is used or painted onto earlier cells. |
| Rolling High/Low date | Date the daily high/low establishing that window boundary occurred, not necessarily the cell date. Latest equal extreme wins. |

Dates normally display M/D; use the cell date and full timeline when the lookback spans a year boundary. A reaction reference is a WILLR value, not a stock-price high or low.

### Reading Multiple WILLR Secondary Events Together
(:small[[Parent](#understanding-the-willr-hover) | Related: [Combination reference](#how-to-interpret-willr-patterns-and-combinations)])

A bullish Midpoint Crossing and confirmed bullish Momentum Failure can qualify together on one day; the bearish pair can also qualify together. They describe distinct questions about the same oscillator: did it cross −50, and did it exceed the reaction reference? The current Price/WILLR relationship tells whether actual price moved in the compatible direction. Neither annotation changes the Signal. A developing pattern does not receive a diamond; absence of a symbol is not sufficient proof of absence when history is incomplete.

### Complete Worked WILLR Hover Example
(:small[[Parent](#understanding-the-willr-hover) | [SPY structural example](#example-f-spy-simultaneous-bullish-events)])

**SPY · WILLR(14) · 11/11/26 · Neutral · ▲ and ${\textcolor{DodgerBlue}{\textsf{◆}}}$**. The accepted app screenshot showed these analytical lines (line wrapping omitted):

> **Value:** −36.87 | Price: \$759.81 | Vol: 39.15M  
> **Δ vs prior day:** +23.04 pps (+38.5%) | Price: +\$9.89 (+1.3%) | Vol: −1.55M (−3.8%)  
> **Trend:** Rising | Price: Rising | Vol: Falling  
> **Signal:** Neutral  
> **Rule:** Reading falls between project extreme zones (-90 ≤ WILLR < -7); neither Buy nor Sell qualifies.  
> **Midpoint Crossing:** Bullish - crossed above −50 (from −59.91 to −36.87). Oversold on 11/6 (−93.99).  
> **Momentum Failure:** Confirmed bullish - Oversold on 11/6 (−93.99). 11/10 pullback (−59.91) held above -80. Today's reading broke above 11/9 reaction high (−53.46) by 16.59 pps.  
> **Context Interpretation:** WILLR crossed above midpoint following earlier oversold reading. Failed oversold retest followed by break above prior reaction high. WILLR & price both rising (price +1.3%).  
> **Bottom-line:** Neutral, with bullish Midpoint Crossing & confirmed bullish Momentum Failure. Price movement supports the observed recovery; not proof of reversal.

No separate Price/WILLR Alignment line is necessary because both rose. No new zone transition qualified that day. The [Momentum Failure figure](#developing-versus-confirmed-momentum-failure) reconstructs the four dates. Heatmap Notes, Definition and How to Read follow the analytical block; they are not new evidence. In the current version, the How to Read legend uses the accepted fixed magenta and turquoise colors. The analytical lines above were preserved by the later refactoring.

Notice what the neutral background alone would have missed: the close is now above the midpoint of its recent range, the oscillator completed a failed-retest pattern, and actual closing price rose. That makes the cell informative even without a Buy score.


---

## Secondary Metrics
:small[[Back to top](#summary-willr-signals) | Related: [Secondary Metrics at a Glance](#secondary-metrics-at-a-glance) | [Combination reference](#how-to-interpret-willr-patterns-and-combinations)]

Secondary metrics are computed from the available chronological history, including history before the visible heatmap window. The selected lookback (5, 14 or 20) controls the WILLR series being examined; the separate 20-session event horizon controls historical eligibility. They do not replace or add votes to the primary Signal. The term **bullish** describes improvement or upward movement in the relevant oscillator structure; **bearish** describes deterioration or downward movement. Neither is a prediction of price.

### Midpoint Crossings: −50
(:small[[Parent](#secondary-metrics) | Related: [Momentum Failure](#williams-r-momentum-failure) | [Extreme-zone milestones](#three-different-milestones-of-recovery) | Patterns: [Midpoint Crossing and Momentum Failure Combinations](#midpoint-crossing-and-momentum-failure-agreement)])

#### Midpoint Crossings 101
(:small[[Parent](#midpoint-crossings-50)])

The midpoint is the center of the rolling high-low range. If the lowest low is \$100 and the highest high is \$120, the midpoint is \$110. A close of \$109 gives WILLR −55; \$112 gives WILLR −40 (assuming the range stays unchanged). Crossing above −50 means the close moved from the lower half to the upper half of its own current range. Crossing below −50 means the reverse.

Why look for a crossing after an extreme? A stock can spend many sessions near the range low during a decline. Leaving oversold is one improvement, but crossing the midpoint describes a further shift in relative positioning. The application highlights crossings with a recent extreme origin rather than marking every ordinary oscillation around −50. This is not proof that actual price crossed a fixed dollar level: the rolling boundaries can move.

#### What Crossing the Midpoint Actually Means
(:small[[Parent](#midpoint-crossings-50)])

| WILLR movement | Layman's translation |
|---|---|
| −90 → −75 | Left conventional oversold; still in the lower half. |
| −55 → −45 | Entered the upper half; a bullish crossing if recent oversold history qualifies. |
| −45 → −55 | Entered the lower half; a bearish crossing if recent overbought history qualifies. |
| −55 → −50 | Reached the midpoint, not yet strictly beyond it. |
| −50 → −45 | Strictly crossed above from the boundary; eligible if the prior extreme qualifies. |

#### Bullish Midpoint Crossing
(:small[[Parent](#midpoint-crossings-50) | See: [Midpoint Crossing Worked Examples](#midpoint-crossing-worked-examples)])

A bullish crossing requires an earlier oversold reading below −80, then a move from at/below −50 to strictly above −50. In the illustrative sequence below, the close was initially near the bottom of its rolling range (−94), moved away from the low, and eventually reached the upper half (−39). The upward triangle appears on the crossing session, not on the earlier oversold date.

<div style="text-align: center;">

    <img src="app/static/indicators/WILLR/midpoint_crossing_bullish.png" alt="Bullish Midpoint Crossing, step by step. Illustrative sequence with eligible preceding history." width="500">

    <p><em>Figure 3. Bullish Midpoint Crossing, step by step. Illustrative sequence with eligible preceding history.</em></p>

</div>

#### Bearish Midpoint Crossing
(:small[[Parent](#midpoint-crossings-50) | See: [Midpoint Crossing Worked Examples](#midpoint-crossing-worked-examples)])

A bearish crossing is the mirror: an earlier overbought reading above −20, followed by a move from at/above −50 to strictly below −50. The downward triangle identifies the crossing, not the earlier high. A fall to −28 has left conventional overbought but has not yet crossed the midpoint.

<div style="text-align: center;">

    <img src="app/static/indicators/WILLR/midpoint_crossing_bearish.png" alt="Bearish Midpoint Crossing, step by step. Illustrative sequence with eligible preceding history." width="500">

    <p><em>Figure 4. Bearish Midpoint Crossing, step by step. Illustrative sequence with eligible preceding history.</em></p>

</div>

#### WILLR Midpoint Crossing Contexts
(:small[[Parent](#midpoint-crossings-50)])

The same triangle can describe different histories. The detector uses the most recent relevant extreme among the preceding 20 sessions and checks the intervening observations.

| Context | Meaning | What to investigate |
|---|---|---|
| Fresh | No prior same-direction crossing or opposite extreme since that origin | First transition after this extreme; inspect price support. |
| Repeated | Earlier crossing in the same direction since that origin | Oscillation around the midpoint, rather than a new initial recovery. |
| Intervening extreme | Opposite extreme occurred after the selected origin and before today's crossing | Historical qualification remains, but the crossing is not a fresh transition. This context takes precedence over Repeated. |


<div style="text-align: center;">

    <img src="app/static/indicators/WILLR/midpoint_crossing_contexts.png" alt="Three possible crossing histories. The upward triangles illustrate qualifying bullish crossings; other directional events are not shown." width="500">

    <p><em>Figure 5. Three possible crossing histories. The upward triangles illustrate qualifying bullish crossings; other directional events are not shown.</em></p>

</div>


The opposite extreme does not disqualify a midpoint event. A more recent same-side extreme becomes the new origin. These distinctions are supplied in the hover when they qualify; don't assume every triangle means a fresh recovery.

#### Exact Midpoint Qualification and the 20-Session Lookback
(:small[[Parent](#midpoint-crossings-50)])

| Condition | Bullish ▲ | Bearish ▼ |
|---|---|---|
| Previous reading | ≤ −50 | ≥ −50 |
| Current reading | > −50 | < −50 |
| Earlier qualifying extreme | < −80 | > −20 |
| Origin selection | Most recent such extreme in the preceding 20 expected trading sessions, excluding today | Same |
| History | Today's verified range-position value and all 20 preceding verified consecutive sessions | Same |
| Event date | Current crossing session only | Current crossing session only |


All comparisons use unrounded values. Equal to −80 or −20 is not an extreme under these exact event rules. A current reading equal to −50 does not qualify. A crossing without a relevant recent extreme, or with incomplete history, receives no validated triangle. No amplitude requirement, price trend filter, or independent volume gate is imposed. An earlier extreme can itself have a Neutral primary Signal.

#### Midpoint Crossing Worked Examples
(:small[[Parent](#midpoint-crossings-50) | [Practical worked examples](#practical-willr-reading-workflow-and-worked-examples) | Patterns: [Midpoint Crossing and Momentum Failure Combinations](#midpoint-crossing-and-momentum-failure-agreement)])

**SPY WILLR(5), 11/23/26:**
Prior: −95.15 on 11/20 → Current: −33.13.
- The earlier extreme is the preceding trading session, despite the weekend.
- [Crossing qualifies bullish](#bullish-midpoint-crossing); Signal is Neutral.
- Price rose from \$689.81 to $722.29 (~4.7%).
- The current value is 16.87 pps above −50; the change from the prior observation is approximately 62.02 pps.
- A simple one-step move can qualify without a completed retest sequence. See [Example D](#example-d-spy-bullish-midpoint-crossing).

**SPY WILLR(5), 11/16/26:**
- The diagnostic sequence was 11/11 −18.52 → 11/12 −20.80 → 11/13 −39.39 → 11/16 −92.47.
- Earlier overbought and strict crossing below −50 qualify a [bearish triangle](#bearish-midpoint-crossing).
- Today's −92.47 is conventionally oversold but remains Neutral under the 5-session primary rule.
- Price fell from \$754.37 to $739.95.
- This shows that a bearish crossing can finish very deep in the lower half rather than just below the midpoint.

#### How to Interpret Midpoint Crossings with the Signal
(:small[[Parent](#midpoint-crossings-50) | Related: [Full combinations](#how-to-interpret-willr-patterns-and-combinations) | Patterns: [Midpoint Crossing and Momentum Failure Combinations](#midpoint-crossing-and-momentum-failure-agreement)])

A bullish ▲ cannot coexist with a current Buy/Strong Buy in any of these settings because the current value is above −50. A bearish ▼ cannot coexist with current Sell/Strong Sell because the current value is below −50. The opposite combinations are possible (e.g., a bearish crossing into a deep low state); the extreme classification does not invalidate a dated bearish event. A Neutral background with a triangle can be particularly informative. A crossing alone cannot establish a price reversal, a durable trend, or any measured future return.

---

### Williams %R Momentum Failure
(:small[[Parent](#secondary-metrics) | Related: [Midpoint Crossings](#midpoint-crossings-50) | [Combination reference](#how-to-interpret-willr-patterns-and-combinations) | Patterns: [Midpoint Crossing and Momentum Failure Combinations](#midpoint-crossing-and-momentum-failure-agreement)])

#### Momentum Failure 101
(:small[[Parent](#williams-r-momentum-failure)])

A **Momentum Failure** is a pattern in the oscillator itself. After visiting an extreme, WILLR moves away, attempts to return to that extreme, but fails to reach it again. When the oscillator then breaks beyond the earlier reaction level in the recovery direction, the pattern is confirmed. A failed retest suggests that the previous extreme positioning was not reproduced. A completed pattern is stronger structural evidence than the retest alone, but it is **not a confirmed price reversal**.

Why look for this? A simple reading of −94 tells us price is very close to the range low. It does not tell us whether that positioning has begun to change in a sustained pattern. A sequence such as −94 → −71 → −62 → −74 → −69 → −54 provides a specific, reconstructible account of a recovery, failed retest and structural break. It can matter even before the oscillator gets above −50.

#### Understanding Reaction Highs Reaction Lows and Retests
(:small[[Parent](#williams-r-momentum-failure)])

| Term | In layman's terms |
|---|---|
| Originating extreme | Latest reading in the relevant strict extreme zone before the pattern starts. |
| Exit | The first reading outside that extreme after the origin. |
| Reaction high (bullish) | Highest WILLR reached during the initial recovery, before the pullback starts. This becomes the level to exceed. |
| Reaction low (bearish) | Lowest WILLR reached during the initial retreat, before the rebound starts. This becomes the level to break below. |
| Retest low (bullish) / retest high (bearish) | The extreme of the attempted return, still outside the original extreme zone. |
| Developing turn | The first strict movement away from the retest in the recovery direction; it may or may not break the reference yet. |
| Confirmation | Current reading strictly exceeds the reaction high (bullish) or falls below the reaction low (bearish). The diamond appears on this date. |
| Break / breakout amount | Difference between current WILLR and the reaction reference, measured in pps, not a dollar-price breakout. |

The reaction and retest are not future-confirmed price pivots. They are recognized chronologically from the oscillator's movements. The earlier observations are not backpainted with a later confirmation.

#### Bullish Momentum Failure
(:small[[Parent](#williams-r-momentum-failure) | [Worked example](#bullish-momentum-failure-worked-example)])

The bullish pattern starts with oversold WILLR below −80. The oscillator recovers out of oversold, pulls back without returning to oversold, then turns upward. A strict move above the earlier reaction high confirms the pattern.

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/momentum_failure_bullish.png" alt="Illustrative bullish Momentum Failure with a separate developing turn and a later confirmation." width="500">
    <p><em>Figure 6. Illustrative bullish Momentum Failure with a separate developing turn and a later confirmation.</em></p>
</div>

| Stage | WILLR | Layman's translation |
|---|---:|---|
| Origin | −94 | Close was very near the rolling low. |
| Exit | −71 | Leaves conventional oversold. |
| Reaction high | −62 | Initial recovery high; remember this level. |
| Retest low | −74 | Pullback stays above −80; oversold not reproduced. |
| Developing | −69 | Turns up from −74 but has not broken −62. Hover only. |
| Confirmed | −54 | Exceeds −62 by 8 pps; ${\textcolor{DodgerBlue}{\textsf{◆}}}$ appears. |

**Bottom-line:** The failed retest plus break above the reaction high establishes improving oscillator structure. Notice that −54 is still below −50. A bullish diamond does not require a midpoint triangle.

#### Bearish Momentum Failure
(:small[[Parent](#williams-r-momentum-failure) | [Worked example](#bearish-momentum-failure-worked-example)])

The bearish pattern starts above −20. WILLR retreats out of overbought, rebounds without returning above −20, turns downward, and eventually breaks the earlier reaction low.

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/momentum_failure_bearish.png" alt="Illustrative bearish Momentum Failure, mirroring the bullish sequence." width="500">
    <p><em>Figure 7. Illustrative bearish Momentum Failure, mirroring the bullish sequence.</em></p>
</div>

| Stage | WILLR | Layman's translation |
|---|---:|---|
| Origin | −6 | Close was very near the rolling high. |
| Exit | −29 | Leaves overbought. |
| Reaction low | −38 | Initial retreat low; remember this level. |
| Retest high | −26 | Rebound remains below −20; overbought not reproduced. |
| Developing | −31 | Turns lower but remains above −38. Hover only. |
| Confirmed | −46 | Falls below −38 by 8 pps; ${\textcolor{Red}{\textsf{◆}}}$ appears. |

**Bottom-line:** Oscillator structure deteriorated even though WILLR remains above −50. A bearish diamond need not be accompanied by a downward triangle.

#### Developing versus Confirmed Momentum Failure
(:small[[Parent](#williams-r-momentum-failure)])

The developing observation marks the **first strict turn away from a failed retest**. If it hasn't broken the reaction reference, the hover reports Developing and no diamond is shown. The pattern remains eligible for later confirmation within its episode, but the developing label is not repeated daily. The next higher bullish reading is not automatically a confirmation: it must strictly exceed the reaction high. Equality is not enough. In the bearish mirror, the next lower reading must strictly break the reaction low.

Sometimes that first turn already breaks the reference. Then the app reports only Confirmed, not two separate labels on the same date. The diagram below is the accepted SPY case from 11/11/26.

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/momentum_failure_development.png" alt="Observed SPY WILLR(14): first turn confirms Momentum Failure and crosses the midpoint on the same session." width="500">
    <p><em>Figure 8. Observed SPY WILLR(14): first turn confirms Momentum Failure and crosses the midpoint on the same session.</em></p>
</div>

This is why the presence of a diamond does not imply that a developing-only hover was visible on an earlier session. A developing event may also never confirm: the same-side extreme can recur, history can become invalid, or the episode can expire.

#### The Stages of Momentum Failure
(:small[[Parent](#williams-r-momentum-failure)])

| Stage | Bullish mechanics | Bearish mechanics |
|---|---|---|
| [A — Origin](#example-a-spy-strong-buy-while-price-continues-falling) | WILLR < −80 | WILLR > −20 |
| Exit and B — Reaction | Exit at/above −80; retain highest recovery reading until a strict pullback | Exit at/below −20; retain lowest retreat reading until a strict rebound |
| [C — Retest](#example-c-aapl-neutral-with-bearish-willr-bias) | Lower than B, stays ≥ −80; track lowest reading until a strict turn up | Higher than B, stays ≤ −20; track highest reading until a strict turn down |
| Developing turn | First strict move above C that does not exceed B | First strict move below C that does not break B |
| [D — Confirmed](#example-d-spy-bullish-midpoint-crossing) | Strictly above B; D > B > C ≥ −80 > A | Strictly below B; D < B < C ≤ −20 < A |

The exit and reaction may occur on the same session. The developing turn and D may also occur together. A and C are not required to be separated by a particular minimum distance; the boundaries, order and strict turn/break rules govern eligibility.

#### Bullish Momentum Failure Worked Example
(:small[[Parent](#williams-r-momentum-failure) | Related: [Complete hover](#complete-worked-willr-hover-example)])

SPY WILLR(14), 11/11/26:

| Evidence | Value / date |
|---|---|
| Origin | 11/6 −93.99 |
| Exit and reaction high | 11/9 −53.46 |
| Failed retest | 11/10 −59.91 (outside oversold) |
| Confirmation | 11/11 −36.87 |
| Strict break | −36.87 − (−53.46) = +16.59 pps |
| Price direction | $749.92 → $759.81 (+1.3%) |

The current −36.87 is above −50, so the qualified midpoint crossing also appears. The primary Signal remains Neutral. Both events describe oscillator recovery, with rising actual price adding support. See [Example F](#example-f-spy-simultaneous-bullish-events) for the cell and chronological figure.

#### Bearish Momentum Failure Worked Example
(:small[[Parent](#williams-r-momentum-failure)])

SPY WILLR(14), 8/20/26, Gate A diagnostic sequence:

| Stage | Date | WILLR |
|---|---|---:|
| Origin | 8/17 | −13.33 |
| Exit and reaction low | 8/18 | −26.62 |
| Retest high | 8/19 | −24.73 |
| Strict break | 8/20 | −54.86 |

- The rebound stayed at/below −20, then the oscillator broke its earlier low by about 28.24 pps.
- It also crossed below −50, after the earlier overbought origin.
- Price fell from $769.06 to $762.60 (~0.8%).

This documented diagnostic sequence meets the accepted bearish confirmation geometry; the final hover for this particular session was not captured. It illustrates Neutral with a bearish structural transition, not a guaranteed further fall. See [Example I](#example-i-spy-bearish-structural-development).

#### Momentum Failure without a Midpoint Crossing
(:small[[Parent](#williams-r-momentum-failure)])

The reaction reference need not be −50. In the six-stage bullish example, B = −62 and D = −54. D strictly exceeds B without reaching −50. The app therefore displays only the bullish diamond for that event, not a triangle. An actual diagnostic pattern with a similar geometry is AAPL WILLR(5), 10/2/26: −95.10 (9/29), −69.77 (9/30), −73.75 (10/1), −54.13 (10/2). The current value exceeds the reaction by about 15.64 pps, while it stays below −50. This sequence qualifies the confirmed pattern under the final strict-break rule, irrespective of any earlier diagnostic label. Primary Signal Neutral. See [Example E](#example-e-aapl-confirmed-bullish-momentum-failure-without-midpoint-crossing) for the dated reconstruction.

#### Exact Momentum Failure Qualification Timing and Reset Conditions
(:small[[Parent](#williams-r-momentum-failure)])

| Situation | Behavior |
|---|---|
| Same-side extreme returns | Reset to the latest strict extreme; prior unfinished sequence no longer qualifies. |
| Opposite-side extreme occurs | Does not by itself reset the active same-side episode; interpret the chronology carefully. |
| Equal reaction or retest readings | Equality does not establish a strict new turn or break; no minimum amplitude beyond strict comparison. |
| Retest touches −80 (bullish) or −20 (bearish) | Allowed; those exact boundaries are outside the strict extreme zone. |
| Origin age | Maximum 20 expected trading sessions from the latest same-side origin; age 20 allowed, 21 expired. |
| Missing/invalid range-dependent evidence | Interrupts episode; no bridging an unknown session. |
| Confirmed event | One recognition date; consumes that episode. No repeated diamond without a new qualifying setup. |
| Insufficient preceding 20 sessions | A fully observed shorter qualifying pattern may still be recognized. Without a verified event, incomplete history cannot prove absence. |

The displayed breakout uses the original precision. A very small strict break can display 0.00 pps; the hover notes strict qualification at full precision. No price-direction gate, relative volume gate, or minimum size filter is part of the pattern. A completed oscillator pattern is evidence of structural improvement/deterioration within the recent range, not proof of a price trend or price reversal.

#### How to Interpret Momentum Failure with the Signal
(:small[[Parent](#williams-r-momentum-failure) | Related: [Combination restrictions](#willr-combinations-that-cannot-qualify)])

The completed bullish structure cannot itself finish in a project Buy/Strong Buy zone, because the current value must be above −80; the bearish mirror must be below −20 and cannot finish in a project Sell/Strong Sell zone. The opposite pairings can occur when the oscillator moves all the way to the other extreme. Read any qualifying midpoint crossing and price agreement separately. Developing patterns are earlier-stage evidence, not additional score or weaker diamonds.

---

### Price/WILLR Alignment and Moving-Range Context
(:small[[Parent](#secondary-metrics) | Related: [WILLR formula](#willr-calculation-with-real-units) | [Heatmap legend](#heatmap-cell-annotation-legend) | Patterns: [Price Confirmation and Oscillator Disagreement](#price-confirmation-and-oscillator-disagreement)])

#### Price/WILLR Alignment 101
(:small[[Parent](#pricewillr-alignment-and-moving-range-context)])

Price tells you what the security costs. WILLR tells you where that close sits within a **moving** range. Those measurements usually move compatibly, but can disagree when the range boundaries shift. A rising WILLR is an improved relative position, not necessarily a higher stock price.

#### Understanding Bullish and Bearish WILLR Bias
(:small[[Parent](#pricewillr-alignment-and-moving-range-context)])

| Hover wording | Price | WILLR | What it means |
|---|---|---|---|
| ${\textcolor{DarkCyan}{\textsf{Bullish WILLR bias}}}$ | Falling | Rising | The oscillator improves despite actual price weakness. Numeric font is turquoise. |
| ${\textcolor{Magenta}{\textsf{Bearish WILLR bias}}}$ | Rising | Falling | The oscillator deteriorates despite actual price strength. Numeric font is magenta. |
| Aligned *(Context only)* | Rising / Falling | Same direction | Actual price movement is compatible with relative oscillator movement. Context may describe it; no separate Alignment line or opposing-color overlay. |
| One unchanged | Flat or moving | Moving or flat, respectively | Unequal movement, hover-only relationship; no opposing-color overlay. |
| Both unchanged *(no separate Alignment line)* | Flat | Flat | No disagreement or directional movement; no color. |

The bias belongs to WILLR positioning, not a prediction of price. All comparisons are between the current and preceding expected session and use original precision. Both observations need verified range context for the alignment interpretation. With invalid/missing price, range or history, the app withholds the overlay rather than infer agreement.

#### Why WILLR Can Rise When Price Falls
(:small[[Parent](#pricewillr-alignment-and-moving-range-context) | [Worked SPY example](#example-a-spy-strong-buy-while-price-continues-falling)])

**Actual project observation: SPY WILLR(20), 11/20/26.**

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/moving_range_spy_example.png" alt="SPY&#x27;s two rolling ranges, normalized separately; the close moved down in dollars but farther above the new range low proportionally." width="500">
    <p><em>Figure 9. SPY&#x27;s two rolling ranges, normalized separately; the close moved down in dollars but farther above the new range low proportionally.</em></p>
</div>

| Measurement | 11/19 | 11/20 |
|---|---:|---:|
| Price | $715.87 | $689.81 |
| Rolling high | $775.64 | $775.64 |
| Rolling low | $715.65 | $686.75 |
| Range width | $59.99 | $88.89 |
| Close above low | $0.22 | $3.06 |
| Position above low | 0.22 ÷ 59.99 × 100 ≈ 0.37% | 3.06 ÷ 88.89 × 100 ≈ 3.44% |
| WILLR | −99.63 | −96.56 |

Price fell by \$26.06 (−3.6%). Yet the range low fell by \$28.90, so price was farther above the **new** range low in relative terms. WILLR rose by ~3.08 pps (calculated from full precision). The background remains Strong Buy because 3 of the last 4 readings were below −90 and today's reading remains below −90.

**Bottom-line:** Bullish WILLR bias describes an apparent improvement of range position while the stock price still deteriorates. It does not establish recovery in dollars. The dated high/low evidence is crucial to understanding why. This example is from the accepted project diagnostic snapshot, not a new market-data retrieval.

#### Why WILLR Can Fall When Price Rises
(:small[[Parent](#pricewillr-alignment-and-moving-range-context) | [Worked AAPL example](#example-c-aapl-neutral-with-bearish-willr-bias)])

Consider a simple hypothetical range: Low \$100, High \$110, Close \$108 → WILLR −20. On the next session, Low stays \$100, High rises to \$120, and Close rises to \$109. WILLR is now −55: −100 × (120 − 109) ÷ 20. Price rose $1, but the close is a smaller proportion of the way up the much wider range. The magenta font warns that the relative oscillator movement disagrees with price.

The same disagreement can occur if the rolling low rises as an older low expires. The relevant question is always the close's position inside the **current** high-low range, not whether the closing price moved in isolation.

#### How Rolling Highs and Lows Change
(:small[[Parent](#pricewillr-alignment-and-moving-range-context)])

A rolling lookback advances one trading observation at a time. For WILLR(5), yesterday's window uses the last 5 observations as of yesterday. Today's window drops the oldest and includes today's high and low. The range high is the largest daily High in that window; the range low is the smallest daily Low. Either can change even if today's price movement seems ordinary.

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/rolling_boundary_changes.png" alt="Illustrative five-session windows showing a new high entering and an old high expiring." width="500">
    <p><em>Figure 10. Illustrative five-session windows showing a new high entering and an old high expiring.</em></p>
</div>

| Change | Effect with Close and other boundary held fixed |
|---|---|
| Rolling high rises | WILLR becomes more negative or stays unchanged at the low. |
| Rolling high falls | WILLR becomes less negative or stays unchanged at the low. |
| Rolling low falls | WILLR becomes less negative or stays unchanged at the high. |
| Rolling low rises | WILLR becomes more negative or stays unchanged at the high. |

These are conditional arithmetic relationships, not forecasts. If price and both boundaries move, use the complete formula to determine the net change.

#### Understanding Rolling High and Low Dates
(:small[[Parent](#pricewillr-alignment-and-moving-range-context)])

The boundary date is the session that supplied the high or low, not the date of the hover cell. For example, the display might read :orange-background[rolling high fell (11/5: \$120.00 → 11/9: \$115.00)]. This means the **prior** window used the 11/5 daily high and the **current** window uses the 11/9 daily high. The dates show which actual observations determined the two ranges. They do not imply that the price change occurred on those two dates.

| Boundary history | How to read the presentation |
|---|---|
| Same price and same originating date | One unchanged dated value. |
| Same price, different originating date | Unchanged price with both dates; a new equal extreme can replace the origin. |
| Changed price | Prior and current boundary values with their own originating dates when verified. |
| Boundary date unavailable | Verified price-only fallback; never substitute the cell date. |

The latest exact tie within each eligible window is selected. Both current and prior ranges require complete valid High/Low/Close evidence, a positive width, and independent reconstruction consistent with the stored WILLR value. Formula agreement does not prove uniform corporate-action adjustment provenance. See [price basis safeguards](#willr-price-basis-and-complete-window-requirements).

#### Price/WILLR Alignment Worked Examples
(:small[[Parent](#pricewillr-alignment-and-moving-range-context) | Patterns: [Price Confirmation and Oscillator Disagreement](#price-confirmation-and-oscillator-disagreement)])

**AAPL WILLR(14), 11/23/26:**
- Prior price \$342.56 → \$349.08 (+1.9%), prior WILLR −51.11 → −51.56 (about −0.46 pps).
- The [rolling high](#understanding-rolling-high-and-low-dates) remained \$360.83; the rolling low rose from about \$325.08 to \$338.04.
- The current window no longer includes the earlier lower boundary.
- Price rose but the relative position weakened.

This is a Neutral reading with bearish WILLR bias, not a confirmed pivot divergence or a price-reversal claim.

**SPY WILLR(14), 11/24/26:**
- Close \$722.29 → \$718.78, WILLR −60.02 → −59.57
- The rolling high fell from \$775.64 to \$765.97 and low stayed \$686.75.
- The shrinking upper boundary partly explains the relative improvement despite falling price.

See the [WILLR project diagnostic evidence reference](#willr-project-diagnostic-evidence-reference) for the original comparison inputs and exact source section; also see [Example B](#example-b-spy-neutral-with-bullish-willr-bias) and [Example C](#example-c-aapl-neutral-with-bearish-willr-bias).

#### One-Session Disagreement versus Formal Divergence
(:small[[Parent](#pricewillr-alignment-and-moving-range-context)])

Formal price–oscillator divergence compares two swing highs or lows in price with relevant oscillator highs or lows. It requires a separate definition and confirmation timing. The current WILLR feature simply compares **today with the preceding session**; it does not detect formal pivot-based divergence. A magenta or turquoise number should not be read as the red/blue formal divergence used by some other indicator guides. Formal WILLR divergence is not implemented in this release.

#### How to Interpret Alignment with the Signal
(:small[[Parent](#pricewillr-alignment-and-moving-range-context) | Related: [Patterns to recognize immediately](#the-willr-patterns-you-should-recognize-immediately)])

If price agrees with the oscillator's direction, that supports the observed movement, not a proven reversal. If price disagrees, examine the range changes and don't mistake relative improvement for actual price recovery. In a Strong Buy, bullish bias may merely mean the close is slightly farther above a **new, lower low**. In a Strong Sell, bearish bias can identify a relative rollover while price itself still rises. A colored number is not another buy/sell vote; it adds information about the relationship between two measurements.

---

### Extreme-zone Entry Persistence and Exit
(:small[[Parent](#secondary-metrics) | Related: [Primary Signal Summary](#primary-signal-summary) | [Midpoint crossings](#midpoint-crossings-50)] | Patterns: [Extreme Signal and Zone Development Combinations](#extreme-signal-and-zone-development-combinations))

#### Overbought and Oversold Levels 101
(:small[[Parent](#extreme-zone-entry-persistence-and-exit)])

Oversold describes a close near the low end of the rolling range, and overbought a close near the high end. Conventional WILLR reference levels are −80 and −20. This application uses **strict** extremes below −80 or above −20 for the secondary events and zone lifecycle. The primary five-state classification uses narrower, parameter-specific thresholds.

#### Conventional Zones versus Project Signal Thresholds
(:small[[Parent](#extreme-zone-entry-persistence-and-exit)])

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/conventional_vs_project_thresholds.png" alt="Conventional secondary zone boundaries compared with the project&#x27;s candidate primary zones. These are not five-state score bands." width="500">
    <p><em>Figure 11. Conventional secondary zone boundaries compared with the project&#x27;s candidate primary zones. These are not five-state score bands.</em></p>
</div>

| Definition | Oversold / low candidate | Overbought / high candidate |
|---|---|---|
| Secondary conventional zones | WILLR < −80 | WILLR > −20 |
| WILLR(5) primary | ≤ −95 | ≥ −5 |
| WILLR(14) primary | < −90, subject to severity or persistence | ≥ −7 |
| WILLR(20) primary | < −85, subject to persistence or exceptional severity | ≥ −10 |

Exactly −80 or −20 is outside the respective strict extreme. A conventionally oversold Neutral is entirely legitimate: −85 in WILLR(14) is below −80, but above the primary Buy-side threshold. The high-side rollover criterion is separate and applies to all settings at ≥ −5.

#### Extreme Positioning Exhaustion versus Continuation
(:small[[Parent](#extreme-zone-entry-persistence-and-exit)])

An exhaustion interpretation asks whether the previous directional move is losing force. A continuation interpretation asks whether the same move is still driving price toward successive range extremes. WILLR alone does not establish which regime is in force. A strong downtrend can keep WILLR near −100 for many sessions; a strong uptrend can keep it near 0. An oversold or overbought Signal is a description of stretch, not a completed turn. Use actual Price direction, the range boundaries, event structure, and complementary trend tools. See [Use with](#willr-use-with).

#### Entry Persistence Exit and Re-entry
(:small[[Parent](#extreme-zone-entry-persistence-and-exit)])

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/extreme_zone_lifecycle.png" alt="Illustrative oversold lifecycle, including entry, duration, exit and a return to the zone." width="500">
    <p><em>Figure 12. Illustrative oversold lifecycle, including entry, duration, exit and a return to the zone.</em></p>
</div>

| Hover observation | Literal condition | What it adds |
|---|---|---|
| Entered oversold today | Previous outside; current < −80 | A fresh extreme began, rather than another day in it. |
| Oversold for N consecutive sessions | N consecutive valid values below −80 | Persistence, not necessarily exhaustion. |
| Exited oversold zone after N sessions | Prior < −80; current ≥ −80 | No longer in the extreme; may still be below midpoint. |
| Re-entered oversold zone after N sessions outside it | Returns below −80 with prior outside, recent same-side extreme within 20 sessions and no intervening opposite extreme | A prior exit did not hold; tells how long the respite lasted. |
| Overbought counterpart | Prior/current relationships mirrored around −20 | Same interpretation at the high end. |

A direct leap from one extreme into the other can report an exit and an entry on the same date. Re-entry is a separate designation from an ordinary new entry; it resets on the opposite extreme or invalid evidence. The count outside excludes the last extreme session and today's re-entry. If the previous extreme was 3 sessions ago, there were 2 intervening sessions outside.

#### Understanding Consecutive Session Duration
(:small[[Parent](#extreme-zone-entry-persistence-and-exit)])

The current session is included in duration. A run of −88, −94, −86 contains 3 consecutive oversold observations. That is **not** the primary 3-of-4 below −90 test. Only one of these three values is below −90; a Strong Buy depends on the actual complete four-observation window and current level. A conventional duration may keep growing even as the primary Signal changes.

If the available verified history begins inside an extreme (or follows a gap), the true start is unknown. The app may report **at least N consecutive sessions** and indicate earlier duration is unknown. It does not invent a fresh entry without a valid prior session. Missing or invalid evidence interrupts the run. This is a lower bound, not an exact duration.

#### Three Different Milestones of Recovery
(:small[[Parent](#extreme-zone-entry-persistence-and-exit) | Related: [Midpoint Crossings](#midpoint-crossings-50)])

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/recovery_milestones.png" alt="Illustrative WILLR(14) recovery: the primary state changes, then oversold ends, then the midpoint is crossed." width="500">
    <p><em>Figure 13. Illustrative WILLR(14) recovery: the primary state changes, then oversold ends, then the midpoint is crossed.</em></p>
</div>

| Milestone | Example | What changed |
|---|---|---|
| Primary classification ceases | −96 (Strong Buy, qualifying history) → −85 (Neutral) | No longer qualifies the project's Buy-side rules. Still conventionally oversold. |
| Conventional zone exit | −85 → −76 | Leaves strict oversold; still in the lower half. |
| Midpoint transition | −76 → −42 | Enters upper half; qualified triangle if preceding extreme history is eligible. |

All three can occur on different days or together after a large move. None of them alone establishes a stock-price reversal.

#### Extreme-zone Worked Examples
(:small[[Parent](#extreme-zone-entry-persistence-and-exit) | Patterns: [Extreme Signal and Zone Development Combinations](#extreme-signal-and-zone-development-combinations)])

**SPY WILLR(5), 11/3–11/5/26 (diagnostic):** −82.65 (oversold) → −34.93 (exit) → −99.32 (re-entry after one session outside). On 11/5, −99.32 qualifies Strong Buy under the 5-period severity rule. The re-entry adds chronological information: the brief move out of oversold did not hold. No formal inference about future price is made. See [Example H](#example-h-extreme-zone-entry-persistence-and-exit).

**SPY WILLR(20), 11/20/26:** at least the last four displayed observations were oversold, including the current −96.56. The last 4 readings are approximately −88.82, −93.04, −99.63, −96.56; 3 of those 4 are below −90, so Strong Buy qualifies. A consecutive conventional duration and the 3-of-4 primary qualification describe different things. Price fell while the relative range position improved. See [moving-range example](#why-willr-can-rise-when-price-falls).

#### Exact Zone Boundaries and Re-entry Eligibility
(:small[[Parent](#extreme-zone-entry-persistence-and-exit)])

All zone tests use the original unrounded reading and the adjacent expected trading session. An origin for re-entry must be the most recent prior same-side extreme within 20 expected sessions, with no intervening opposite extreme or invalid observation. The current reading must actually return inside the strict zone. Equality belongs outside. Duration can be counted beyond 20 sessions; the 20-session constraint is the re-entry origin horizon, not a cap on persistence.

#### How to Interpret Extreme Zones with the Signal
(:small[[Parent](#extreme-zone-entry-persistence-and-exit)])

The background summarizes the primary state; the zone context tells you whether pressure is newly extreme, persistent or easing. A new entry can be Neutral or directional depending on the current value/history. A re-entry after an earlier exit warns against mistaking the earlier improvement for an established change in price regime. Check price agreement and structural events rather than interpreting every zone exit as a Buy or Sell.

### WILLR Secondary Metric Eligibility and Missing History
(:small[[Parent](#secondary-metrics) | Related: [Exact rules and missing values](#willr-exact-boundaries-and-missing-values)])

| Situation | What the app can establish |
|---|---|
| Current WILLR is unavailable | Missing, not Neutral. |
| Valid authoritative score but range reconstruction not verified | Rule may remain valid; secondary interpretation withheld. |
| Current or preceding expected session missing/invalid | No validated one-session alignment/transition across the gap. |
| Fewer than 20 preceding consecutive verified sessions | Midpoint eligibility unavailable; no invented triangle. |
| Momentum Failure observed in shorter valid history | Recognize a complete qualifying pattern; absence cannot be established when the relevant history is incomplete. |
| Incomplete/invalid episode | Reset; do not connect observations across the gap. |
| Primary classification or active rule evidence disagrees | Verified safe fallback; no fabricated Rule or secondary evidence. |
| Ordinary number, no symbol | No validated event shown today; not proof all inputs were ready. |

The primary rule helper counts observed rows as designed. The secondary evidence additionally checks expected-session continuity and range validity, so valid primary classification does not guarantee secondary readiness. No future data is used to mark an earlier date.


---

## Understanding Williams %R
:small[[Back to top](#summary-willr-signals) | Related: [WILLR(14) Rule Translation](#willr14-rule-translation) | [Moving ranges](#pricewillr-alignment-and-moving-range-context)]

### WILLR Brief Overview and the Simplest Mental Model
(:small[[Parent](#understanding-williams-r)])

Williams %R asks one simple question: **Where is today's closing price between the recent highest high and lowest low?** A $100 stock price alone does not tell you whether the stock is at the top or bottom of its recent trading range. Williams %R does. Unlike Stochastic, it has one primary output rather than a %K and %D pair. The selected period (5, 14 or 20) refers to the most recent trading observations, not calendar days. For WILLR(14), it is the 14-observation range through today.

### Reading the WILLR Negative Scale
(:small[[Parent](#understanding-williams-r)])

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/willr_negative_scale.png" alt="Illustrative $100–$120 range: the negative oscillator scale maps directly to the relative position of the closing price." width="500">
    <p><em>Figure 14. Illustrative $100–$120 range: the negative oscillator scale maps directly to the relative position of the closing price.</em></p>
</div>

| WILLR | Simple range-position interpretation |
|---:|---|
| 0 | At the recent high |
| −5 | Only 5% of the range below the high |
| −20 | Near the upper end |
| −50 | Halfway between the high and low |
| −80 | Near the lower end |
| −95 | Only 5% of the range above the low |
| −100 | At the recent low |

A more-negative number such as −95 indicates lower relative positioning; a less-negative number such as −5 indicates higher positioning. **Rising WILLR moves toward 0, not toward −100.**

### WILLR Calculation with Real Units
(:small[[Parent](#understanding-williams-r)])

Let H be the highest High, L the lowest Low and C the current Close series selected by the application, for the selected lookback n.

$$\mathrm{WILLR}_n=-100\times\frac{H_n-C_t}{H_n-L_n}.$$

| Component | What it means |
|---|---|
| H − L | Width of the most recent high-low range, in price units. |
| H − C | How far the close is below the high, in price units. |
| (H − C) ÷ (H − L) | Fraction of the whole range between the close and high. |
| Multiply by −100 | Express distance below the high on a −100 to 0 scale. |

The percentage of the range **above the low** is 100 + WILLR. For −95, this is 5%. This is a position in a range, not the percentage amount by which the stock has lost value. Volume does not enter the calculation.

### Worked WILLR Range-Position Calculation
(:small[[Parent](#understanding-williams-r)])

Suppose the recent 14-session high was \$120, low \$100 and today's close \$101. The range is \$20; the close is \$19 below the high. WILLR = −100 × 19 ÷ 20 = −95. The close is $1 above the low (1 ÷ 20 = 5% of the range). That is severe low positioning, but WILLR(14)'s **actual score** depends on severity and recent observations. If yesterday was −65 and the last four were −50, −50, −65, −95, today is Neutral (not below −97; only one of two and one of four below −90). The same value −95 with three of four below −90 is Strong Buy. Read [Rule Translation](#willr14-rule-translation) rather than infer the Signal from the number alone.

### Higher and Lower Can Sound Backward
(:small[[Parent](#understanding-williams-r)])

- −95 → −80 is rising WILLR (closer to 0).
- −2 → −4 is falling WILLR (farther from 0), although the close is still near the high. This is the rollover used in Strong Sell.
- Rising WILLR does not guarantee rising price because the [range moves](#pricewillr-alignment-and-moving-range-context).

### WILLR Industry-standard Baseline
(:small[[Parent](#understanding-williams-r) | [Conventional vs project zones](#conventional-zones-versus-project-signal-thresholds)])

Williams %R normally ranges from −100 to 0. Practitioner references commonly describe oversold around −80 and overbought around −20, a centerline near −50, and potential momentum failure after an extreme. The project's strict secondary zone tests are below −80 and above −20; its primary rules are more selective and parameter-specific. The project uses WILLR primarily as a **contrarian range-position / exhaustion indicator**, not a simple momentum-continuation score. Overbought or oversold readings can persist in strong trends. See [References and Further Reading](#willr-references-and-further-reading).

### WILLR Price Basis and Complete-Window Requirements
(:small[[Parent](#understanding-williams-r) | Related: [Secondary eligibility](#willr-secondary-metric-eligibility-and-missing-history)])

The preprocessor uses the canonical price series (Adjusted Close if the input contains it; otherwise Close) alongside the available High and Low columns. The current secondary verification reconstructs WILLR from the same convention. It requires a complete valid rolling HLC window, positive range width, current Close in the day's High/Low range, bounded WILLR and numerical formula agreement. Invalid data or gaps interrupt the secondary history. The formula agreement check is not a tolerance for Signal boundaries or event inequalities.

A historical series can contain different price-adjustment bases due to acquisition or corporate actions. Agreement with the supplied HLC data does **not** prove uniform historical adjustment provenance. The implementation does not globally repair historical price data. Do not interpret a range-dependent explanation as a certification of corporate-action consistency.

The primary computation needs enough history to define its selected lookback; if a reading is unavailable, it is Missing, not Neutral. The primary rule's observed-row persistence windows and the secondary event's stricter expected-session windows are different requirements. Cached views can reflect different source snapshots; if values disagree, compare dates, price basis and source freshness before interpreting a discrepancy.

### WILLR Value-added Use
(:small[[Parent](#understanding-williams-r) | Related: [Use with](#willr-use-with)])

Use WILLR when you want to know whether price is unusually close to its own recent high or low and, in the 14/20 settings, whether low positioning has persisted. Secondary evidence adds chronology, structural change and the actual price relationship. It is a useful relative-location lens alongside broader price trend, participation and trend strength, not a standalone forecast.

---

## WILLR(14) Rule Translation
(:small[[Back to top](#summary-willr-signals) | Related: [Primary Signal Summary](#primary-signal-summary) | [Comparison of the three settings](#comparison-of-the-three-williams-r-settings)])


The following translations explain the exact expressions in the unchanged master rulebook for the primary WILLR(14) setting. Each expression is followed by a literal component breakdown, plain-English interpretation and examples. Apply the same reading method to the other two settings in the [comparison section](#comparison-of-the-three-williams-r-settings). The helper's strict comparisons, inclusion of the current observed row, and incomplete-history behavior are explained in [exact boundaries and missing values](#willr-exact-boundaries-and-missing-values).

### WILLR Severity Persistence and Rollover
(:small[[Parent](#willr14-rule-translation)])

| Concept | Meaning | How WILLR(14) uses it |
|---|---|---|
| Severity | How close is today's close to the end of its rolling range? | Below −97 is an immediate Buy path; high-side threshold is −7. |
| Persistence | How often has the close been very near the low? | Two consecutive below −90 or 3 of the last 4 below −90 with current below −90. |
| Rollover | Has relative positioning started falling from the preceding reading? | Strong Sell needs ≥ −5 and a strict fall. |

The Buy side is deliberately asymmetric to the Sell side. Strong Buy needs persistent extreme-low positioning, whereas Strong Sell needs a current extreme-high position and a one-observation rollover. Neither rule requires a price reversal. Check Strong Buy before ordinary Buy when interpreting the low-side paths; Strong Sell overrides ordinary Sell.

---

### Strong buy (WILLR)
(:small[[Parent](#willr14-rule-translation)])

```json
"strong_buy": "WILLR_14 < -90 and count_below(WILLR_14, -90, 4) >= 3"
```

$\large{\textsf{Literal component breakdown}}$

:blue-background[WILLR_14 < -90]

* The current Williams %R reading is below :gray-background[-90].
* Price is closing within the lowest portion of its recent 14-period high-low range.
* Layman’s translation: **price is closing extremely close to the bottom of its recent range.**

:blue-background[count_below(WILLR_14, -90, 4) >= 3]

* Look at the most recent 4 WILLR observations.
* At least 3 of those 4 readings must be below :gray-background[-90].
* Layman’s translation: **price has been closing extremely close to the bottom of its recent range repeatedly — not just for one isolated observation.**

:blue-background[... < -90 and count_below(...) >= 3]

* Both conditions must be true.
* The current reading must still be below :gray-background[-90].
* The recent 4-observation history must contain at least 3 readings below :gray-background[-90].
* Layman’s translation: **price is still extremely low in its recent range, and that extreme-low condition has persisted.**

$\large{\textsf{Literal summary}}$

The current WILLR reading is below :gray-background[-90], and at least 3 of the last 4 WILLR readings were below :gray-background[-90].

$\large{\textsf{Plain-English version}}$

Price is closing extremely close to the bottom of its 14-period range, and it has spent most of the last four observations near that bottom.

$\large{\textsf{Interpretation}}$

This is a **persistent extreme-low contrarian condition**. Persistence is a measure of repeated range position, not a requirement that price has recovered.

The signal requires two layers:

1. price is still extremely close to the bottom of its recent range **now**;
2. that very-low condition has occurred in at least 3 of the last 4 observations.

For example:

```text
-92 → -94 → -88 → -93
```

Three of those four readings are below :gray-background[-90], and the latest reading is also below :gray-background[-90].

→ **Strong Buy**

The important idea is **persistence**:

> A single very-low reading normally does not produce Strong Buy. Price must repeatedly close near the bottom of its recent range.

$\large{\textsf{Notes / confidence}}$

* :blue-background[< -90] means price is extremely close to the bottom of the 14-period range.
* :blue[3 of the last 4] allows one temporary interruption within the four-observation window, provided the current reading is still below −90.
* Strong Buy does **not** mean price has definitely reached its bottom.
* Price can remain near the bottom of its recent range during a prolonged decline.
* The rule should therefore be read as **“persistent extreme-low condition”**, not “guaranteed rebound.”

---

### Buy (WILLR)
(:small[[Parent](#willr14-rule-translation)])

```json
"buy": "(WILLR_14 < -97 or count_below(WILLR_14, -90, 2) >= 2) and count_below(WILLR_14, -90, 4) < 3"
```

$\large{\textsf{Literal component breakdown}}$

:blue-background[WILLR_14 < -97]

* The current Williams %R reading is below :gray-background[-97].
* Price is closing almost at the absolute bottom of its recent 14-period range.
* This condition can trigger Buy immediately.
* Layman’s translation: **today's closing price is exceptionally close to the lowest point of its recent range.**

:blue-background[count_below(WILLR_14, -90, 2) >= 2]

* Look at the most recent 2 WILLR observations.
* Both must be below :gray-background[-90].
* Layman’s translation: **price has closed extremely close to the bottom of its recent range for two observations in a row.**

:blue-background[WILLR_14 < -97 or count_below(WILLR_14, -90, 2) >= 2]

* Only one of these two paths needs to be true.
* Buy can therefore happen through **severity** or **persistence**.
* Layman’s translation: **either today's reading is exceptionally low, or price has stayed very low for two observations in a row.**

:blue-background[count_below(WILLR_14, -90, 4) < 3]

* For a complete four-observation window, fewer than 3 readings are below :gray-background[-90]. If incomplete, the helper returns a fallback of 0; that does not establish an actual zero count.
* This prevents a mature Strong Buy setup from remaining classified as ordinary Buy.
* Layman’s translation: **the extreme-low condition has not yet lasted long enough to become Strong Buy.**

$\large{\textsf{Two ways to reach Buy}}$

| Buy path                 | What must happen                              | Beginner translation                                                                                  |
| ------------------------ | --------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| **Extreme-reading path** | Current WILLR :gray-background[< -97]                         | **Price is almost at the absolute bottom of its recent 14-period range.**                             |
| **Persistence path**     | Both of the last 2 WILLR readings are :gray-background[< -90] | **Price has stayed extremely close to the bottom of its recent range for two observations in a row.** |

In either case:

```text
the four-observation count helper must return less than 3
```

because otherwise the setup has matured into Strong Buy.

$\large{\textsf{Literal summary}}$

WILLR is either below :gray-background[-97] now **or** has been below :gray-background[-90] for both of the last two observations, while fewer than 3 of the last 4 observations are below :gray-background[-90].

$\large{\textsf{Plain-English version}}$

Price is extremely close to the bottom of its recent range.

That is enough for Buy if either:

1. today's reading is exceptionally extreme; **or**
2. price has remained very close to the bottom for two observations in a row.

If that very-low condition appears in at least 3 of the last 4 observations **and today remains below −90**, the Signal advances to Strong Buy.

$\large{\textsf{Interpretation}}$

This is an **extreme-low contrarian Buy condition that has not yet matured into the persistence-based Strong Buy state**.

The progression can look like this:

```text
First ordinary reading below -90
→ Neutral

Exceptionally deep reading below -97
→ Buy immediately

Two consecutive readings below -90
→ Buy

3 of the last 4 readings below -90,
with the current reading still below -90
→ Strong Buy
```

$\large{\textsf{Notes / confidence}}$

* Buy does **not** require price to have started rising.
* A reading below :gray-background[-97] is sufficiently extreme to bypass the normal two-observation persistence requirement.
* The two-reading path recognizes repeated weakness even if neither observation reaches :gray-background[-97].
* [Buy](#buy-willr) means **“extreme-low setup”**, not “confirmed bottom.”
* In a persistent decline, price may continue falling after the Buy condition first appears.

---

### Neutral (WILLR)
(:small[[Parent](#willr14-rule-translation)])

```json
"neutral": "(WILLR_14 >= -90 and WILLR_14 < -7) or (WILLR_14 >= -97 and WILLR_14 < -90 and count_below(WILLR_14, -90, 2) < 2 and count_below(WILLR_14, -90, 4) < 3)"
```

$\large{\textsf{Literal component breakdown}}$

The Neutral rule has **two separate paths**.

$\large{\textsf{Neutral path 1 – ordinary middle range}}$

:blue-background[WILLR_14 >= -90]

* WILLR is :gray-background[-90] or higher.
* Price is not inside the project's very-low Buy-side zone.
* Layman’s translation: **price is not extremely close to the bottom of its recent range.**

:blue-background[WILLR_14 < -7]

* WILLR remains below the Sell threshold.
* Price is not yet close enough to the top of the range to trigger Sell.
* Layman’s translation: **price is not extremely close to the top of its recent range either.**

Together:

```text
WILLR_14 >= -90 and WILLR_14 < -7
```

means:

> **Price is somewhere between the project's extreme-low Buy zone and extreme-high Sell zone.**

This is the straightforward form of Neutral.

$\large{\textsf{Neutral path 2 – very low, but not yet enough for Buy or Strong Buy}}$

```text
WILLR_14 >= -97
and WILLR_14 < -90
and count_below(WILLR_14, -90, 2) < 2
and count_below(WILLR_14, -90, 4) < 3
```

This clause covers an important special case:

> **Price is already very close to the bottom of its recent range, but the reading is neither extreme enough nor persistent enough to qualify for Buy or Strong Buy yet.**

:blue-background[WILLR_14 >= -97 and WILLR_14 < -90]

* WILLR is below :gray-background[-90], so price is very close to the bottom of its recent 14-period range.
* But WILLR is not below :gray-background[-97].
* Therefore the immediate “exceptionally deep reading” Buy path has not triggered.
* Layman’s translation: **price is very low, but today's reading alone is not extreme enough to earn Buy.**

:blue-background[count_below(WILLR_14, -90, 2) < 2]

* Fewer than 2 of the last 2 readings were below :gray-background[-90].
* In practice, the stock has **not been below :gray-background[-90] for two observations in a row**.
* Therefore the normal persistence-based Buy condition has not triggered.
* Layman’s translation: **price has not stayed this low for two consecutive observations.**

:blue-background[count_below(WILLR_14, -90, 4) < 3]

* Fewer than 3 of the last 4 readings were below :gray-background[-90].
* Therefore the broader persistence-based Strong Buy condition has not triggered.
* Layman’s translation: **price also has not spent enough of the last four observations this close to the bottom to qualify as Strong Buy.**

So all four pieces together mean:

> **Price is very low in its recent range, but today's reading is not below :gray-background[-97], it has not been below :gray-background[-90] for two consecutive observations, and it has not been below :gray-background[-90] often enough over the last four observations to qualify as Strong Buy. Therefore it remains Neutral.**

$\large{\textsf{Why are both persistence checks needed?}}$

The two conditions:

```text
count_below(WILLR_14, -90, 2) < 2
```

and:

```text
count_below(WILLR_14, -90, 4) < 3
```

check for **two different kinds of persistence**.

| Check                     | What it asks                                                                                          | Signal it keeps separate from Neutral |
| ------------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------- |
| :blue-background[count_below(..., 2) < 2] | “Have the last **two observations in a row** both been below :gray-background[-90]?”                                  | **Buy**                               |
| :blue-background[count_below(..., 4) < 3] | “Have at least **3 of the last 4 observations** been below :gray-background[-90], even if they were not consecutive?” | **Strong Buy**                        |

Both count helpers include today and require complete observed-row windows to return an actual count. Incomplete windows return a fallback of 0; the dynamic Rule distinguishes incomplete history from a verified count.

The first looks for a **short consecutive streak**.

The second looks for **broader persistence across four observations**.

Those are not the same pattern.

$\large{\textsf{Example 1 – first very-low reading: Neutral}}$

```text
-50 → -50 → -65 → -94
```

Current WILLR is :gray-background[-94].

* It is below :gray-background[-90].
* It is not below :gray-background[-97].
* Only 1 of the last 2 readings is below :gray-background[-90].
* Only 1 of the last 4 is below :gray-background[-90].

→ **Neutral**

Beginner translation:

> **Price has just entered the very-low zone, but one reading alone is not enough.**

$\large{\textsf{Example 2 – two very-low readings in a row: Buy}}$

```text
-50 → -65 → -94 → -93
```

Now the last two observations are both below :gray-background[-90].

So:

```text
count_below(WILLR_14, -90, 2) = 2
```

The last four contain exactly 2 readings below −90, so Strong Buy does not qualify. The Neutral condition fails.

→ **Buy**

Beginner translation:

> **Price has stayed very close to the bottom for two observations in a row, so the signal advances from Neutral to Buy.**

$\large{\textsf{Example 3 – not two in a row, but 3 of the last 4: Strong Buy}}$

```text
-92 → -91 → -50 → -94
```

The last two observations are:

```text
-50 → -94
```

so they are not both below :gray-background[-90].

But across all four observations:

```text
-92 ✓
-91 ✓
-50 ✗
-94 ✓
```

three are below :blue-background[-90].

So:

```text
count_below(WILLR_14, -90, 4) = 3
```

→ **Strong Buy**

Beginner translation:

> **The stock did not stay below :gray-background[-90] for the last two observations in a row, but it has still spent most of the last four observations near the bottom of its range. That broader persistence is enough for Strong Buy.**

$\large{\textsf{The simplest way to understand Neutral}}$

For WILLR(14), Neutral means one of two things:

```text
1. Price is not in either active extreme zone.

OR

2. Price has entered the very-low zone,
   but it has not yet done enough to earn Buy or Strong Buy.
```

For the second case, ask:

```text
First: is today below -90 and are at least 3 of the last 4 below -90?
→ If yes: Strong Buy.

Otherwise, is today exceptionally deep below -97?
→ If yes: Buy.

Otherwise, have the last two readings both been below -90?
→ If yes: Buy.

If all three answers are no:
→ Neutral.
```

$\large{\textsf{Literal summary}}$

Neutral means either:

1. WILLR is at/above :gray-background[-90] and strictly below :gray-background[-7]; **or**
2. WILLR is at/above :gray-background[-97] and strictly below :gray-background[-90], but it has qualified for neither the immediate extreme-reading Buy path, the two-consecutive-observation Buy path, nor the 3-of-4 Strong Buy path.

$\large{\textsf{Plain-English version}}$

Price is either in the broad middle of its recent range, **or it has only recently moved very close to the bottom and has not yet become extreme or persistent enough to earn a Buy signal.**

$\large{\textsf{Interpretation}}$

This is a **middle-range or not-yet-qualified extreme state**.

The second Neutral path is essentially a waiting state:

> **“Price is unusually low, but we do not yet have enough evidence to promote the signal.”**

A :gray-background[-94] Neutral reading therefore means something different from a :gray-background[-50] Neutral reading:

```text
-50 Neutral
= ordinary middle-range condition

-94 Neutral
= very-low condition that has not yet qualified for Buy
```

$\large{\textsf{Notes / confidence}}$

* :blue-background[WILLR = -90] belongs to ordinary Neutral because the Buy-side tests require values strictly below :gray-background[-90].
* A first reading such as :gray-background[-94] can remain Neutral.
* A first reading below :gray-background[-97] can become Buy immediately because severity alone is sufficient when the four-observation Strong Buy condition has not qualified.
* Two consecutive readings below :gray-background[-90] qualify Buy when the four-observation Strong Buy condition has not qualified.
* Three of the last four readings below :gray-background[-90], with the current reading also below :gray-background[-90], become Strong Buy — even if the last two readings are not both below :gray-background[-90].
* Neutral therefore acts as both the ordinary middle state **and** the temporary holding state for a newly extreme reading that has not yet met a stronger rule.

---

### Sell (WILLR)
(:small[[Parent](#willr14-rule-translation)])

```json
"sell": "WILLR_14 >= -7"
```

$\large{\textsf{Literal component breakdown}}$

:blue-background[WILLR_14 >= -7]

* The current Williams %R value is :gray-background[-7] or closer to :gray-background[0].
* Price is closing extremely close to the top of its recent 14-period range.
* Layman’s translation: **price is trading very near the highest part of its recent range.**

Because Williams %R uses a negative scale:

```text
-5 is HIGHER than -20

-2 is closer to the recent high than -10
```

$\large{\textsf{Literal summary}}$

WILLR is :gray-background[-7] or higher.

$\large{\textsf{Plain-English version}}$

Price is closing extremely close to the top of its recent 14-period range.

$\large{\textsf{Interpretation}}$

This is a **contrarian extreme-high condition**.

The Sell signal says:

> Price is stretched toward the very top of where it has traded recently.

It does **not** say that price has already begun falling.

For example:

```text
WILLR = -4
```

means price is extremely close to the recent high.

That is enough to satisfy Sell unless the Strong Sell condition also applies.

$\large{\textsf{Notes / confidence}}$

* The Williams %R scale is reversed-looking: values closer to :gray-background[0] correspond to higher positions in the recent range.
* Sell is triggered by the current extreme reading alone.
* The rule does not require a downturn or reversal.
* A strong uptrend can keep WILLR near :gray-background[0] for multiple observations.
* Sell should therefore be read as **“extreme-high / stretched condition”**, not “price must fall next.”

---

### Strong sell (WILLR)
(:small[[Parent](#willr14-rule-translation)])

```json
"strong_sell": "WILLR_14 >= -5 and falling_2bar(WILLR_14, 1)"
```

$\large{\textsf{Literal component breakdown}}$

:blue-background[WILLR_14 >= -5]

* The current WILLR reading is :gray-background[-5] or closer to :gray-background[0].
* Price is closing exceptionally close to the top of its recent 14-period range.
* This is more extreme than the ordinary Sell threshold of :gray-background[-7].
* Layman’s translation: **price is almost at the top of its recent range.**

:blue-background[falling_2bar(WILLR_14, 1)]

* Despite the helper's legacy name, the explicit argument :gray-background[1] makes this a current-versus-prior-observation comparison.
* The current WILLR value is lower than the immediately preceding WILLR value.
* Example:

```text
prior WILLR   = -2
current WILLR = -4
```

Since :gray-background[-4] is lower than :gray-background[-2], WILLR has fallen.

* Layman’s translation: **the indicator has started moving away from the very top of the range.**

:blue-background[WILLR_14 >= -5 and falling_2bar(WILLR_14, 1)]

* Both conditions must be true.
* Price must still be exceptionally close to the recent high.
* WILLR must also have moved lower from the prior observation.
* Layman’s translation: **price is still extremely high in its recent range, but the first sign of movement away from that high has appeared.**

$\large{\textsf{Literal summary}}$

WILLR is at least :gray-background[-5], and the current WILLR reading is lower than the previous reading.

$\large{\textsf{Plain-English version}}$

Price is extremely close to the top of its recent range, but Williams %R has just started moving lower.

$\large{\textsf{Interpretation}}$

This is an **extreme-high condition with an initial sign of retreat from the high**.

For example:

```text
-2 → -4
```

The current :gray-background[-4] reading still places price extremely close to the top of its recent range.

But WILLR has moved down from :gray-background[-2] to :gray-background[-4].

→ **Strong Sell**

The key difference is:

```text
Sell
= extremely close to the recent high

Strong Sell
= even closer to the recent high
  + beginning to move away from that high
```

$\large{\textsf{Notes / confidence}}$

* :gray-background[-5] is a more extreme threshold than the ordinary :gray-background[-7] Sell cutoff.
* The falling test compares only the current observation with the immediately preceding observation.
* Strong Sell does not require a long decline.
* It identifies an **initial rollover while price is still near the top of its range**.
* It is not proof that a durable top has formed.

---

### WILLR Exact Boundaries and Missing Values
(:small[[Parent](#willr14-rule-translation) | Related: [Secondary evidence eligibility](#willr-secondary-metric-eligibility-and-missing-history)])

| Setting / situation | Exact interpretation |
|---|---|
| WILLR(5) = −97 / −95 | −97 qualifies Strong Buy; −95 qualifies Buy. |
| WILLR(14) = −97 | Immediate below-−97 route does **not** qualify on equality; check persistence. |
| WILLR(14) = −90 | Ordinary Neutral at this boundary; the below-−90 tests are strict. |
| WILLR(20) = −99.9 | Exceptional floor override does not qualify on equality; evaluate persistence. |
| WILLR(20) = −90 | Not the persistent Strong Buy current-value condition; may qualify Buy. |
| WILLR(20) = −85 | Ordinary Neutral at this boundary. |
| WILLR(5/14/20) = −5 | Sell threshold satisfied; Strong Sell only if current value strictly falls from previous observation. |
| WILLR(14) = −7 / WILLR(20) = −10 | Sell qualifies; not high enough for Strong Sell. |
| Prior WILLR missing | Rollover cannot be established. A current high reading may still qualify Sell. |
| Current WILLR missing | Missing, not Neutral. |

Primary classification uses **unrounded** values. A displayed −97.00 may be slightly above or below −97 internally; read the actual Rule rather than infer strict boundary qualification from rounded display alone.

$\large{\textsf{How the count helper handles incomplete history}}$

The executable count_below function examines the current observed row and preceding rows (2 or 4 observations). It counts strict below-threshold readings only when every observation in that window is present; otherwise it returns 0 as a safe fallback to prevent the persistence test maturing prematurely. A fallback of zero is **not** a measured zero count. Example: if only one valid reading −98 exists, the WILLR(14) severity route can still qualify Buy with the incomplete four-observation helper result of 0. The hover should say history incomplete rather than claim zero actual extreme readings. If the current reading is −94 with insufficient history, persistence cannot qualify and the primary rule may classify Neutral even though the reading is extreme. Primary classification and secondary range verification are distinct.

---


## Comparison of the Three Williams %R Settings
(:small[[Back to top](#summary-willr-signals)])

The three settings all answer the same basic question:

> **Where is the closing price inside its recent high-low range?**

But they use different lookback periods **and different project-specific signal rules**.

They should therefore not be treated as identical rules applied at three speeds. The complete component-by-component explanation is provided for [WILLR(14)](#willr14-rule-translation); the exact comparison tables below show the corresponding rules for all three settings. All three use the same secondary-event definitions on their own chronological oscillator series.

| Setting     | Relative speed     | What it emphasizes                                                  | Project rule style                                                                                           | Main trade-off                                                                                 |
| ----------- | ------------------ | ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- |
| [WILLR(5)](#willr5-rules-interpretation)  | Fastest            | Very short-term range extremes                                      | Direct, highly selective level thresholds                                                                    | Responds quickly, but short lookback values can move sharply from one observation to the next  |
| [WILLR(14)](#willr14-rules-interpretation) | Balanced / primary | Intermediate range position plus persistence near the lower extreme | Severity **or** persistence for Buy; broader persistence for Strong Buy; high-end rollover for Strong Sell   | More context than WILLR(5) while remaining reasonably responsive                               |
| [WILLR(20)](#willr20-rules-interpretation) | Slowest            | Broader, slower range extremes and more persistent weakness         | Two-observation persistence for Buy; 3-of-4 persistence for Strong Buy; exceptional :blue-background[< -99.9] floor override | Filters more short-term movement, but normally takes more evidence to produce Buy-side signals |

### WILLR Practical Selection Guide
(:small[[Parent](#comparison-of-the-three-williams-r-settings)])

```text
Use WILLR(5)
when very short-term range extremes matter most.

Use WILLR(14)
when you want the balanced primary setting
and want persistence to matter.

Use WILLR(20)
when you want a slower range-position view
and generally require more persistent weakness
before assigning Buy / Strong Buy.
```

### WILLR Thresholds Are Not Interchangeable
(:small[[Parent](#comparison-of-the-three-williams-r-settings) | Related: [Exact boundaries](#willr-exact-boundaries-and-missing-values)])

The three settings intentionally use different rule thresholds.

For example:

```text
WILLR(5)
Strong Buy = <= -97

WILLR(14)
Strong Buy = persistent readings below -90

WILLR(20)
Strong Buy = persistent readings below -90
             OR an exceptional reading below -99.9
```

So a value of :gray-background[-96] can mean different things depending on the WILLR setting and its recent history.

The **number tells you range position**.

The **signal tells you how that setting's rulebook interprets that number and recent sequence**.

---

### WILLR(14) Rules interpretation
(:small[[Parent](#comparison-of-the-three-williams-r-settings) | [Detailed rule translation](#willr14-rule-translation)])

| Source        | Signal      | Rule logic                                                                                                                                                | What's happening                                                                                                                                                    | Answers the question                                                                            | Bottom-line                                                                                                 |
| ------------- | ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| **WILLR(14)** | Strong Buy  | :blue-background[WILLR_14 < -90 and count_below(WILLR_14, -90, 4) >= 3]                                                                                                   | Price is extremely close to the bottom of its recent range and has been there repeatedly.                                                                           | *“Is price near the bottom of its recent range, and has that extreme-low condition persisted?”* | **Price has repeatedly been closing near the bottom of its recent range.**                                  |
| **WILLR(14)** | Buy         | :blue-background[(WILLR_14 < -97 or count_below(WILLR_14, -90, 2) >= 2) and count_below(WILLR_14, -90, 4) < 3]                                                            | Price is either exceptionally close to the bottom now or has stayed very low for two observations, but the longer Strong Buy persistence condition has not matured. | *“Is price exceptionally low now, or has it stayed very low long enough to trigger Buy?”*       | **Price is extremely low in its recent range, but the stronger persistence condition has not yet matured.** |
| **WILLR(14)** | Neutral     | :blue-background[(WILLR_14 >= -90 and WILLR_14 < -7) or (WILLR_14 >= -97 and WILLR_14 < -90 and count_below(WILLR_14, -90, 2) < 2 and count_below(WILLR_14, -90, 4) < 3)] | Price is either in the broad middle of its recent range or has only just entered the very-low zone without enough severity or persistence for Buy.                  | *“Is price outside the active extremes, or only beginning to enter the very-low zone?”*         | **Price is either in the middle of its recent range or only beginning to look unusually low.**              |
| **WILLR(14)** | Sell        | :blue-background[WILLR_14 >= -7]                                                                                                                                         | Price is extremely close to the top of its recent range.                                                                                                            | *“Is price currently stretched near the top of its recent range?”*                              | **Price is trading very near the top of its recent range.**                                                 |
| **WILLR(14)** | Strong Sell | :blue-background[WILLR_14 >= -5 and falling_2bar(WILLR_14, 1)]                                                                                                            | Price is exceptionally close to the top of its recent range, but WILLR has started moving lower.                                                                    | *“Is price extremely high in its recent range and beginning to move away from that high?”*      | **Price is extremely high in its recent range and is showing an initial sign of retreat.**                  |

### WILLR(5) Rules interpretation
(:small[[Parent](#comparison-of-the-three-williams-r-settings)])

| Source       | Signal      | Rule logic                                   | What's happening                                                                                                           | Answers the question                                                                  | Bottom-line                                                                                     |
| ------------ | ----------- | -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| **WILLR(5)** | Strong Buy  | :blue-background[WILLR_5 <= -97]                             | Price is almost at the absolute bottom of its very short 5-period range.                                                   | *“Is price exceptionally close to the bottom of its short-term range?”*               | **Price is at an unusually deep short-term extreme.**                                           |
| **WILLR(5)** | Buy         | :blue-background[WILLR_5 > -97 and WILLR_5 <= -95]           | Price is extremely close to the bottom of its 5-period range, but not inside the strongest :blue-background[<= -97] zone.                  | *“Is price very close to its short-term low without reaching the most extreme zone?”* | **Price is very near the bottom of its short-term range.**                                      |
| **WILLR(5)** | Neutral     | :blue-background[WILLR_5 > -95 and WILLR_5 < -5]             | Price is outside both of the project's very narrow short-term extreme zones.                                               | *“Is price outside the unusually low and unusually high short-term extremes?”*        | **Price is not at one of the project's selected short-term extremes.**                          |
| **WILLR(5)** | Sell        | :blue-background[WILLR_5 >= -5]                             | Price is extremely close to the top of its 5-period range.                                                                 | *“Is price almost at the top of its short-term range?”*                               | **Price is at an unusually high short-term extreme.**                                           |
| **WILLR(5)** | Strong Sell | :blue-background[WILLR_5 >= -5 and falling_2bar(WILLR_5, 1)] | Price remains extremely close to the top of its 5-period range, but WILLR has just moved lower from the prior observation. | *“Is price at an extreme short-term high and beginning to move away from it?”*        | **Price is extremely high in its short-term range and has begun to retreat from that extreme.** |

$\large{\textsf{WILLR(5) – important context}}$

WILLR(5) is intentionally simple.

It does **not** wait for multi-observation Buy-side persistence.

Instead:

```text
<= -97
→ Strong Buy

> -97 through -95
→ Buy

> -95 through < -5
→ Neutral

>= -5
→ Sell

>= -5 and falling from the prior observation
→ Strong Sell
```

This makes WILLR(5) a **fast, severity-driven range-extreme indicator**.

Because the lookback contains only 5 periods, the range can change quickly. A sharp new high or low can therefore cause WILLR(5) to move substantially from one observation to the next.

---

### WILLR(20) Rules interpretation
(:small[[Parent](#comparison-of-the-three-williams-r-settings)])

| Source        | Signal      | Rule logic                                                                                                                                                                        | What's happening                                                                                                                                  | Answers the question                                                                              | Bottom-line                                                                           |
| ------------- | ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| **WILLR(20)** | Strong Buy  | :blue-background[WILLR_20 < -99.9 or (WILLR_20 < -90 and count_below(WILLR_20, -90, 4) >= 3)]                                                                                                     | Price is either essentially at the absolute bottom of its 20-period range, or has repeatedly remained extremely close to that bottom.             | *“Is price essentially at the range floor, or has it persistently stayed near the bottom?”*       | **Price is at an exceptional or persistent long-window low extreme.**                 |
| **WILLR(20)** | Buy         | :blue-background[WILLR_20 < -85 and count_below(WILLR_20, -85, 2) >= 2 and WILLR_20 >= -99.9 and (WILLR_20 >= -90 or count_below(WILLR_20, -90, 4) < 3)]                                          | Price has remained near the bottom of its 20-period range for two consecutive observations, but it has not qualified for either Strong Buy route. | *“Has price stayed unusually low for two observations without reaching Strong Buy?”*              | **Price has persistently remained near the bottom of its broader range.**             |
| **WILLR(20)** | Neutral     | :blue-background[(WILLR_20 >= -85 and WILLR_20 < -10) or (WILLR_20 < -85 and WILLR_20 >= -99.9 and count_below(WILLR_20, -85, 2) < 2 and (WILLR_20 >= -90 or count_below(WILLR_20, -90, 4) < 3))] | Price is either in the broad non-extreme zone or has entered the low zone without enough persistence to qualify as Buy/Strong Buy.                | *“Is price outside the active extremes, or has the low condition not persisted long enough yet?”* | **Price is either in the broad middle or only beginning to establish a low extreme.** |
| **WILLR(20)** | Sell        | :blue-background[WILLR_20 >= -10]                                                                                                                                                                 | Price is very close to the top of its broader 20-period range.                                                                                    | *“Is price stretched toward the top of its broader range?”*                                       | **Price is trading very near the top of its 20-period range.**                        |
| **WILLR(20)** | Strong Sell | :blue-background[WILLR_20 >= -5 and falling_2bar(WILLR_20, 1)]                                                                                                                                    | Price is exceptionally close to the top of its 20-period range and WILLR has just begun moving lower.                                             | *“Is price extremely high in its broader range and starting to retreat?”*                         | **Price is extremely high in its broader range and showing an initial rollover.**     |

$\large{\textsf{WILLR(20) – why Strong Buy has two paths}}$

WILLR(20) normally requires persistence for Strong Buy:

```text
Current WILLR < -90
+
at least 3 of the last 4 WILLR readings < -90
```

This means:

> **Price has repeatedly spent time extremely close to the bottom of its broader 20-period range.**

But WILLR(20) also has one exceptional override:

```text
WILLR_20 < -99.9
```

This means the closing price is effectively at the **absolute bottom of the 20-period range**.

That condition is sufficiently extreme that the rule does not wait for several observations of persistence.

So WILLR(20) Strong Buy can mean one of two things:

```text
Path 1 — exceptional floor

WILLR < -99.9
→ price is essentially at the absolute bottom
  of the 20-period range

OR

Path 2 — persistent extreme

WILLR < -90 now
+ at least 3 of the last 4 readings < -90
→ price has repeatedly remained extremely close
  to the bottom of the range
```

The floor override should **not** be interpreted as:

> “This is definitely the final market bottom.”

It means:

> **The current range position is so extreme that the project treats it as a Strong Buy condition immediately rather than waiting for persistence.**

Such floor events can still be followed by additional downside; a historical low position does not guarantee recovery. The rule therefore identifies an **exceptional contrarian extreme**, not a guaranteed turning point.

---

### Comparing Signals Across Multiple WILLR Settings
(:small[[Parent](#comparison-of-the-three-williams-r-settings)])

A reading of −96 is Buy for WILLR(5), but can be Neutral, Buy or Strong Buy for WILLR(14) depending on the history; WILLR(20) likewise depends on its own history (the −99.9 override does not qualify). Do not interpret the same current number as three independent votes. The underlying ranges overlap, event dates may differ, and even identical values may have different primary classifications. Use the setting appropriate to the desired horizon, then examine its own [Rule](#willr14-rule-translation) and [secondary evidence](#secondary-metrics).

---

## How to Interpret WILLR Patterns and Combinations
:small[[Back to top](#summary-willr-signals) | Related: [The WILLR Patterns You Should Recognize Immediately](#the-willr-patterns-you-should-recognize-immediately) | [Heatmap cell guide](#how-to-read-a-willr-heatmap-cell)]

Read **condition** (Signal), **dated development** (triangle/diamond), then **relationship** (Price/WILLR and moving ranges), followed by **duration** (zone context). The rows below are a factorized reference: select the applicable primary state/event row, then the same-day relationship and zone row. This covers all valid combinations without repeating every cross-product of 5 states and conditional fields or presenting impossible combinations as observed events.

### WILLR Categories for Interpreting Combinations
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations)])

| Category | How to recognize it | Useful reading |
|---|---|---|
| Compatible structural evidence | ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−36.87}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ / ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−54.86}}\textcolor{#A00000}{\textsf{ ◆}}}}$ — bullish Midpoint Crossing + confirmed bullish Momentum Failure, or bearish Midpoint Crossing + confirmed bearish Momentum Failure | Both a range-half transition and a reaction break occurred; not independent votes. |
| Conflicting | Buy/Strong Buy with bearish Midpoint Crossing or confirmed bearish Momentum Failure; Sell with bullish Midpoint Crossing or confirmed bullish Momentum Failure; or price disagreement | Keep both observations visible. Current stretch and actual/structural movement may point in different directions. |
| Early or Neutral | Neutral with a qualified event, developing pattern or extreme-zone context | Primary rules may not capture the most useful new development. |
| Persistent / routine | No new event but extreme duration or daily changes | Existing condition may deepen, ease or persist. |
| Unavailable | Missing history, range or classification evidence | Cannot establish absence; read the fallback and do not infer a new event. |

### WILLR Visual Pattern Lookup
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations) | [Most important patterns](#willr-at-a-glance-combinations) | [Worked examples](#practical-willr-reading-workflow-and-worked-examples)])

Use this section to match the actual cell appearance, then read the hover. The same appearance may represent different chronological patterns, so the label and hover evidence are both necessary. Values are representative, not universal threshold ranges; the corresponding period/history must qualify. P01–P18 reproduce the selected priorities, while L19–L33 supply additional material and common combinations. This is an illustrative recognition catalog; the tables following it define complete eligibility.

| Cell appearance | Pattern | Tier | Reading / condition | Learn more |
| --- | --- | --- | --- | --- |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−36.87}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ | [P01](#willr-at-a-glance-combinations) — Bullish transition | 3 | Two bullish events; price rises. | [SPY sequence](#example-f-spy-simultaneous-bullish-events); check trend/price structure. |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−54.86}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | [P02](#willr-at-a-glance-combinations) — Bearish transition | 3 | Two bearish events; price falls. | [SPY sequence](#example-i-spy-bearish-structural-development); check trend/price structure. |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−54.13}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ | [P03](#willr-at-a-glance-combinations) — Bullish structure before midpoint | 6 | Bullish reaction break before −50. | [AAPL sequence](#example-e-aapl-confirmed-bullish-momentum-failure-without-midpoint-crossing). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−38.00}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | [P04](#willr-at-a-glance-combinations) — Bearish structure before midpoint | 6 | Bearish reaction break before −50. | [Bearish mechanics](#bearish-momentum-failure). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−33.13}}}}$ | [P05](#willr-at-a-glance-combinations) — Bullish pullback recovery | 7 | Recovery crossing; check broader uptrend. | [SPY sequence](#example-d-spy-bullish-midpoint-crossing); [crossing context](#willr-midpoint-crossing-contexts). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−92.47}}}}$ | [P06](#willr-at-a-glance-combinations) — Bearish rebound failure | 7 | Deterioration crossing; check broader downtrend. | [SPY bearish crossing](#midpoint-crossing-worked-examples). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#40E0D0}{\textsf{−37.00}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ | [P07](#willr-at-a-glance-combinations) — Bullish structure, price contradicts | 4 | Bullish events but price falls. | [Moving-range context](#pricewillr-alignment-and-moving-range-context); [Example A](#example-a-spy-strong-buy-while-price-continues-falling). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#A000A0}{\textsf{−63.00}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | [P08](#willr-at-a-glance-combinations) — Bearish structure, price contradicts | 4 | Bearish events but price rises. | [Moving-range context](#pricewillr-alignment-and-moving-range-context); [Example C](#example-c-aapl-neutral-with-bearish-willr-bias). |
| ${\fcolorbox{#006400}{#006400}{\textcolor{#40E0D0}{\textsf{−96.56}}}}$ | [P09](#willr-at-a-glance-combinations) — Oversold relief illusion | 1 | Buy-side extreme; price falls while WILLR rises. | [SPY comparison](#example-a-spy-strong-buy-while-price-continues-falling). |
| ${\fcolorbox{#8B0000}{#8B0000}{\textcolor{#A000A0}{\textsf{−4.20}}}}$ | [P10](#willr-at-a-glance-combinations) — Overbought rollover illusion | 1 | Sell-side extreme; price rises while WILLR falls. | [AAPL range mechanism](#example-c-aapl-neutral-with-bearish-willr-bias) (Neutral analog). |
| ${\fcolorbox{#90EE90}{#90EE90}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−99.32}}}}$ | [P11](#willr-at-a-glance-combinations) — Contrarian low + renewed downside | 2 | Buy-side extreme + bearish crossing or break. | [SPY Buy + ▼](#example-j-spy-buy-with-bearish-midpoint-crossing). |
| ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#FFFFFF}{\textsf{−4.00}}\textcolor{#000060}{\textsf{ ◆}}}}$ | [P12](#willr-at-a-glance-combinations) — Contrarian high + renewed upside | 2 | Sell + bullish crossing or break. | [Restrictions](#willr-combinations-that-cannot-qualify). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#40E0D0}{\textsf{−59.57}}}}$ | [P13](#willr-at-a-glance-combinations) — Early bullish shift, no price recovery | Context* | Neutral; price falls while WILLR rises. | [SPY comparison](#example-b-spy-neutral-with-bullish-willr-bias). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#A000A0}{\textsf{−51.56}}}}$ | [P14](#willr-at-a-glance-combinations) — Early bearish shift, price still rises | Context* | Neutral; price rises while WILLR falls. | [AAPL comparison](#example-c-aapl-neutral-with-bearish-willr-bias). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−74.88}}}}$ | [P15](#willr-at-a-glance-combinations) — Developing turn | 9 | Hover: failed retest and first turn only. | [SPY developing](#example-g-developing-momentum-failure); [bearish mechanics](#bearish-momentum-failure). |
| ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−98.00}}}}$ / ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#FFFFFF}{\textsf{−2.00}}}}$ | [P16](#willr-at-a-glance-combinations) — Extreme persists or deepens | 5 / 8 | Extreme intensifies with same-direction price. | [Extreme positioning](#extreme-positioning-exhaustion-versus-continuation). |
| ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−94.00}}}}$ / ${\fcolorbox{#8B0000}{#8B0000}{\textcolor{#FFFFFF}{\textsf{−4.00}}}}$ | [P17](#willr-at-a-glance-combinations) — Early relief or rollover with price agreement | Context* | Extreme begins to ease with price agreement. | [Strong Buy](#strong-buy-willr) and [Strong Sell](#strong-sell-willr); [zone context](#extreme-zone-entry-persistence-and-exit). |
| ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−99.32}}}}$ | [P18](#willr-at-a-glance-combinations) — Extreme exit then recurrence | 8 | Hover: zone exit then return. | [SPY sequence](#example-h-extreme-zone-entry-persistence-and-exit). |
| ${\fcolorbox{#90EE90}{#90EE90}{\textcolor{#111111}{\textsf{−94.00}}}}$ | L19 — Buy with no new event | 5 / 8 | Low position meets severity/persistence; price and direction not known from cell. | [Buy Rule](#buy-willr). |
| ${\fcolorbox{#006400}{#006400}{\textcolor{#A000A0}{\textsf{−96.00}}}}$ | L20 — Strong Buy with bearish WILLR bias | Context* | Price rises, WILLR deteriorates. A rising price is not necessarily enough to move away from a rolling low. | [Alignment](#pricewillr-alignment-and-moving-range-context). |
| ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#40E0D0}{\textsf{−3.00}}}}$ | L21 — Sell with bullish WILLR bias | Context* | Price falls, WILLR rises, remaining near rolling high. No confirmed price direction change can be inferred beyond the one session. | [Alignment](#pricewillr-alignment-and-moving-range-context). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#40E0D0}{\textsf{−37.00}}}}$ | L22 — Bullish midpoint only, price falls | 4 | Qualified midpoint crossing, no confirmed diamond; price disagrees. | [Midpoint mechanics](#midpoint-crossings-50). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#A000A0}{\textsf{−63.00}}}}$ | L23 — Bearish midpoint only, price rises | 4 | Qualified midpoint crossing, no confirmed diamond; price disagrees. | [Midpoint mechanics](#midpoint-crossings-50). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#40E0D0}{\textsf{−54.00}}\textcolor{#0000FF}{\textsf{ ◆}}}}$ | L24 — Bullish Momentum Failure only, price falls | 4 / 6 | Confirmed reaction break without same-date midpoint; price disagrees. | [Momentum Failure](#momentum-failure-without-a-midpoint-crossing). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#A000A0}{\textsf{−46.00}}\textcolor{#A00000}{\textsf{ ◆}}}}$ | L25 — Bearish Momentum Failure only, price rises | 4 / 6 | Confirmed reaction break without same-date midpoint; price disagrees. | [Momentum Failure](#momentum-failure-without-a-midpoint-crossing). |
| ${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−98.00}}\textcolor{#FFC0C0}{\textsf{ ◆}}}}$ | L26 — Strong Buy with confirmed bearish Momentum Failure | 2 | Possible bearish structure at a severe low; Buy-side score and bearish structure conflict. | [Restrictions](#willr-combinations-that-cannot-qualify). |
| ${\fcolorbox{#CD5C5C}{#CD5C5C}{\textcolor{#FFFFFF}{\textsf{−6.00}}\textcolor{#000060}{\textsf{ ◆}}}}$ | L27 — Sell with confirmed bullish Momentum Failure | 2 | Possible high-side stretch alongside bullish structure; not Strong Sell. | [Restrictions](#willr-combinations-that-cannot-qualify). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−82.00}}}}$ / ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−18.00}}}}$ | L28 — Neutral within conventional extreme | 8 | Neither primary directional Signal qualifies; inspect the hover for entry, duration, exit or re-entry. | [Zones](#extreme-zone-entry-persistence-and-exit). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−42.00}}}}$ | L29 — Neutral with one series unchanged | 10 / Context* | No opposing font color; Trend and Price/WILLR Alignment distinguish one unchanged from agreement. | [Alignment](#pricewillr-alignment-and-moving-range-context). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−42.00}}}}$ | L30 — Neutral with no annotation or incomplete evidence | 10 | No verified new event displayed. An ordinary cell may still have useful hover context. | [Eligibility](#willr-secondary-metric-eligibility-and-missing-history). |
| Blank / unavailable | L31 — Missing value | 10 | Missing is not Neutral; no event or score should be fabricated. | [Warmup](#willr-exact-boundaries-and-missing-values). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−37.00}}}}$ | L32 — Bullish midpoint + developing bullish Momentum Failure | 7 / 9 | Triangle only; the reaction reference has not yet been exceeded. See hover for developing pattern. | [Developing](#developing-versus-confirmed-momentum-failure). |
| ${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−63.00}}}}$ | L33 — Bearish midpoint + developing bearish Momentum Failure | 7 / 9 | Triangle only; reaction reference not yet broken. See hover. | [Developing](#developing-versus-confirmed-momentum-failure). |

### Complete WILLR Signal and Secondary Event Combination Reference
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations) | Related: [Mathematical restrictions](#willr-combinations-that-cannot-qualify)])

The following table covers the complete **primary state × current dated oscillator direction** possibilities for valid evidence, grouping Buy/Strong Buy and Sell/Strong Sell only where their restrictions are identical. A bullish event means a bullish midpoint crossing and/or bullish developing or confirmed Momentum Failure; bearish is the mirror. A diamond means confirmation; a developing pattern is hover-only.

| Primary Signal | No new midpoint or Momentum Failure | Bullish dated event | Bearish dated event |
|---|---|---|---|
| Strong Buy (+2) | Persistent or exceptionally deep low; inspect price and duration. | Impossible with current Buy or Strong Buy. | Possible; severe low stretch plus adverse oscillator development. |
| Buy (+1) | Severity or persistence depending on period; inspect evidence. | Impossible with current Buy or Strong Buy. | Possible; low stretch plus deteriorating oscillator structure. |
| Neutral (0) | Non-extreme or insufficient qualification; other context can matter. | Possible; structural improvement without primary Buy. | Possible; structural deterioration without primary Sell. |
| Sell (−1) | Extreme-high positioning; may keep rising. | Possible; high stretch plus improving oscillator structure. | Impossible with current Sell or Strong Sell. |
| Strong Sell (−2) | Extreme-high rollover; actual price can disagree. | Impossible: Strong Sell requires falling WILLR; bullish events require rising. | Impossible with current Sell or Strong Sell. |

The event direction describes the present dated development. It does not overwrite the meaning of the primary score. Strong Buy and Buy have low-side severity/history differences; Strong Sell specifically requires a strict rollover. If the active rule or evidence is unverified, the table is not authority to infer a displayed event.

### Midpoint Crossing and Momentum Failure Agreement
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations)])

| Midpoint channel | Momentum Failure channel                                                 | Interpretation                                                                                                             |
| ---------------- | ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| None             | None                                                                     | No such new validated event displayed; condition/relationship/duration still matter.                                       |
| ▲                | None                                                                     | Qualified bullish range-half crossing; no verified [Momentum Failure](#williams-r-momentum-failure) reported on this date. |
| ▼                | None                                                                     | Qualified bearish range-half crossing; no verified Momentum Failure reported on this date.                                 |
| None             | Developing bullish / bearish                                             | Early failed retest and turn; no structural break, no diamond.                                                             |
| ▲                | Developing bullish                                                       | Midpoint crossed, but reaction high not yet exceeded; only triangle shown.                                                 |
| ▼                | Developing bearish                                                       | Midpoint crossed, but reaction low not yet broken; only triangle shown.                                                    |
| None             | ${\textcolor{DodgerBlue}{\textsf{◆}}}$ / ${\textcolor{Red}{\textsf{◆}}}$ | Confirmed structure without a qualifying same-day crossing.                                                                |
| ▲                | ${\textcolor{DodgerBlue}{\textsf{◆}}}$                                   | Bullish Midpoint Crossing and confirmed bullish Momentum Failure qualified today.                                          |
| ▼                | ${\textcolor{Red}{\textsf{◆}}}$                                          | Bearish Midpoint Crossing and confirmed bearish Momentum Failure qualified today.                                          |
| ▲                | Bearish developing / confirmed                                           | Impossible under the strict direction tests.                                                                               |
| ▼                | Bullish developing / confirmed                                           | Impossible under the strict direction tests.                                                                               |

A developing pattern can be on the same side of −50 as its reaction reference. A crossing while the reaction reference remains beyond today's value may legitimately coexist with developing-only structure. A lack of a same-day triangle does not prove no crossing ever happened earlier. Conversely, a triangle does not imply a reaction/retest sequence.

### Price Confirmation and Oscillator Disagreement
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations) | [Moving-range mechanics](#pricewillr-alignment-and-moving-range-context)])

| Current movement | No dated oscillator event | With compatible dated event direction |
|---|---|---|
| Price ↑ / WILLR ↑ | Actual and relative improvement | Supports bullish development, not proof of reversal. |
| Price ↓ / WILLR ↓ | Actual and relative deterioration | Supports bearish development, not proof of reversal. |
| Price ↓ / WILLR ↑ (turquoise) | Relative improvement without actual price recovery | Bullish structural development lacks price confirmation. |
| Price ↑ / WILLR ↓ (magenta) | Relative deterioration despite actual price strength | Bearish structural development lacks price confirmation. |
| Price unchanged / WILLR ↑ or ↓ | Range position moves without price movement | May have compatible bullish/bearish event; price is flat. |
| WILLR unchanged / Price ↑ or ↓ | Price moved without change in relative positioning | No strict new midpoint or Momentum Failure event. |
| Both unchanged | No directional change | No strict new event. |
| Relationship unavailable | Cannot establish alignment | Do not infer price confirmation; only separately verified events may display. |

A bullish dated event requires a rise in WILLR and a bearish one requires a fall, so the opposite numeric movement cannot coexist. If one side is flat, no opposing color is used. Price direction is a current-session observation, not a proof of a sustained trend.

### Extreme Signal and Zone Development Combinations
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations)])

| Zone development | Possible primary state / event interpretation |
|---|---|
| Fresh oversold or re-entry | Neutral, Buy or Strong Buy according to severity/history. A bearish midpoint or bearish Momentum Failure may accompany a sufficiently large deterioration; not a bullish completion. |
| Oversold persists | Neutral/Buy/Strong Buy can change as history develops; same-day bullish completion cannot finish inside oversold. |
| Oversold exit | Neutral or high-side classification, depending on current value; bullish midpoint or structural event only if the full event conditions qualify (a new exit alone is not a completed retest). |
| Fresh overbought or re-entry | Neutral, Sell or Strong Sell subject to rules; bullish midpoint or bullish Momentum Failure may accompany a large rise, but not Strong Sell on that same rise. |
| Overbought persists | Neutral/Sell/Strong Sell; no bearish completion while still overbought. |
| Overbought exit | Neutral or low-side classification; bearish midpoint/structure if otherwise eligible; exit alone not enough. |
| Direct leap across both zones | Can report one zone exit and opposite zone entry. Check midpoint origin and the actual existing episode; no assumed Momentum Failure. |
| No zone transition | Ordinary state or existing duration; independently evaluate validated events. |
| Zone history incomplete | Lower-bound duration if possible; no fabricated entry, exit or re-entry. |

Some conditions in these tables are **possible**, not guaranteed or necessarily observed. The precise threshold, current value, history and event geometry decide.

### WILLR Combinations That Cannot Qualify
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations)])

- Bullish midpoint completion requires current > −50; bearish requires current < −50. Hence no bullish triangle on Buy/Strong Buy and no bearish triangle on Sell/Strong Sell.
- Bullish Momentum Failure (developing or confirmed) must be outside the low extreme and strictly rising at recognition; bearish outside the high extreme and strictly falling. This excludes bullish Momentum Failure in Buy/Strong Buy and bearish Momentum Failure in Sell/Strong Sell. Strong Sell's required rollover excludes any bullish event, too.
- Opposing midpoint and Momentum Failure directions cannot both qualify on the same cell date because their current oscillator movements are contradictory. Two opposite directions in the same annotation channel are not presented as a single arbitrary mark.
- A bullish event cannot occur while the current WILLR falls or remains unchanged; a bearish event cannot occur while it rises or remains unchanged.
- Developing-only Momentum Failure never receives a diamond. Touching the reaction reference exactly is not confirmation.
- No directional overlay is inferred when required evidence or authoritative qualification is unverified.

### A Useful WILLR Order of Interpretation
(:small[[Parent](#how-to-interpret-willr-patterns-and-combinations) | Related: [Six Step WILLR Reading Workflow](#six-step-willr-reading-workflow)])

Establish Signal and Rule; reconstruct new dated events; distinguish compatible and conflicting developments; add actual Price/WILLR relationship and extreme chronology; finish with Context Interpretation and Bottom-line. When the pattern appears interesting, check complementary trend/price evidence rather than assuming the oscillator determines the future.

---

## Practical WILLR Reading Workflow and Worked Examples
:small[[Back to top](#summary-willr-signals) | Related: [Six Step WILLR Reading Workflow](#six-step-willr-reading-workflow) | [Full combination reference](#how-to-interpret-willr-patterns-and-combinations)]

These examples use accepted app screenshots or dated Gate A diagnostic sequences assessed against the final rule/event definitions. They are historical project snapshots (2026), not independently refreshed prices. Interpretations are educational, not forecasts or measured hit rates. Where a full final hover was not captured, the explanation below is a reconstruction rather than a quotation of app output.

### Example A: SPY Strong Buy While Price Continues Falling
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Full range calculation](#why-willr-can-rise-when-price-falls) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(20) — 11/20/26 · Strong Buy**

${\fcolorbox{#006400}{#006400}{\textcolor{#40E0D0}{\textsf{−96.56}}}}$

**Price change:** $715.87 → $689.81 (−3.6%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_a.png" alt="Example A. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example A. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| Primary Rule | Current below −90; 3 of 4 below −90. |
| Rolling high | $775.64 → $775.64 |
| Rolling low | $715.65 → $686.75 |
| Alignment | WILLR +3.08 pps; price fell. |

**Context Interpretation (educational reconstruction):** Relative positioning improved because the rolling low fell. Actual price declined substantially.

**Bottom-line (educational reconstruction):** Persistent extreme-low positioning plus bullish WILLR bias is not confirmation of recovery. A green background with turquoise text is not a stronger Buy vote.

:small[Related: [Full range calculation](#why-willr-can-rise-when-price-falls) · [D1 comparison](#willr-project-diagnostic-evidence-reference)]

### Example B: SPY Neutral with Bullish WILLR Bias
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(14) — 11/24/26 · Neutral**

${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#40E0D0}{\textsf{−59.57}}}}$

**Price change:** $722.29 → $718.78 (−0.5%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_b.png" alt="Example B. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example B. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| Rolling high | $775.64 → $765.97 |
| Rolling low | $686.75 → $686.75 |
| Alignment | WILLR +0.45 pps; price fell. |

**Context Interpretation (educational reconstruction):** The upper boundary fell, improving relative range position even as price declined. Neither primary extreme qualifies.

**Bottom-line (educational reconstruction):** Neutral can contain a meaningful relative-versus-actual price disagreement. No formal divergence or confirmed recovery is established.

:small[Related: [Alignment worked examples](#pricewillr-alignment-worked-examples) · [D1 comparison](#willr-project-diagnostic-evidence-reference)]

### Example C: AAPL Neutral with Bearish WILLR Bias
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Most important patterns](#willr-at-a-glance-combinations)])

**AAPL WILLR(14) — 11/23/26 · Neutral**

${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#A000A0}{\textsf{−51.56}}}}$

**Price change:** $342.56 → $349.08 (+1.9%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_c.png" alt="Example C. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example C. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| Rolling high | $360.83 → $360.83 |
| Rolling low | $325.08 → $338.04 |
| Alignment | WILLR −0.46 pps; price rose. |

**Context Interpretation (educational reconstruction):** The rolling low rose by about $12.96, more than the $6.52 price gain. The close moved down within its new range.

**Bottom-line (educational reconstruction):** The magenta annotation qualifies the price story without converting Neutral into Sell; one-session disagreement is not formal divergence.

:small[Related: [Why WILLR can fall when price rises](#why-willr-can-fall-when-price-rises) · [D1 comparison](#willr-project-diagnostic-evidence-reference)]

### Example D: SPY Bullish Midpoint Crossing
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Midpoint examples](#midpoint-crossing-worked-examples) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(5) — 11/23/26 · Neutral**

${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−33.13}}}}$

**Price change:** $689.81 → $722.29 (+4.7%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_d.png" alt="Example D. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example D. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| 11/20 | Earlier oversold, −95.15. |
| 11/23 | Strict move above −50, +62.02 pps. |
| Momentum Failure | Not required for the midpoint event. |

**Context Interpretation (educational reconstruction):** The previous session was oversold; the current reading moves to the upper half of its range. Actual price rose.

**Bottom-line (educational reconstruction):** A qualified midpoint transition can be meaningful without a completed retest pattern or a primary Buy score.

:small[Related: [Midpoint worked examples](#midpoint-crossing-worked-examples) · [Fresh/repeated context](#willr-midpoint-crossing-contexts)]

### Example E: AAPL Confirmed Bullish Momentum Failure Without Midpoint Crossing
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Pattern mechanics](#momentum-failure-without-a-midpoint-crossing) | [Most important patterns](#willr-at-a-glance-combinations)])

**AAPL WILLR(5) — 10/2/26 · Neutral**

${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−54.13}}\textcolor{#0000FF}{\textsf{ ◆}}}}$

**Price change:** $330.32 → $333.69 (+1.0%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_e.png" alt="Example E. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example E. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| 9/29 | Originating oversold −95.10. |
| 9/30 | Exit / reaction high −69.77. |
| 10/1 | Failed retest −73.75, above −80. |
| 10/2 | Confirmed: +15.64 pps beyond reaction. |

**Context Interpretation (educational reconstruction):** The failed retest and strict break complete the bullish geometry. The close remains in the lower half of its range.

**Bottom-line (educational reconstruction):** A confirmed bullish Momentum Failure can occur without a same-date triangle; the primary Signal remains Neutral.

:small[Related: [Momentum Failure without midpoint crossing](#momentum-failure-without-a-midpoint-crossing) · [D2 evidence](#willr-project-diagnostic-evidence-reference)]

### Example F: SPY Simultaneous Bullish Events
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Complete worked hover](#complete-worked-willr-hover-example) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(14) — 11/11/26 · Neutral**

${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▲ }}\textcolor{#111111}{\textsf{−36.87}}\textcolor{#0000FF}{\textsf{ ◆}}}}$

**Price change:** $749.92 → $759.81 (+1.3%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_f.png" alt="Example F. Accepted screenshot and diagnostic reconstruction." width="500">
    <p><em>Example F. Accepted screenshot and diagnostic reconstruction.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| 11/6 | Originating oversold −93.99. |
| 11/9 | Exit / reaction high −53.46. |
| 11/10 | Failed retest −59.91, held above −80. |
| 11/11 | Reaction exceeded +16.59 pps; crossed −50. |

**Context Interpretation (actual hover):** WILLR crossed above midpoint following earlier oversold reading. Failed oversold retest followed by break above prior reaction high. WILLR & price both rising (price +1.3%).

**Bottom-line (actual hover):** Neutral, with bullish Midpoint Crossing & confirmed bullish Momentum Failure. Price movement supports the observed recovery; not proof of reversal.

:small[Related: [Complete actual hover](#complete-worked-willr-hover-example) · [Bullish Momentum Failure worked example](#bullish-momentum-failure-worked-example)]

### Example G: Developing Momentum Failure
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Developing versus confirmed](#developing-versus-confirmed-momentum-failure) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(5) — 7/24/26 · Neutral**

${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#111111}{\textsf{−74.88}}}}$

**Price change:** $738.18 → $738.93 (+0.1%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_g.png" alt="Example G. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example G. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| 7/20 | Originating oversold −91.27. |
| 7/21 | Reaction high −49.39. |
| 7/23 | Retest −79.95 remains above −80. |
| 7/24 | First turn up; reaction NOT exceeded. |

**Context Interpretation (educational reconstruction):** The pullback did not reproduce oversold and the oscillator has turned upward. The reaction high remains above the current reading.

**Bottom-line (educational reconstruction):** Developing bullish Momentum Failure, hover-only; no diamond or new midpoint crossing today. The earlier midpoint transition is not confirmation of this retest.

:small[Related: [Developing versus confirmed](#developing-versus-confirmed-momentum-failure) · [D2 evidence](#willr-project-diagnostic-evidence-reference)]

### Example H: Extreme-zone Entry Persistence and Exit
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Zone mechanics](#extreme-zone-entry-persistence-and-exit) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(5) — 11/3–11/5/26 · Strong Buy**

${\fcolorbox{#006400}{#006400}{\textcolor{#FFFFFF}{\textsf{−99.32}}}}$

**Price change:** $766.81 → $733.00 (−4.4%) on 11/5.

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_h.png" alt="Example H. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot. Only score/value and zone chronology shown; other marks not inferred." width="500">
    <p><em>Example H. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot. Only score/value and zone chronology shown; other marks not inferred.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| 11/3 | Oversold −82.65. |
| 11/4 | Exit at −34.93. |
| 11/5 | Re-entry after 1 session outside. |
| Rule | Strong Buy at ≤ −97 for WILLR(5). |

**Context Interpretation (educational reconstruction):** The brief move out of oversold did not hold. A fresh return to the zone differs from uninterrupted persistence.

**Bottom-line (educational reconstruction):** Extreme-zone recurrence is not a confirmed price turn. Compare with illustrative −88 → −94 → −86, three consecutive oversold sessions.

:small[Related: [Extreme-zone worked examples](#extreme-zone-worked-examples) · [D2 evidence](#willr-project-diagnostic-evidence-reference)]

### Example I: SPY Bearish Structural Development
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Bearish worked example](#bearish-momentum-failure-worked-example) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(14) — 8/20/26 · Neutral**

${\fcolorbox{#D3D3D3}{#D3D3D3}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−54.86}}\textcolor{#A00000}{\textsf{ ◆}}}}$

**Price change:** $769.06 → $762.60 (−0.8%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_i.png" alt="Example I. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example I. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| 8/17 | Originating overbought −13.33. |
| 8/18 | Exit / reaction low −26.62. |
| 8/19 | Failed rebound −24.73, below −20. |
| 8/20 | Reaction broken −28.24 pps; crossed −50. |

**Context Interpretation (educational reconstruction):** The rebound failed to regain overbought territory and WILLR then broke its reaction low and crossed the midpoint. Price fell.

**Bottom-line (educational reconstruction):** Neutral with two compatible bearish oscillator developments and same-day price deterioration; not a guaranteed decline.

:small[Related: [Bearish Momentum Failure worked example](#bearish-momentum-failure-worked-example) · [D2 evidence](#willr-project-diagnostic-evidence-reference)]

### Example J: SPY Buy with Bearish Midpoint Crossing
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples) | [Most important patterns](#willr-at-a-glance-combinations)])

**SPY WILLR(14) — 11/5/26 · Buy**

${\fcolorbox{#90EE90}{#90EE90}{\textcolor{#000000}{\textsf{▼ }}\textcolor{#111111}{\textsf{−99.32}}}}$

**Price change:** $766.81 → $733.00 (−4.4%).

<div style="text-align: center;">
    <img src="app/static/indicators/WILLR/worked_example_j.png" alt="Example J. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot." width="500">
    <p><em>Example J. Selected project diagnostic evidence; reconstructed cell, not a full app screenshot.</em></p>
</div>

| Evidence / date | What happened |
| --- | --- |
| 10/13 | Earlier overbought −15.81 (within 20). |
| Intervening | Oversold readings occurred after origin. |
| 11/5 | Strict crossing below −50; Buy score +1. |

**Context Interpretation (educational reconstruction):** The recent overbought origin permits a bearish midpoint event, but intervening oversold history means this is not a fresh transition from overbought. The classifier assigns Buy on the current low reading.

**Bottom-line (educational reconstruction):** The contrarian extreme and adverse oscillator development coexist. The Buy background does not imply recovery.

:small[Related: [Crossing contexts](#willr-midpoint-crossing-contexts) · [D2 evidence](#willr-project-diagnostic-evidence-reference)]

### Worked WILLR Example Summary What Each Adds
(:small[[Parent](#practical-willr-reading-workflow-and-worked-examples)])

| Observation | Key lesson |
|---|---|
| [A — SPY Strong Buy](#example-a-spy-strong-buy-while-price-continues-falling) | Improved relative position can accompany severe actual price deterioration. |
| [B — SPY Neutral](#example-b-spy-neutral-with-bullish-willr-bias) | A lower rolling high can improve WILLR even with falling price. |
| [C — AAPL Neutral](#example-c-aapl-neutral-with-bearish-willr-bias) | A rising rolling low can make WILLR fall even with rising price. |
| [D — SPY midpoint](#example-d-spy-bullish-midpoint-crossing) | A crossing alone can be valuable without a retest pattern. |
| [E — AAPL structural break](#example-e-aapl-confirmed-bullish-momentum-failure-without-midpoint-crossing) | A confirmed pattern need not cross the midpoint. |
| [F — SPY simultaneous](#example-f-spy-simultaneous-bullish-events) | Two dated events and price agreement can coexist with Neutral. |
| [G — SPY developing](#example-g-developing-momentum-failure) | A failed retest and first turn are not confirmation. |
| [H — SPY zone recurrence](#example-h-extreme-zone-entry-persistence-and-exit) | A new oversold condition after exit differs from sustained pressure. |
| [I — SPY bearish structure](#example-i-spy-bearish-structural-development) | A completed bearish oscillator pattern is not automatically Sell. |
| [J — SPY mixed](#example-j-spy-buy-with-bearish-midpoint-crossing) | A Buy and bearish crossing may coexist; earlier opposite extreme matters. |

---

## WILLR Value-added Use Complementary Indicators and Safeguards
:small[[Back to top](#summary-willr-signals) | Related: [Understanding Williams %R](#understanding-williams-r)]

### What Williams %R Does Well
(:small[[Parent](#willr-value-added-use-complementary-indicators-and-safeguards)])

- **Range-position clarity:** shows the close's exact relative location in its own recent range.
- **Extreme detection:** identifies highly stretched low/high conditions.
- **Persistence context:** distinguishes newly extreme readings from repeated weakness for the 14/20 primary rules, and sustained conventional zones for all periods.
- **Different horizons:** short, balanced and wider range-position perspectives.
- **Structural evidence:** detects dated midpoint crossings and failed retests, separating developing and confirmed patterns.
- **Relative versus actual movement:** explains why an oscillator may improve while price deteriorates and vice versa.

### WILLR Use with
(:small[[Parent](#willr-value-added-use-complementary-indicators-and-safeguards)])

Williams %R is most informative alongside tools that answer **different** questions. These are cross-checks, not mandatory extra rules or additional classifier votes.

| Complementary tool | What it adds | Example of what to investigate |
|---|---|---|
| EMA or SMA | Broader price trend / relationship to moving average | Is the severe low a pullback within an uptrend or a prolonged downtrend? |
| [ADX](indicator:ADX) | Strength of directional trend | Can strong trend pressure explain why WILLR remains at an extreme? |
| MACD or ROC | Other measures of actual price momentum | Does wider price momentum agree with apparent range-position improvement? |
| RSI or STOCH | Bounded momentum or range-position comparison | Is the same stretch visible through a different calculation? STOCH's range position overlaps substantially with WILLR. |
| [MFI](indicator:MFI), CMF, OBV or Volume | Participation / modeled money-flow context | Is the latest movement supported or contradicted by other participation evidence? |
| Bollinger Bands | Price stretch relative to volatility | Is the price unusually far from its central volatility reference? |
| Support and resistance / price structure | Actual price levels and swing behavior | Does the oscillator's break correspond to any observed price-level change? |

Hover over the marked ADX and MFI references for contextual explanations. These previews do not open another indicator guide. For other indicators, use the existing indicator guides in the app.

### Comparing WILLR with Other Oscillators
(:small[[Parent](#willr-value-added-use-complementary-indicators-and-safeguards)])

| Indicator | Main question |
|---|---|
| WILLR | Where is today's close within its recent rolling high-low range? |
| RSI | How does the magnitude of recent price gains compare with losses? |
| Stochastic | Where is price relative to the range, and how do its smoothed outputs behave? |
| ROC | How much has price changed over the lookback? |
| MFI | What is the modeled balance of volume-weighted positive/negative typical-price movement? |

Do not treat overlapping calculations as independent confirmations. The three WILLR settings are also overlapping views of the same underlying data.

### Project Thresholds versus Conventional Williams %R
(:small[[Parent](#willr-value-added-use-complementary-indicators-and-safeguards)])

Conventional references include −80/−20 overbought/oversold and −50. The project uses **strict** secondary extremes; its narrower primary classification depends on the selected period. Qualified midpoint crossings require an earlier same-side extreme in the preceding 20 sessions, and Momentum Failure uses explicit dated reaction and retest geometry. These project-specific qualifications do not represent a universal industry implementation. See [zone comparison](#conventional-zones-versus-project-signal-thresholds).

### WILLR Sources Windows and Data Freshness
(:small[[Parent](#willr-value-added-use-complementary-indicators-and-safeguards)])

- Price/High/Low use the production column convention and its available history; the adjustment basis is not guaranteed uniform.
- Range lookbacks are 5/14/20 observations. Primary count helpers use observed-row history and include the current row.
- Secondary evidence is prepared before display-window slicing. Midpoint uses 20 preceding verified expected sessions. Momentum Failure has a 20-session episode horizon. Zone duration is not capped at 20.
- Live and cached views may be based on different data versions. Reconcile source values before attributing differences to the indicator.
- Diagrams are static instructional examples. Their plotted numbers do not change when the user selects another ticker or date.

### WILLR Limitations
(:small[[Parent](#willr-value-added-use-complementary-indicators-and-safeguards)])

An extreme is not a reversal. WILLR can remain at the high or low end during a strong directional move. The indicator does not measure trend strength independently. Moving boundaries can alter the oscillator without corresponding price moves; shorter settings are more reactive. All new event tests require verified inputs; invalid values and missing history limit what can be established. The implementation identifies conditions and chronological developments, not predicted returns. Formal pivot divergence, additional smoothing, rarity percentiles, relative volume analytics and cross-indicator confirmation are not part of this WILLR release.

### What WILLR Can and Cannot Establish
(:small[[Parent](#willr-value-added-use-complementary-indicators-and-safeguards)])

| Evidence can establish | It cannot alone establish |
|---|---|
| Relative range position of Close | Valuation, trend strength or a fixed dollar-price direction |
| Exact primary Signal qualification | Trade instruction or confirmed reversal |
| Qualified −50 crossing after recent extreme | Breakout of a fixed price level |
| Developing or confirmed oscillator pattern | Stock-price breakout or guaranteed continuation |
| One-session relative/actual disagreement | Formal swing divergence |
| Chronology of conventional extreme | When a durable price top or bottom occurs |
| Verified reconstruction from input HLC | Uniform corporate-action adjustment provenance |

**Final reading principle:** Read the primary Rule, examine new dated evidence, and reconcile actual price and rolling-range context with Context Interpretation and Bottom-line. A five-state rule is not finished if a human cannot reconstruct why an observation landed in each state. The same expectation applies to secondary events: the user should be able to reconstruct what qualified from the displayed values, dates and definitions.

---

## WILLR References and Further Reading
:small[[Back to top](#summary-willr-signals)])

Practitioner reference material reviewed during the project's discovery (conventional terminology, not evidence of predictive efficacy):

- [StockCharts ChartSchool — Williams %R](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/williams-r) — conventional levels, momentum failure and midpoint concepts.
- [Fidelity — Williams %R](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/williams-r) — overview and overbought/oversold interpretation.
- [TradingView — Williams %R](https://www.tradingview.com/support/solutions/43000501985-williams-r-r/) — formula and conventional interpretation.

The strict crossing and episode qualifications, five-state thresholds, displayed visual channels and explanatory text in this guide are the project's accepted implementation, not direct reproductions of practitioner rules. Worked examples are from the project diagnostic snapshot through 11/25/26 and accepted app screenshots; illustrative figures are explicitly marked. No forecast, hit-rate improvement or new threshold calibration was established by this work.

### WILLR Research Basis and Evidence Limits
(:small[[Parent](#willr-references-and-further-reading) | [Most important patterns](#willr-at-a-glance-combinations)])

The specific priorities in this guide distinguish **information value** (what the combination establishes about today's condition and development) from **predictive efficacy** (whether a future return is more likely or larger). The former can be grounded in the formula, accepted event semantics and the dated observations. The latter has not been established for these exact project combinations.

| Evidence | Relevance to the pattern reference |
|---|---|
| [StockCharts ChartSchool — Williams %R](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/williams-r) | Discusses midpoint turns after extremes, unsuccessful extreme retests, and long-term trend context. Its example screens use a 200-day average to distinguish recovery in an uptrend from a downturn in a downtrend. This supports inspecting P01–P06, not a claim about their returns. |
| [Fidelity Learning Center — Williams %R](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/williams-r) | Describes the midpoint as the upper/lower-half transition, and a failed return to an extreme as a possible momentum change. Persistent extremes and confirmation by additional indicators matter. |
| [TradingView — Williams %R](https://www.tradingview.com/support/solutions/43000501985-williams-r-r/) | Emphasizes that extremes can accompany trend continuation and that a failed retest can signal momentum change. The project's explicit strict reaction break is an additional, project-specific completion requirement. |
| [Algorithm-Based Low-Frequency Trading Using a Stochastic Oscillator, Williams%R, and Trading Volume for the S&P 500 (2024)](https://www.mdpi.com/1911-8074/17/11/501) | Studies a different SPY strategy (2010–2023), with stochastic and %R levels and volume/leverage conditions. Its reported performance cannot be transferred to our midpoint, failure, alignment or five-state combinations. |
| [Park & Irwin (2007), What Do We Know About the Profitability of Technical Analysis?](https://doi.org/10.1111/j.1467-6419.2007.00519.x) | Finds mixed empirical results and methodological limitations, including data snooping, selection and cost estimation. |
| [Rink (2023), The predictive ability of technical trading rules](https://doi.org/10.1007/s11408-023-00433-2) | Examines 6,406 rules across 41 developed/emerging equity indices; reported performance deteriorated out of sample and was cost-sensitive. The study does not test the project's exact combinations. |

**Practical conclusion:** Extreme → exit → reaction/retest → strict break, and extreme → qualified midpoint transition, deserve attention as observable structural developments. Price agreement and independent broader trend context improve the interpretation, not an empirically established hit rate. Relative-price disagreement requires range arithmetic. None is a statistically proven strongest trade. The priority tiers are editorial investigation guidance. To rank future outcomes, a separate, prospectively specified production-path study would need event-date eligibility, forward 1/3/5/10/20-session returns, direction-adjusted outcomes, baseline comparisons, sufficient sample sizes, regime stratification, overlap handling, out-of-sample validation and transaction costs for any simulated trading strategy. No new outcome backtest is included here.

### WILLR Project Diagnostic Evidence Reference
(:small[[Parent](#willr-references-and-further-reading) | [Alignment examples](#pricewillr-alignment-worked-examples) | [Practical examples](#practical-willr-reading-workflow-and-worked-examples)])

D1 means the first Gate A diagnostic family: verification of production numeric values, classifier coverage and price/range comparisons. D2 means the second family: event counts, sequences and dated examples. These were developer verification outputs, not metrics the user can select in the app. The dated snapshots used here are from :gray-background[willr_gate_a_diagnostics_output.txt] (anchor 11/25/2026, 120 target sessions 6/8–11/25/2026). The specific headings are **D1 PRICE/WILLR DISAGREEMENT EXAMPLES**, **D1 STATE EXAMPLES**, and **D2 DATED EXAMPLES**. Subsequent Gate A follow-ups investigated price basis; these original SPY/AAPL comparisons retain their snapshot provenance. The full diagnostic log is not served as public static documentation.

Selected D1 comparisons (rounded from the original rows):

| Observation | Prior → current WILLR | Prior → current Close | Rolling High | Rolling Low | Score |
|---|---|---|---|---|---|
| [SPY WILLR(20), 11/20](#example-a-spy-strong-buy-while-price-continues-falling) | −99.6333 → −96.5575 | $715.87 → $689.81 | $775.64 → $775.64 | $715.65 → $686.75 | +2 |
| [SPY WILLR(14), 11/24](#example-b-spy-neutral-with-bullish-willr-bias) | −60.0180 → −59.5682 | $722.29 → $718.78 | $775.64 → $765.97 | $686.75 → $686.75 | 0 |
| [AAPL WILLR(14), 11/23](#example-c-aapl-neutral-with-bearish-willr-bias) | −51.1092 → −51.5648 | $342.56 → $349.08 | $360.83 → $360.83 | $325.083 → $338.043 | 0 |

The D2 sequence examples D–J in this guide are selected diagnostic reconstructions checked against the accepted definitions, except F, also directly captured in the accepted app screenshot. D2 used earlier diagnostic-only retest labels; the guide applies the final strict-break definition, not those old labels. Gate A checked mechanics and occurrence, not forward profitability. The source's available Close and range values are not independently refreshed or guaranteed to share a uniform historical adjustment basis. See [price basis and complete-window requirements](#willr-price-basis-and-complete-window-requirements).

---
## Williams R% (original notes)
:small[[Back to top](#summary-willr-signals)]

Williams %R is a range-position indicator.

**Purpose:** Identify overbought and oversold levels by measuring where the current close falls within the recent price range, similar to Stochastic but with inverted scale.
- Show where the latest closing price sits within the recent high-low range so that unusually high and unusually low range positions can be identified.

**Use when:** You want to know whether price is currently trading near the top or bottom of where it has traded recently.
- You want overbought/oversold signals with faster, more sensitive readings than traditional Stochastic.

**Market conditions:** The indicator works best in sideways or ranging markets. In strong trends, it can stay overbought or oversold for a long time, so use it with caution and confirmation
- **Optimal Conditions:** Effective in volatile markets where quick momentum shifts occur. Works well on shorter timeframes and for active trading strategies.

**Key Points:** Uses the same logic as Stochastic but inverted, ranging from 0 to -100.
- More sensitive to recent price action and often provides earlier signals.

**Calculation:** :blue-background[%R = [(Highest High - Current Close) ÷ (Highest High - Lowest Low)] × -100], typically over 14 periods.

**Limitations:** High sensitivity can lead to many false signals and whipsaws. Requires careful confirmation from other indicators.

**Signals & Interpretation:**
Momentum indicator scaled 0 to -100.

- **Overbought**:  '> -20'
	- Above -20 = overbought (near 0)
		-  price near highs, potential sell
- **Oversold**: '< -80'
	- Below -80 = oversold (near -100)
		- price near lows, potential buy
- **Potential 'Buy' signal**: Crossing above -80 from below
	- Often triggered when Williams %R crosses above -80 from below (indicating a shift from oversold to bullish momentum).
- **Potential 'Sell' signal**: Crossing below -20 from above
	- Often triggered when Williams %R crosses below -20 from above (indicating a shift from overbought to bearish momentum).
- Divergences with price suggest momentum shifts
- More sensitive than Stochastic to recent price changes


---
## TOC (WILLR)
:small[[Back to top](#summary-willr-signals)]

- [Summary WILLR Signals](#summary-willr-signals)
  - [Primary Signal Summary](#primary-signal-summary)
  - [Summary Important WILLR Patterns](#summary-important-willr-patterns)
  - [Heatmap Cell Annotation Legend](#heatmap-cell-annotation-legend)
  - [Secondary Metrics at a Glance](#secondary-metrics-at-a-glance)
  - [Six Step WILLR Reading Workflow](#six-step-willr-reading-workflow)
  - [Guide Map](#guide-map)
- [The WILLR Patterns You Should Recognize Immediately](#the-willr-patterns-you-should-recognize-immediately)
  - [WILLR Priority Summary What Deserves Attention First](#willr-priority-summary-what-deserves-attention-first)
  - [WILLR At a Glance Combinations](#willr-at-a-glance-combinations)
  - [How to Prioritize Important WILLR Patterns](#how-to-prioritize-important-willr-patterns)
  - [Questions Worth Asking After a WILLR Pattern Appears](#questions-worth-asking-after-a-willr-pattern-appears)
- [How to Read a WILLR Heatmap Cell](#how-to-read-a-willr-heatmap-cell)
  - [Read the WILLR Background Number and Symbols Separately](#read-the-willr-background-number-and-symbols-separately)
  - [Understanding Multiple Annotations on the Same WILLR Cell](#understanding-multiple-annotations-on-the-same-willr-cell)
  - [Examples That Prevent Common WILLR Misreadings](#examples-that-prevent-common-willr-misreadings)
  - [When a WILLR Cell Has No Visual Annotation](#when-a-willr-cell-has-no-visual-annotation)
- [Understanding the WILLR Hover](#understanding-the-willr-hover)
  - [WILLR Hover Field Map](#willr-hover-field-map)
  - [WILLR Daily Change Units and Trend](#willr-daily-change-units-and-trend)
  - [Reading Rule Context Interpretation and Bottom-line Together](#reading-rule-context-interpretation-and-bottom-line-together)
  - [Understanding Dates in the WILLR Hover](#understanding-dates-in-the-willr-hover)
  - [Reading Multiple WILLR Secondary Events Together](#reading-multiple-willr-secondary-events-together)
  - [Complete Worked WILLR Hover Example](#complete-worked-willr-hover-example)

### Secondary Metrics Reference

- [Secondary Metrics](#secondary-metrics)
  - [Midpoint Crossings: −50](#midpoint-crossings-50)
    - [Midpoint Crossings 101](#midpoint-crossings-101)
    - [What Crossing the Midpoint Actually Means](#what-crossing-the-midpoint-actually-means)
    - [Bullish Midpoint Crossing](#bullish-midpoint-crossing)
    - [Bearish Midpoint Crossing](#bearish-midpoint-crossing)
    - [WILLR Midpoint Crossing Contexts](#willr-midpoint-crossing-contexts)
    - [Exact Midpoint Qualification and the 20-Session Lookback](#exact-midpoint-qualification-and-the-20-session-lookback)
    - [Midpoint Crossing Worked Examples](#midpoint-crossing-worked-examples)
    - [How to Interpret Midpoint Crossings with the Signal](#how-to-interpret-midpoint-crossings-with-the-signal)
  - [Williams %R Momentum Failure](#williams-r-momentum-failure)
    - [Momentum Failure 101](#momentum-failure-101)
    - [Understanding Reaction Highs Reaction Lows and Retests](#understanding-reaction-highs-reaction-lows-and-retests)
    - [Bullish Momentum Failure](#bullish-momentum-failure)
    - [Bearish Momentum Failure](#bearish-momentum-failure)
    - [Developing versus Confirmed Momentum Failure](#developing-versus-confirmed-momentum-failure)
    - [The Stages of Momentum Failure](#the-stages-of-momentum-failure)
    - [Bullish Momentum Failure Worked Example](#bullish-momentum-failure-worked-example)
    - [Bearish Momentum Failure Worked Example](#bearish-momentum-failure-worked-example)
    - [Momentum Failure without a Midpoint Crossing](#momentum-failure-without-a-midpoint-crossing)
    - [Exact Momentum Failure Qualification Timing and Reset Conditions](#exact-momentum-failure-qualification-timing-and-reset-conditions)
    - [How to Interpret Momentum Failure with the Signal](#how-to-interpret-momentum-failure-with-the-signal)
  - [Price/WILLR Alignment and Moving-Range Context](#pricewillr-alignment-and-moving-range-context)
    - [Price/WILLR Alignment 101](#pricewillr-alignment-101)
    - [Understanding Bullish and Bearish WILLR Bias](#understanding-bullish-and-bearish-willr-bias)
    - [Why WILLR Can Rise When Price Falls](#why-willr-can-rise-when-price-falls)
    - [Why WILLR Can Fall When Price Rises](#why-willr-can-fall-when-price-rises)
    - [How Rolling Highs and Lows Change](#how-rolling-highs-and-lows-change)
    - [Understanding Rolling High and Low Dates](#understanding-rolling-high-and-low-dates)
    - [Price/WILLR Alignment Worked Examples](#pricewillr-alignment-worked-examples)
    - [One-Session Disagreement versus Formal Divergence](#one-session-disagreement-versus-formal-divergence)
    - [How to Interpret Alignment with the Signal](#how-to-interpret-alignment-with-the-signal)
  - [Extreme-zone Entry Persistence and Exit](#extreme-zone-entry-persistence-and-exit)
    - [Overbought and Oversold Levels 101](#overbought-and-oversold-levels-101)
    - [Conventional Zones versus Project Signal Thresholds](#conventional-zones-versus-project-signal-thresholds)
    - [Extreme Positioning Exhaustion versus Continuation](#extreme-positioning-exhaustion-versus-continuation)
    - [Entry Persistence Exit and Re-entry](#entry-persistence-exit-and-re-entry)
    - [Understanding Consecutive Session Duration](#understanding-consecutive-session-duration)
    - [Three Different Milestones of Recovery](#three-different-milestones-of-recovery)
    - [Extreme-zone Worked Examples](#extreme-zone-worked-examples)
    - [Exact Zone Boundaries and Re-entry Eligibility](#exact-zone-boundaries-and-re-entry-eligibility)
    - [How to Interpret Extreme Zones with the Signal](#how-to-interpret-extreme-zones-with-the-signal)
  - [WILLR Secondary Metric Eligibility and Missing History](#willr-secondary-metric-eligibility-and-missing-history)

### Indicator and Signal Mechanics

- [Understanding Williams %R](#understanding-williams-r)
  - [WILLR Brief Overview and the Simplest Mental Model](#willr-brief-overview-and-the-simplest-mental-model)
  - [Reading the WILLR Negative Scale](#reading-the-willr-negative-scale)
  - [WILLR Calculation with Real Units](#willr-calculation-with-real-units)
  - [Worked WILLR Range-Position Calculation](#worked-willr-range-position-calculation)
  - [Higher and Lower Can Sound Backward](#higher-and-lower-can-sound-backward)
  - [WILLR Industry-standard Baseline](#willr-industry-standard-baseline)
  - [WILLR Price Basis and Complete-Window Requirements](#willr-price-basis-and-complete-window-requirements)
  - [WILLR Value-added Use](#willr-value-added-use)
- [WILLR(14) Rule Translation](#willr14-rule-translation)
  - [WILLR Severity Persistence and Rollover](#willr-severity-persistence-and-rollover)
  - [Strong buy (WILLR)](#strong-buy-willr)
  - [Buy (WILLR)](#buy-willr)
  - [Neutral (WILLR)](#neutral-willr)
  - [Sell (WILLR)](#sell-willr)
  - [Strong sell (WILLR)](#strong-sell-willr)
  - [WILLR Exact Boundaries and Missing Values](#willr-exact-boundaries-and-missing-values)
- [Comparison of the Three Williams %R Settings](#comparison-of-the-three-williams-r-settings)
  - [WILLR Practical Selection Guide](#willr-practical-selection-guide)
  - [WILLR Thresholds Are Not Interchangeable](#willr-thresholds-are-not-interchangeable)
  - [WILLR(14) Rules interpretation](#willr14-rules-interpretation)
  - [WILLR(5) Rules interpretation](#willr5-rules-interpretation)
  - [WILLR(20) Rules interpretation](#willr20-rules-interpretation)
  - [Comparing Signals Across Multiple WILLR Settings](#comparing-signals-across-multiple-willr-settings)

### Interpretation and Reference

- [How to Interpret WILLR Patterns and Combinations](#how-to-interpret-willr-patterns-and-combinations)
  - [WILLR Categories for Interpreting Combinations](#willr-categories-for-interpreting-combinations)
  - [WILLR Visual Pattern Lookup](#willr-visual-pattern-lookup)
  - [Complete WILLR Signal and Secondary Event Combination Reference](#complete-willr-signal-and-secondary-event-combination-reference)
  - [Midpoint Crossing and Momentum Failure Agreement](#midpoint-crossing-and-momentum-failure-agreement)
  - [Price Confirmation and Oscillator Disagreement](#price-confirmation-and-oscillator-disagreement)
  - [Extreme Signal and Zone Development Combinations](#extreme-signal-and-zone-development-combinations)
  - [WILLR Combinations That Cannot Qualify](#willr-combinations-that-cannot-qualify)
  - [A Useful WILLR Order of Interpretation](#a-useful-willr-order-of-interpretation)
- [Practical WILLR Reading Workflow and Worked Examples](#practical-willr-reading-workflow-and-worked-examples)
  - [Example A: SPY Strong Buy While Price Continues Falling](#example-a-spy-strong-buy-while-price-continues-falling)
  - [Example B: SPY Neutral with Bullish WILLR Bias](#example-b-spy-neutral-with-bullish-willr-bias)
  - [Example C: AAPL Neutral with Bearish WILLR Bias](#example-c-aapl-neutral-with-bearish-willr-bias)
  - [Example D: SPY Bullish Midpoint Crossing](#example-d-spy-bullish-midpoint-crossing)
  - [Example E: AAPL Confirmed Bullish Momentum Failure Without Midpoint Crossing](#example-e-aapl-confirmed-bullish-momentum-failure-without-midpoint-crossing)
  - [Example F: SPY Simultaneous Bullish Events](#example-f-spy-simultaneous-bullish-events)
  - [Example G: Developing Momentum Failure](#example-g-developing-momentum-failure)
  - [Example H: Extreme-zone Entry Persistence and Exit](#example-h-extreme-zone-entry-persistence-and-exit)
  - [Example I: SPY Bearish Structural Development](#example-i-spy-bearish-structural-development)
  - [Example J: SPY Buy with Bearish Midpoint Crossing](#example-j-spy-buy-with-bearish-midpoint-crossing)
  - [Worked WILLR Example Summary What Each Adds](#worked-willr-example-summary-what-each-adds)
- [WILLR Value-added Use Complementary Indicators and Safeguards](#willr-value-added-use-complementary-indicators-and-safeguards)
  - [What Williams %R Does Well](#what-williams-r-does-well)
  - [WILLR Use with](#willr-use-with)
  - [Comparing WILLR with Other Oscillators](#comparing-willr-with-other-oscillators)
  - [Project Thresholds versus Conventional Williams %R](#project-thresholds-versus-conventional-williams-r)
  - [WILLR Sources Windows and Data Freshness](#willr-sources-windows-and-data-freshness)
  - [WILLR Limitations](#willr-limitations)
  - [What WILLR Can and Cannot Establish](#what-willr-can-and-cannot-establish)
- [WILLR References and Further Reading](#willr-references-and-further-reading)
- [Williams R% (original notes)](#williams-r-original-notes)