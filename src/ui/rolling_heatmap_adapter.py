# src/ui/rolling_heatmap_adapter.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
import textwrap

from src.ui.indicator_hover_explanations import (
    get_hma_rule_explanation,
    get_hma_context_interpretation,
    get_uo_rule_explanation,
    get_vwma_rule_explanation,
    get_vwma_volume_context_interpretation,
    get_bbp_rule_explanation,
    get_bbp_context_interpretation,
    get_bbp_exhaustion_hover_explanation,
    get_macd_rule_explanation,
    get_macd_context_interpretation,
    get_stoch_rule_explanation,
    get_stoch_context_interpretation,
    get_cci_rule_explanation,
    get_cci_context_interpretation,
    get_cmf_rule_explanation,
    get_cmf_context_interpretation,
    get_cmf_easing_marker,
    get_bollinger_pct_b_rule_explanation,
    get_bollinger_pct_b_bottom_line,
    get_adx_rule_explanation,
    get_adx_development_interpretation,
    get_adx_di_crossover,
    get_roc_rule_explanation,
    get_roc_hover_interpretation,
    get_willr_rule_explanation,
    get_willr_hover_interpretation,
    get_mfi_rule_explanation,
    get_mfi_hover_interpretation,
)

import numpy as np

import pandas as pd
import plotly.graph_objects as go
from datetime import datetime


# ----------------------------
# Public “payload” structure
# ----------------------------
@dataclass(frozen=True)
class PlotlyHeatmapInputs:
    """
    UI-ready inputs for a Plotly Heatmap.

    z: numeric matrix used for color mapping (we use score levels, not raw indicator values)
    text: strings displayed in each cell (raw indicator values formatted for humans)
    customdata: per-cell metadata used for hover and click interactions
    x: column labels (dates)
    y: row labels (indicator display names)
    row_keys: stable IDs for rows (used by dropdown/definition panel)
    """
    z: List[List[float]]
    text: List[List[str]]
    customdata: List[List[dict]]
    x: List[str]
    y: List[str]
    row_keys: List[str]


# ----------------------------
# Hover formatting helpers
# ----------------------------
def _wrap_hover_text(value: Any, *, width: int = 72) -> str:
    """
    Return text with explicit Plotly hover line breaks.

    Plotly hover labels do not reliably auto-wrap long strings. This helper
    keeps source content clean while rendering Notes / Definition / How to Read
    in narrower, readable hover blocks.
    """
    if value is None:
        return ""

    text = str(value).strip()
    if not text:
        return ""

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    wrapped_lines: List[str] = []

    for raw_line in text.split("\n"):
        line = raw_line.strip()

        if not line:
            wrapped_lines.append("")
            continue

        # Preserve caller-supplied Plotly/HTML line breaks where they already
        # exist, while still wrapping each segment.
        segments = line.split("<br>")
        wrapped_segments: List[str] = []

        for segment in segments:
            segment = segment.strip()
            if not segment:
                wrapped_segments.append("")
                continue

            wrapped = textwrap.wrap(
                segment,
                width=width,
                break_long_words=False,
                break_on_hyphens=False,
            )
            wrapped_segments.extend(wrapped or [segment])

        wrapped_lines.extend(wrapped_segments)

    return "<br>".join(wrapped_lines)


def _format_hover_block(label: str, value: Any, *, width: int = 72) -> str:
    """Return a labeled hover block with wrapped content."""
    wrapped = _wrap_hover_text(value, width=width)
    if not wrapped:
        return ""
    return f"<br><b>{label}:</b><br>{wrapped}<br>"


def _bold_hover_prefix(value: Any, label: str) -> str:
    """Bold one leading hover field label without changing the payload."""
    content = str(value or "")
    prefix = f"{label}:"
    if content.startswith(prefix):
        return f"<b>{prefix}</b>" + content[len(prefix):]
    return content


def _compact_hover_rule(value: Any) -> str:
    """Retain Rule text/wrapping; put the label and first word together."""
    content = str(value or "")
    return content.replace(
        "<br><b>Rule:</b><br>", "<b>Rule:</b> ", 1
    ).replace(
        "<br><b>Rule:</b> ", "<b>Rule:</b> ", 1
    ).replace(
        "<br><b>Rule (%B):</b><br>", "<b>Rule (%B):</b> ", 1
    )


# Fixed numeric alignment colors (all five Signal backgrounds). Shared by legend
# and overlays; marker contrast remains independently background-adjusted.
_WILLR_MAGENTA = "#A000A0"
_WILLR_TURQUOISE = "#40E0D0"


def build_willr_hover_presentation(*, indicator_key, date, value, score, active_rules, extras):
    """Format the Package 1 dated evidence, never calculate a new event or score."""
    if indicator_key not in {"WILLR_5", "WILLR_14", "WILLR_20"}:
        return {}
    period = int(indicator_key.split("_")[1])

    def num(x):
        if isinstance(x, (bool, np.bool_)):
            return None
        try:
            f = float(x)
            return f if np.isfinite(f) else None
        except (TypeError, ValueError, OverflowError):
            return None

    def wnum(x):
        f = num(x)
        return f if f is not None and -100 <= f <= 0 else None

    def day(x):
        if not isinstance(x, (str, datetime, pd.Timestamp)):
            return None
        try:
            d = pd.Timestamp(x)
            return d.date() if not pd.isna(d) else None
        except (TypeError, ValueError, OverflowError):
            return None

    def md(x):
        return f"{x.month}/{x.day}"

    def fmt(x):
        return f"{x:.2f}".replace("-", "−")

    def signed(x, n=2):
        return f"{x:+.{n}f}".replace("-", "−")

    def change(x, old, *, price=False, volume=False):
        d = x - old
        if volume:
            text = _roc_compact_volume(d, x, signed=True)
        elif price:
            text = ("+" if d >= 0 else "−") + f"${abs(d):.2f}"
        else:
            text = signed(d) + " pps"
        if old != 0:
            pct = 100 * (d / abs(old))
            if np.isfinite(pct):
                text += f" ({signed(pct, 1)}%)"
        return text

    def direction(x, old):
        return "Unavailable" if x is None or old is None else "Rising" if x > old else "Falling" if x < old else "Unchanged"

    def line(label, text):
        # Escape literal comparison symbols, not the line breaks we generate.
        from html import escape
        return f"<b>{label}:</b> " + _wrap_hover_text(escape(text, quote=False), width=88) + "<br>"

    w, now = wnum(value), day(date)
    e = extras.get("willr_evidence") if isinstance(extras, dict) else None
    if (not isinstance(e, dict) or e.get("schema_version") != 1 or e.get("period") != period
            or now is None or day(e.get("date")) != now or w is None or wnum(e.get("value")) != w):
        e = {}
    true_score = e.get("authoritative_score")
    verified_score = (num(true_score) in (-2, -1, 0, 1, 2) and num(true_score) == num(score))
    rule = get_willr_rule_explanation(period, true_score, active_rules, e) if verified_score else None
    prior_day = day(e.get("prior_date"))
    prev = wnum(e.get("prior_value")) if prior_day and prior_day < now else None
    price, pprior = num(e.get("price_current")), num(e.get("price_prior"))
    vol, vprior = num(e.get("volume_current")), num(e.get("volume_prior"))
    price = price if price is not None and price > 0 else None
    pprior = pprior if pprior is not None and pprior > 0 else None
    vol = vol if vol is not None and vol >= 0 else None
    vprior = vprior if vprior is not None and vprior >= 0 else None
    opening = ["<b>Value:</b> " + (fmt(w) if w is not None else "Unavailable")]
    changes = ["<b>Δ vs prior day:</b> " + (change(w, prev) if prev is not None else "N/A")]
    trends = ["<b>Trend:</b> " + direction(w, prev)]
    for label, x, old, is_price in (("Price", price, pprior, True), ("Vol", vol, vprior, False)):
        if x is not None:
            opening.append(f"<b>{label}:</b> " + (f"${x:.2f}" if is_price else _roc_compact_volume(x, x)))
            changes.append(f"<b>{label}:</b> " + (change(x, old, price=is_price, volume=not is_price) if old is not None else "N/A"))
            trends.append(f"<b>{label}:</b> " + direction(x, old))
    opening, delta, trend = [" | ".join(items) + "<br>" for items in (opening, changes, trends)]
    signal = score_to_label(true_score) if verified_score else "Unavailable"
    signal_line = line("Signal", signal)
    rule_line = line("Rule", rule or "Unavailable — active rule, authoritative score or qualification evidence not verified.")
    event_lines = []
    midpoint_context = ""
    momentum_direction = ""
    alignment_context = None
    zone_transitions = []
    zone_duration = None
    mid_dir = mf_dir = alignment_flag = ""
    momentum_status = ""
    # No directional narrative or annotation flags when authoritative semantics
    # or required range evidence cannot be verified.
    if rule and e.get("range_valid") is True:
        mid = e.get("midpoint")
        if isinstance(mid, dict) and e.get("midpoint_evaluable") is True and prev is not None:
            mdirection = mid.get("direction")
            origin = day(mid.get("origin_date")); ov = wnum(mid.get("origin_value")); age = num(mid.get("origin_age"))
            bullish = mdirection == "Bullish"
            if (mdirection in ("Bullish", "Bearish") and day(mid.get("event_date")) == now
                    and origin is not None and origin <= prior_day and ov is not None and age is not None
                    and age.is_integer() and 1 <= age <= 20 and mid.get("prior_value") == prev and mid.get("value") == w
                    and (prev <= -50 < w and ov < -80 if bullish else prev >= -50 > w and ov > -20)):
                mid_dir = mdirection
                side = "Oversold" if bullish else "Overbought"
                text = f"{mdirection} - crossed {'above' if bullish else 'below'} −50 (from {fmt(prev)} to {fmt(w)}). {side} on {md(origin)} ({fmt(ov)})."
                opposite = day(mid.get("opposite_extreme_date")); earlier = day(mid.get("prior_cross_date"))
                if mid.get("context") == "Intervening extreme" and opposite and origin < opposite < now:
                    text += f" Opposite extreme reached on {md(opposite)}; not a fresh transition."
                    midpoint_context = "Intervening extreme"
                elif mid.get("context") == "Repeated" and earlier and origin < earlier < now:
                    text += f" Repeated crossing (prior {md(earlier)})."
                    midpoint_context = "Repeated"
                else:
                    midpoint_context = "Fresh"
                event_lines.append(line("Midpoint Crossing", text))
        mf = e.get("momentum_failure")
        if isinstance(mf, dict):
            d = mf.get("direction"); status = mf.get("status"); bull = d == "Bullish"
            vals = [wnum(mf.get(f"{k}_value")) for k in ("origin", "exit", "reaction", "retest", "turn")]
            dates = [day(mf.get(f"{k}_date")) for k in ("origin", "exit", "reaction", "retest", "turn")]
            age = num(mf.get("origin_age")); boundary = -80 if bull else -20
            if (d in ("Bullish", "Bearish") and status in ("Developing", "Confirmed") and all(x is not None for x in vals + dates)
                    and dates[0] < dates[1] <= dates[2] < dates[3] < dates[4] <= now
                    and day(mf.get("event_date")) == now and mf.get("event_value") == w
                    and age is not None and age.is_integer() and 3 <= age <= 20 and mf.get("boundary") == boundary
                    and prev is not None and (w > prev if bull else w < prev)
                    and (not mid_dir or mid_dir == d)):
                o, exit_v, reaction, retest, turn = vals
                pattern = (o < -80 <= retest < reaction and exit_v >= -80 and turn > retest and w >= -80 if bull else
                           o > -20 >= retest > reaction and exit_v <= -20 and turn < retest and w <= -20)
                broken = w > reaction if bull else w < reaction
                breakout = num(mf.get("breakout_pps"))
                if pattern and ((status == "Confirmed" and broken and breakout is not None and np.isclose(breakout, w-reaction, rtol=1e-12, atol=1e-12)) or
                                (status == "Developing" and not broken and dates[4] == now and turn == w)):
                    zone = "oversold" if bull else "overbought"
                    reference = "high" if bull else "low"
                    text = f"{status} {d.lower()} - {zone.capitalize()} on {md(dates[0])} ({fmt(o)}). {md(dates[3])} {'pullback' if bull else 'rebound'} ({fmt(retest)}) held {'above' if retest > boundary and bull else 'below' if retest < boundary and not bull else 'at'} {boundary}. "
                    if status == "Confirmed":
                        text += f"Today's reading broke {'above' if bull else 'below'} {md(dates[2])} reaction {reference} ({fmt(reaction)}) by {abs(breakout):.2f} pps."
                        if abs(breakout) < .005:
                            text += " Strict break at full precision."
                        mf_dir = d
                    else:
                        text += f"Reaction {reference} ({fmt(reaction)}, {md(dates[2])}) not yet broken."
                    momentum_status = status
                    momentum_direction = d
                    event_lines.append(line("Momentum Failure", text))
        alignment = e.get("alignment")
        wd, pdirection = direction(w, prev), direction(price, pprior)
        relation = ("Opposing" if {wd, pdirection} == {"Rising", "Falling"} else "Aligned" if wd == pdirection and wd != "Unchanged" else "Unchanged" if wd == pdirection else "One unchanged")
        if (isinstance(alignment, dict) and e.get("prior_range_valid") is True and "Unavailable" not in (wd, pdirection)
                and alignment == {"relation": relation, "willr_direction": wd, "price_direction": pdirection}):
            if relation in ("Opposing", "One unchanged"):
                alignment_label = relation
                if relation == "Opposing":
                    alignment_label = (
                        "Bearish WILLR bias"
                        if pdirection == "Rising"
                        else "Bullish WILLR bias"
                    )
                event_lines.append(line("Price/WILLR Alignment", f"{alignment_label} - Price {pdirection.lower()} / WILLR {wd.lower()}."))
                if relation == "Opposing":
                    alignment_flag = "Magenta" if pdirection == "Rising" else "Turquoise"
                boundaries = []
                for name in ("high", "low"):
                    a, b = num(e.get("range_"+name)), num(e.get("prior_range_"+name))
                    if a is not None and b is not None:
                        a_date = day(e.get("range_" + name + "_date"))
                        b_date = day(e.get("prior_range_" + name + "_date"))
                        # Old cached payloads may not yet contain these dates.
                        # Fall back to the verified price, never the cell date.
                        a_label = f"{md(a_date)}: ${a:.2f}" if a_date and a_date <= now else f"${a:.2f}"
                        b_label = f"{md(b_date)}: ${b:.2f}" if b_date and prior_day and b_date <= prior_day else f"${b:.2f}"
                        if a != b:
                            detail = f"{direction(a,b).lower()} ({b_label} → {a_label})"
                        elif a_date and b_date and a_date != b_date and a_date <= now and prior_day and b_date <= prior_day:
                            detail = f"unchanged ({b_label} → {a_label})"
                        else:
                            detail = f"unchanged ({a_label})"
                        boundaries.append(f"rolling {name} " + detail)
                alignment_context = (relation, wd, pdirection, boundaries, None)
            elif relation == "Aligned":
                price_pct = 100 * ((price - pprior) / pprior)
                alignment_context = (relation, wd, pdirection, [], price_pct)
        zone = e.get("extreme_zone")
        if isinstance(zone, dict):
            zone_now = "Oversold" if w < -80 else "Overbought" if w > -20 else None
            zlines = []
            if zone.get("zone") == zone_now:
                duration = num(zone.get("duration"))
                for transition in zone.get("transitions", []) if isinstance(zone.get("transitions"), list) else []:
                    if not isinstance(transition, dict):
                        continue
                    kind, side = transition.get("kind"), transition.get("zone")
                    if side not in ("Oversold", "Overbought") or prev is None:
                        continue
                    old_side = "Oversold" if prev < -80 else "Overbought" if prev > -20 else None
                    if kind == "Exit" and old_side == side and side != zone_now:
                        count = num(transition.get("duration"))
                        if count is not None and count >= 1 and count.is_integer():
                            zlines.append(f"Exited {side.lower()} zone after {'at least ' if transition.get('at_least') is True else ''}{int(count)} sessions.")
                            zone_transitions.append((side, "exit"))
                    elif kind in ("Entry", "Reentry") and zone_now == side and old_side != side:
                        outside = num(transition.get("sessions_outside"))
                        if kind == "Reentry" and outside is not None and outside.is_integer() and 1 <= outside < 20:
                            zlines.append(f"Re-entered {side.lower()} zone after {int(outside)} sessions outside it.")
                            zone_transitions.append((side, "re-entry"))
                        elif kind == "Entry":
                            zlines.append(f"Entered {side.lower()} zone today.")
                            zone_transitions.append((side, "entry"))
                if zone_now and duration is not None and duration.is_integer() and duration >= 1:
                    if duration > 1 or not zlines or zone.get("at_least") is True:
                        zlines.append(f"{zone_now} for {'at least ' if zone.get('at_least') is True else ''}{int(duration)} consecutive sessions." + (" Earlier duration unknown." if zone.get("at_least") is True else ""))
                    zone_duration = (zone_now, int(duration), zone.get("at_least") is True)
            if zlines:
                event_lines.append(line("Extreme-zone Context", " ".join(zlines)))
    context, bottom = get_willr_hover_interpretation(
        rule_verified=bool(rule), score_verified=verified_score, signal=signal,
        score=true_score, range_valid=e.get("range_valid") is True,
        midpoint_direction=mid_dir, midpoint_context=midpoint_context,
        momentum_direction=momentum_direction, momentum_status=momentum_status,
        alignment_context=alignment_context, zone_transitions=zone_transitions,
        zone_duration=zone_duration,
        midpoint_evaluable=bool(e.get("midpoint_evaluable")),
        midpoint_reported=isinstance(e.get("midpoint"), dict),
        momentum_reported=isinstance(e.get("momentum_failure"), dict),
        momentum_history_complete=bool(e.get("momentum_history_complete")),
        willr_direction=direction(w, prev), price_direction=direction(price, pprior),
        rounded_zero_change=(bool(rule) and prev is not None and w != prev and round(w-prev, 2) == 0),
    )
    post = "".join(event_lines) + "<br>" + line("Context Interpretation", context) + line("Bottom-line", bottom)
    notes = {
        5: "≤ −97: Strong Buy; −97 < WILLR ≤ −95: Buy; ≥ −5: Sell; ≥ −5 w/ rollover: Strong Sell.",
        14: "Strong Buy: current below −90 & 3 of last 4 below −90; Buy: below −97 or 2 consecutive below −90 before Strong Buy persistence qualifies; ≥ −7: Sell; ≥ −5 w/ rollover: Strong Sell.",
        20: "Strong Buy: below −99.9 or current below −90 & 3 of last 4 below −90; Buy: below −85 & 2 consecutive below −85, excluding Strong Buy; ≥ −10: Sell; ≥ −5 w/ rollover: Strong Sell.",
    }
    notes_block = "<br>" + line("Notes", f"WILLR({period}): " + notes[period]) if rule else ""
    definition = line("Definition", "A momentum oscillator that shows where the close sits w/n the recent high-low range (0 to −100, overbought → oversold).")
    # Trusted static markup: keep color names as a fallback if the browser
    # strips inline styling. Do not pass HTML through the text wrapper.
    legend = (
        f'<b>How to Read:</b> <span style="color:{_WILLR_MAGENTA}">Magenta</span> value: price ↑/WILLR ↓; '
        f'<span style="color:{_WILLR_TURQUOISE}">Turquoise</span> value: price ↓/WILLR ↑.<br>'
        '▲/▼: bullish/bearish Midpoint Crossing.<br>'
        '<span style="color:#0000FF">◆</span>/<span style="color:#A00000">◆</span> '
        'Blue/Red: confirmed bullish/bearish Momentum Failure.<br>'
    )
    chart = opening + delta + trend + signal_line + rule_line + post
    return {"willr_value_line": opening, "delta_line": delta, "trend_line": trend,
            "signal_line": signal_line, "rule_block": rule_line, "willr_post_rule_block": post,
            "notes_block": notes_block, "definition_block": definition, "how_to_read_block": legend,
            "willr_chart_hover_block": chart, "willr_heatmap_hover_block": chart+notes_block+definition+legend,
            "willr_visual_midpoint": mid_dir, "willr_visual_momentum_failure": mf_dir,
            "willr_visual_alignment": alignment_flag}


def prepare_willr_heatmap_hover(cell, *, opening_key):
    """Use the shared assembled block in mixed-row templates, without duplicates."""
    if cell.get("indicator_key") not in {"WILLR_5", "WILLR_14", "WILLR_20"}:
        cell["willr_heatmap_hover_block"] = ""
        return
    if not cell.get("willr_heatmap_hover_block"):
        cell.update(build_willr_hover_presentation(
            indicator_key=cell.get("indicator_key"), date=cell.get("date"),
            value=cell.get("raw_value"), score=cell.get("score"), active_rules={}, extras={},
        ))
    for field in tuple(cell):
        if field.endswith("_block") and field not in {"willr_heatmap_hover_block", "willr_chart_hover_block"}:
            cell[field] = ""
    for field in (opening_key, "delta_line", "trend_line", "alignment_line", "signal_line"):
        cell[field] = ""


def build_mfi_hover_presentation(
    *, indicator_key: str, date: Any, value: Any, score: Any,
    active_rules: Dict[str, str], extras: Dict[str, Any],
) -> Dict[str, str]:
    """Format validated, date-owned MFI facts; never infer an event or score."""
    if indicator_key not in ("MFI_10", "MFI_14", "MFI_30") or not isinstance(extras, dict):
        return {}
    period = int(indicator_key.split("_")[1])
    state = score_to_rule_key(score)
    if get_mfi_rule_explanation(period, state, score, active_rules, value) is None:
        return {}

    def number(raw: Any) -> Optional[float]:
        if isinstance(raw, bool):
            return None
        try:
            v = float(raw)
            return v if np.isfinite(v) else None
        except (TypeError, ValueError, OverflowError):
            return None

    def day(raw: Any) -> Optional[pd.Timestamp]:
        try:
            d = pd.Timestamp(raw)
            return d.normalize() if not pd.isna(d) else None
        except (TypeError, ValueError, OverflowError):
            return None

    def md(d: pd.Timestamp) -> str:
        return f"{d.month}/{d.day}"

    def signed(x: float, decimals: int = 2) -> str:
        return f"{x:+.{decimals}f}".replace("-", "−")

    current = number(value)
    date_now = day(date)
    if current is None or date_now is None:
        return {}
    previous = number(extras.get("mfi_prior_value"))
    price = number(extras.get("mfi_price_current"))
    old_price = number(extras.get("mfi_price_prior"))
    volume = number(extras.get("mfi_volume_current"))
    old_volume = number(extras.get("mfi_volume_prior"))
    if previous is not None and not 0 <= previous <= 100:
        previous = None
    if price is not None and price <= 0:
        price = None
    if old_price is not None and old_price <= 0:
        old_price = None
    if volume is not None and volume < 0:
        volume = None
    if old_volume is not None and old_volume < 0:
        old_volume = None

    opening = f"<b>Value:</b> {current:.2f}"
    if price is not None and price > 0:
        opening += f" | <b>Price:</b> ${price:.2f}"
    if volume is not None and volume >= 0:
        opening += f" | <b>Vol:</b> {_roc_compact_volume(volume, volume)}"
    opening += "<br>"

    if previous is None:
        mfi_change = "Unavailable"
    else:
        delta_mfi = current - previous
        relative_mfi = (
            f" ({signed(100.0 * delta_mfi / previous, 1)}%)"
            if previous > 0.0 else ""
        )
        mfi_change = f"{signed(delta_mfi, 1)}{relative_mfi}"

    changes = [f"<b>Δ vs prior day:</b> {mfi_change}"]
    trends = [f"<b>Trend:</b> {infer_trend(current, previous) if previous is not None else 'Unavailable'}"]
    if price is not None and old_price is not None and old_price > 0:
        changes.append(f"<b>Price:</b> {signed(price - old_price).replace('+', '+$', 1).replace('−', '−$', 1)} ({signed(100 * (price / old_price - 1), 1)}%)")
        trends.append(f"<b>Price:</b> {infer_trend(price, old_price)}")
    if volume is not None and old_volume is not None and old_volume >= 0:
        delta_vol = volume - old_volume
        percent = f" ({signed(100 * delta_vol / old_volume, 1)}%)" if old_volume > 0 else ""
        changes.append(f"<b>Vol:</b> {_roc_compact_volume(delta_vol, volume, signed=True)}{percent}")
        trends.append(f"<b>Vol:</b> {infer_trend(volume, old_volume)}")

    event_lines: List[str] = []
    div_directions: List[str] = []
    swing_directions: List[str] = []
    div_status = extras.get("mfi_divergence_evaluations")
    raw_divergences = extras.get("mfi_divergence_events")
    if not isinstance(raw_divergences, list):
        raw_divergences = []
    for event in raw_divergences:
        if not isinstance(event, dict):
            continue
        direction = event.get("direction")
        if direction not in ("Bullish", "Bearish") or not isinstance(div_status, dict) or div_status.get(direction) != direction:
            continue
        p0, p1 = number(event.get("prior_price")), number(event.get("current_price"))
        m0, m1 = number(event.get("prior_mfi_extreme")), number(event.get("current_mfi_extreme"))
        dp, dm = number(event.get("price_delta_pct")), number(event.get("mfi_delta_points"))
        old, new, confirmed = (day(event.get(k)) for k in (
            "prior_pivot_date", "current_pivot_date", "confirmation_date"))
        m_old, m_new = (day(event.get(k)) for k in (
            "prior_mfi_extreme_date", "current_mfi_extreme_date"))
        if None in (p0, p1, m0, m1, dp, dm, old, new, confirmed, m_old, m_new):
            continue
        if not (p0 > 0 and p1 > 0 and 0 <= m0 <= 100 and 0 <= m1 <= 100
                and old < new < confirmed == date_now
                and abs(100 * (p1 / p0 - 1) - dp) < 1e-6
                and abs((m1 - m0) - dm) < 1e-6):
            continue
        if not ((p1 < p0 and m1 > m0) if direction == "Bullish" else
                (p1 > p0 and m1 < m0)):
            continue
        label = "lows" if direction == "Bullish" else "highs"
        relative_mfi = (
            f"{signed(100.0 * dm / m0, 1)}%"
            if m0 > 0.0 else "N/A (prior MFI = 0)"
        )
        event_lines.extend((
            f"<b>Price–MFI Divergence:</b> {direction}; confirmed {md(confirmed)}",
            f"<b>Price {label}:</b> {md(old)} (${p0:.2f}) → {md(new)} (${p1:.2f}), {signed(dp, 1)}%",
            f"<b>Nearby MFI {label}:</b> {md(m_old)} ({m0:.2f}) → {md(m_new)} ({m1:.2f}), {signed(dm)} / {relative_mfi}",
        ))
        div_directions.append(direction)

    swing_status = extras.get("mfi_failure_swing_evaluation")
    raw_swings = extras.get("mfi_failure_swing_events")
    if not isinstance(raw_swings, list):
        raw_swings = []
    for event in raw_swings:
        if not isinstance(event, dict):
            continue
        direction = event.get("direction")
        if (direction not in ("Bullish", "Bearish")
                or not isinstance(swing_status, dict)
                or swing_status.get("status") != "Confirmed"
                or swing_status.get("direction") != direction):
            continue
        a, b, c, d = (number(event.get(k)) for k in (
            "extreme_mfi", "recovery_mfi", "retest_mfi", "completion_mfi"))
        ta, tb, tc, tt, td = (day(event.get(k)) for k in (
            "extreme_date", "recovery_date", "retest_date",
            "retest_turn_date", "confirmation_date"))
        if None in (a, b, c, d, ta, tb, tc, tt, td):
            continue
        if not (ta < tb < tc <= tt <= td == date_now
                and abs(d - current) < 1e-8
                and all(0 <= n <= 100 for n in (a, b, c, d))):
            continue
        if not ((a <= 20 < c < b < d) if direction == "Bullish" else
                (a >= 80 > c > b > d)):
            continue
        # B is the earlier recovery/rebound level; the date must accompany
        # its value so a reader can reconstruct the completed A/B/C/D pattern.
        breakout_delta = d - b
        breakout_unit = "pt" if abs(breakout_delta) <= 1.0 else "pts"
        if direction == "Bullish":
            breakout_text = (
                f"{signed(breakout_delta)} {breakout_unit} above prior "
                f"MFI rebound high ({b:.2f}, {md(tb)})"
            )
        else:
            breakout_text = (
                f"{abs(breakout_delta):.2f} {breakout_unit} below prior "
                f"MFI recovery trough ({b:.2f}, {md(tb)})"
            )
        # A small crossing still confirms the pattern; this wording is
        # presentation-only and does not modify the detector threshold.
        if abs(breakout_delta) < 0.05:
            breakout_text += "; marginal"
        event_lines.extend((
            f"<b>Failure Swing:</b> {direction}; confirmed {md(td)} (20/80 model)",
            f"<b>A/B/C/D:</b> {a:.2f} ({md(ta)}) → {b:.2f} ({md(tb)}) → {c:.2f} ({md(tc)}) → {d:.2f} ({md(td)})",
            f"<b>Breakout:</b> {breakout_text}.",
        ))
        swing_directions.append(direction)

    standing_block = "<b>Historical MFI Standing:</b> Unavailable (252 valid sessions required)<br>"
    percentile = number(extras.get("mfi_historical_percentile"))
    higher = number(extras.get("mfi_historical_higher_count"))
    if (percentile is not None and higher is not None and 0 <= percentile <= 100
            and 0 <= higher <= 251 and higher.is_integer()):
        standing_block = (
            f"<b>Historical MFI Standing:</b> {percentile:.1f}th percentile "
            f"({int(higher)}/252 observations were higher)<br>"
        )

    # Separate volume participation from the MFI oscillator's 252D standing.
    # 120-session rank uses the already-verified VWMA convention.
    volume_activity_block = "<b>Volume Activity:</b> Unavailable<br>"
    volume_ratio = number(extras.get("mfi_volume_ratio"))
    volume_rank = number(extras.get("mfi_volume_percentile_120"))
    if volume_ratio is not None and volume_ratio < 0:
        volume_ratio = None
    if volume_rank is not None and not 0 <= volume_rank <= 100:
        volume_rank = None
    if volume_ratio is not None or volume_rank is not None:
        activity = []
        if volume_ratio is not None:
            activity.append(f"{volume_ratio:.2f}× {period}D avg")
        if volume_rank is not None:
            rank_num = round(volume_rank)
            suffix = (
                "th" if rank_num % 100 in (11, 12, 13) else
                {1: "st", 2: "nd", 3: "rd"}.get(rank_num % 10, "th")
            )
            activity.append(f"{rank_num}{suffix} pct (120 sessions)")
        else:
            activity.append("120-session rank unavailable")
        volume_activity_block = (
            "<b>Volume Activity:</b> " + " | ".join(activity) + "<br>"
        )

    zone_transition = extras.get("mfi_zone_transition", "")
    if not isinstance(zone_transition, str):
        zone_transition = ""
    # Check supplied transition against the actual, full-history two-day values.
    known = []
    if previous is not None:
        if previous <= 25 < current:
            known.append("Exited Oversold")
        if previous >= 75 > current:
            known.append("Exited Overbought")
        if previous > 25 >= current:
            known.append("Entered Oversold")
        if previous < 75 <= current:
            known.append("Entered Overbought")
    if zone_transition != "; ".join(known):
        zone_transition = ""
    age = number(extras.get("mfi_extreme_duration"))
    if age is not None and (age < 1 or not age.is_integer() or not (current <= 25 or current >= 75)):
        age = None

    interpretation = get_mfi_hover_interpretation(
        period, state, score, active_rules, current,
        prior_mfi=previous, price_current=price, price_prior=old_price,
        volume_current=volume, volume_prior=old_volume,
        historical_percentile=percentile if higher is not None else None,
        volume_ratio=volume_ratio, volume_percentile_120=volume_rank,
        flow_direction=(
            extras.get("mfi_flow_direction")
            if extras.get("mfi_flow_direction") in ("Positive", "Negative", "None")
            else ""
        ),
        typical_price_current=number(extras.get("mfi_typical_price_current")),
        typical_price_prior=number(extras.get("mfi_typical_price_prior")),
        extreme_duration=age,
        extreme_duration_at_least=(extras.get("mfi_extreme_duration_at_least") is True),
        zone_transition=zone_transition,
        divergence_directions=tuple(div_directions),
        failure_swing_directions=tuple(swing_directions),
    )
    interpretation_block = ""
    if interpretation is not None:
        context, bottom = interpretation
        interpretation_block = (
            "<b>Context Interpretation:</b> " + _wrap_hover_text(context, width=88) + "<br>"
            "<b>Bottom-line:</b> " + _wrap_hover_text(bottom, width=88) + "<br>"
        )
    # Visual event flags come ONLY from the dated, numerically validated
    # records accepted above. Never re-detect or backpaint an event in Plotly.
    # If contradictory same-type events coexist, preserve the hover evidence
    # but omit an ambiguous single-color/single-arrow visual.
    visual_divergence = (
        div_directions[0] if len(set(div_directions)) == 1 else ""
    ) if div_directions else ""
    visual_failure_swing = (
        swing_directions[0] if len(set(swing_directions)) == 1 else ""
    ) if swing_directions else ""

    return {
        "mfi_visual_divergence": visual_divergence,
        "mfi_visual_failure_swing": visual_failure_swing,
        "mfi_value_line": opening,
        "delta_line": " | ".join(changes) + "<br>",
        "trend_line": " | ".join(trends) + "<br>",
        "mfi_event_block": "<br>".join(event_lines) + ("<br>" if event_lines else ""),
        "mfi_standing_block": standing_block,
        "mfi_volume_activity_block": volume_activity_block,
        "mfi_interpretation_block": interpretation_block,
    }

def format_stoch_hover_presentation(customdata: Dict[str, Any]) -> Dict[str, Any]:
    """Present STOCH openings consistently in RH, SCD Single and Multiple."""
    custom = dict(customdata)
    for field, label in (
        ("scd_value_line", "Value"),
        ("delta_line", "Δ vs prior day"),
        ("trend_line", "Trend"),
    ):
        custom[field] = _bold_hover_prefix(custom.get(field), label)
    custom["signal_line"] = str(custom.get("signal_line") or "").replace(
        "<br><b>Signal:</b>", "<b>Signal:</b>", 1
    )
    custom["rule_block"] = _compact_hover_rule(custom.get("rule_block"))
    return custom


def format_macd_hover_presentation(customdata: Dict[str, Any]) -> Dict[str, Any]:
    """Match the established SCD MACD layout without changing explanations."""
    custom = format_stoch_hover_presentation(customdata)
    numeric = str(custom.get("macd_context_block") or "")
    if numeric.startswith("<br>"):
        numeric = numeric[4:]
    # Preserve the MACD Line / Signal Line values and deltas verbatim.
    for label in ("MACD Line", "Signal Line"):
        numeric = numeric.replace(f"{label}:", f"<b>{label}:</b>")

    interpretation = str(custom.get("macd_interpretation_block") or "")
    heading = "<br><b>Context Interpretation</b><br>"
    if heading in interpretation:
        combined = interpretation.replace(heading, heading + numeric, 1)
        for label in (
            "MACD — Trend Backdrop",
            "Momentum — Current Development",
            "Bottom-line",
        ):
            combined = combined.replace(
                f"<br><br><b>{label}:</b>",
                f"<br><b>{label}:</b>", 1
            )
        # Rule already ends in <br>; do not create an empty row before
        # Context Interpretation in any consumer.
        custom["scd_macd_context_block"] = (
            combined[4:] if combined.startswith("<br>") else combined
        )
    else:
        # No fabricated interpretation when a semantic guard fails.
        custom["scd_macd_context_block"] = numeric
    return custom


def _format_cci_divergence_evidence(direction: str, evidence: dict) -> str:
    """Render transported five-bar pivot evidence without recomputing events."""
    if direction not in ("Bullish", "Bearish"):
        return str(direction)
    try:
        prior = pd.Timestamp(evidence["cci_divergence_prior_pivot_date"])
        current = pd.Timestamp(evidence["cci_divergence_current_pivot_date"])
        dates = f"{prior.month}/{prior.day}→{current.month}/{current.day}"
        p0 = float(evidence["cci_divergence_prior_price"])
        p1 = float(evidence["cci_divergence_current_price"])
        c0 = float(evidence["cci_divergence_prior_cci"])
        c1 = float(evidence["cci_divergence_current_cci"])
        import math
        if not all(math.isfinite(x) for x in (p0, p1, c0, c1)):
            return direction
        label = "lows" if direction == "Bullish" else "highs"
        return (
            f"{direction} ({dates}): Price {label}: "
            f"${p0:.2f}→${p1:.2f}|CCI: {c0:.2f} → {c1:.2f}"
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return direction


def _format_uo_hover_date(value: Any) -> str:
    """
    Format an upstream UO event/pivot date as M/D/YY for hover display.

    Date/event truth remains upstream-owned. This helper changes only
    presentation and falls back to the original value if parsing fails.
    """
    if value is None:
        return ""

    try:
        ts = pd.Timestamp(value)

        if pd.isna(ts):
            return ""

        return f"{ts.month}/{ts.day}/{str(ts.year)[-2:]}"
    except Exception:
        return str(value)


def build_vwma_hover_opening(
    vwma_customdata: Dict[str, Any],
    price_customdata: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """
    Build the shared three-line VWMA hover opening.

    This is presentation-only. It reads existing adapter-owned VWMA,
    Price, and Volume metadata and does not mutate either input mapping.
    """
    vwma = (
        vwma_customdata
        if isinstance(vwma_customdata, dict)
        else {}
    )
    price = (
        price_customdata
        if isinstance(price_customdata, dict)
        else {}
    )

    def _to_float_or_none(value: Any) -> Optional[float]:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None

        if pd.isna(numeric):
            return None

        return numeric

    def _format_compact_volume(
        value: Any,
        *,
        signed: bool = False,
    ) -> str:
        numeric = _to_float_or_none(value)
        if numeric is None:
            return ""

        sign = (
            "+"
            if signed and numeric > 0
            else ""
        )
        magnitude = abs(numeric)

        if magnitude >= 1_000_000_000:
            return (
                f"{sign}"
                f"{numeric / 1_000_000_000:.1f}B"
            )

        if magnitude >= 1_000_000:
            return (
                f"{sign}"
                f"{numeric / 1_000_000:.1f}M"
            )

        if magnitude >= 1_000:
            return (
                f"{sign}"
                f"{numeric / 1_000:.0f}K"
            )

        return (
            f"{sign}"
            f"{numeric:,.0f}"
        )

    def _trend_from_delta(value: Any) -> str:
        numeric = _to_float_or_none(value)
        if numeric is None:
            return ""

        if numeric > 0.0:
            return "Rising"

        if numeric < 0.0:
            return "Falling"

        return "Flat"

    # -------------------------------------------------
    # Value
    # -------------------------------------------------
    value_parts = []

    formatted_value = str(
        vwma.get("formatted_value", "")
        or ""
    ).strip()

    if formatted_value:
        value_parts.append(formatted_value)

    price_value = _to_float_or_none(
        price.get("raw_value")
    )

    price_value_text = ""

    if price_value is not None:
        price_value_text = f"{price_value:.2f}"
    else:
        price_value_text = str(
            price.get("formatted_value", "")
            or ""
        ).strip()

        if price_value_text.startswith("$"):
            price_value_text = (
                price_value_text[1:]
            )

        if price_value_text in {
            "",
            "-",
            "—",
        }:
            price_value_text = ""

    if price_value_text:
        value_parts.append(
            f"Price: {price_value_text}"
        )

    volume_value = _to_float_or_none(
        vwma.get("vwma_volume_value")
    )
    if volume_value is None:
        volume_value = _to_float_or_none(
            vwma.get("volume_value")
        )

    volume_value_text = (
        _format_compact_volume(volume_value)
    )

    if volume_value_text:
        value_parts.append(
            f"Vol: {volume_value_text}"
        )

    combined_value = (
        " | ".join(value_parts)
        if value_parts
        else formatted_value
    )

    # -------------------------------------------------
    # Delta
    # -------------------------------------------------
    delta_parts = []

    indicator_delta_line = str(
        vwma.get("delta_line", "")
        or ""
    ).removesuffix("<br>")

    if indicator_delta_line:
        delta_parts.append(
            indicator_delta_line
        )

    price_delta = _to_float_or_none(
        price.get("delta_abs")
    )
    price_delta_pct = _to_float_or_none(
        price.get("delta_pct")
    )

    price_delta_text = ""

    if price_delta is not None:
        price_delta_text = (
            f"{price_delta:+.2f}"
        )

        if price_delta_pct is not None:
            price_delta_text += (
                f" ({price_delta_pct:+.1f}%)"
            )
    else:
        price_delta_abs_fallback = str(
            price.get("delta_abs_fmt", "")
            or ""
        ).strip()
        price_delta_pct_fallback = str(
            price.get("delta_pct_suffix", "")
            or ""
        ).strip()

        if price_delta_abs_fallback:
            price_delta_text = (
                f"{price_delta_abs_fallback}"
                f"{price_delta_pct_fallback}"
            )

    if price_delta_text:
        delta_parts.append(
            f"$: {price_delta_text}"
        )

    volume_delta = _to_float_or_none(
        vwma.get("vwma_volume_delta")
    )
    if volume_delta is None:
        volume_delta = _to_float_or_none(
            vwma.get("volume_delta")
        )

    volume_delta_pct = _to_float_or_none(
        vwma.get("vwma_volume_delta_pct")
    )
    if volume_delta_pct is None:
        volume_delta_pct = _to_float_or_none(
            vwma.get("volume_delta_pct")
        )

    volume_delta_text = (
        _format_compact_volume(
            volume_delta,
            signed=True,
        )
    )

    if volume_delta_text:
        volume_delta_display = (
            f"Vol: {volume_delta_text}"
        )

        if volume_delta_pct is not None:
            volume_delta_display += (
                f" ({volume_delta_pct:+.1f}%)"
            )

        delta_parts.append(
            volume_delta_display
        )

    combined_delta_line = (
        " | ".join(delta_parts)
        + "<br>"
        if delta_parts
        else str(
            vwma.get("delta_line", "")
            or ""
        )
    )

    # -------------------------------------------------
    # Trend
    # -------------------------------------------------
    trend_parts = []

    indicator_trend = str(
        vwma.get("trend", "")
        or ""
    ).strip()

    if indicator_trend:
        trend_parts.append(
            f"Trend: {indicator_trend}"
        )
    else:
        existing_trend_line = str(
            vwma.get("trend_line", "")
            or ""
        ).removesuffix("<br>").strip()

        if existing_trend_line:
            trend_parts.append(
                existing_trend_line
            )

    price_trend = str(
        price.get("trend", "")
        or ""
    ).strip()

    if not price_trend:
        price_trend = _trend_from_delta(
            price_delta
        )

    if price_trend:
        trend_parts.append(
            f"Price: {price_trend}"
        )

    volume_trend = _trend_from_delta(
        volume_delta
    )

    if volume_trend:
        trend_parts.append(
            f"Vol: {volume_trend}"
        )

    combined_trend_line = (
        " | ".join(trend_parts)
        + "<br>"
        if trend_parts
        else str(
            vwma.get("trend_line", "")
            or ""
        )
    )

    return {
        "formatted_value": combined_value,
        "delta_line": combined_delta_line,
        "trend_line": combined_trend_line,
    }


# ----------------------------
# Row definitions (v1)
# ----------------------------
# indicator_key must match what your rolling payload contains.
# If a key is defined here but not present in rolling_payload, the UI will show blanks for that row (expected).
INDICATOR_DEFS: Dict[str, Dict[str, str]] = {
    # Moving averages
    "EMA_5": {
        "display_name": "EMA (5)",
        "definition": "Exponential Moving Average puts more weight on recent prices.",
        "how_to_read": "Very short-term trend reference; reacts quickly to price changes.",
    },
    "EMA_10": {
        "display_name": "EMA (10)",
        "definition": "Exponential Moving Average puts more weight on recent prices.",
        "how_to_read": "Short-term trend reference; faster than EMA(20).",
    },
    "EMA_13": {
        "display_name": "EMA (13)",
        "definition": "Exponential Moving Average puts more weight on recent prices.",
        "how_to_read": "Short-term trend reference; commonly paired with other MAs.",
    },
    "EMA_20": {
        "display_name": "EMA (20)",
        "definition": "Exponential Moving Average puts more weight on recent prices.",
        "how_to_read": "Often used to judge short-to-medium trend direction.",
    },
    "EMA_50": {
        "display_name": "EMA (50)",
        "definition": "Exponential Moving Average over a longer window than EMA(20).",
        "how_to_read": "Smoother than EMA(20); often used as a medium-term trend reference.",
    },
    "EMA_100": {
        "display_name": "EMA (100)",
        "definition": "Exponential Moving Average over a long window.",
        "how_to_read": "Longer-term trend reference; smoother and slower to change.",
    },
    "EMA_200": {
        "display_name": "EMA (200)",
        "definition": "EMA over a very long window.",
        "how_to_read": "Very long-term trend reference; often used as a regime filter.",
    },
    "SMA_10": {
        "display_name": "SMA(10)",
        "definition": "SMA averages closing prices equally over the last 10 periods.",
        "how_to_read": "Short-term trend reference. Smoother than very short EMA variants, but slower to react.",
    },
    "SMA_20": {
        "display_name": "SMA(20)",
        "definition": "SMA averages closing prices equally over the last 20 periods.",
        "how_to_read": "Common short-to-medium trend reference.<br>" 
        "Often used as a baseline trend and pullback level.",
    },
    "SMA_50": {
        "display_name": "SMA(50)",
        "definition": "SMA averages closing prices equally over the last 50 periods.",
        "how_to_read": "Medium-term trend reference.<br>" 
        "Smoother than SMA(20), with fewer short-term swings.",
    },
    "SMA_100": {
        "display_name": "SMA(100)",
        "definition": "SMA averages closing prices equally over the last 100 periods.",
        "how_to_read": "Longer-term trend reference.<br>" 
        "Useful for broader trend direction and structural support/resistance zones.",
    },
    "SMA_200": {
        "display_name": "SMA(200)",
        "definition": "SMA averages closing prices equally over the last 200 periods.",
        "how_to_read": "Very long-term trend reference.<br>" 
        "Commonly used as a regime-level trend filter.",
    },
    "SMA_250": {
        "display_name": "SMA(250)",
        "definition": "Rough proxy for one trading year.",
        "how_to_read": "Gives a slightly smoother 'annual trend' view than 200 days.",
    },
    # Event-only moving-average crossover rows.
    # Display metadata only: event truth is computed upstream and score truth
    # comes from the rulebook / signal-classifier path.
    "EMA_9_X_EMA_21": {
        "display_name": "EMA 9/21 Cross",
        "definition": (
            "Event-only row for EMA(9) crossing EMA(21).<br>"
            "It marks the crossover event date only."
        ),
        "how_to_read": (
            "+2 = EMA(9) crossed above EMA(21) on this date<br>"
            "-2 = EMA(9) crossed below EMA(21) on this date<br>"
            "0 = no crossover event | Blank = insufficient data"
        ),
    },
    "SMA_20_X_SMA_50": {
        "display_name": "SMA 20/50 Cross",
        "definition": (
            "Event-only row for SMA(20) crossing SMA(50).<br>"
            "It marks the crossover event date only."
        ),
        "how_to_read": (
            "+2 = SMA(20) crossed above SMA(50) on this date<br>"
            "-2 = SMA(20) crossed below SMA(50) on this date<br>"
            "0 = no crossover event | Blank = insufficient data"            
        ),
    },
    "SMA_50_X_SMA_200": {
        "display_name": "SMA 50/200 Cross",
        "definition": (
            "Event-only row for SMA(50) crossing SMA(200).<br>"
            "It marks the crossover event date only."
        ),
        "how_to_read": (
            "+2 = SMA(50) crossed above SMA(200) on this date<br>"
            "-2 = SMA(50) crossed below SMA(200) on this date<br>"
            "0 = no crossover event | Blank = insufficient data"            
        ),
    },
    "HMA_9": {
        "display_name": "HMA (9)",
        "definition": (
            "HMA reduces moving-average lag while preserving trend smoothness. "
            "ATR Distance shows price separation from HMA; 14-bar HMA Slope "
            "measures its normalized trend trajectory."
        ),
        "how_to_read": (
            "HMA Direction marks a new turn only: Turned Up/Down appears on the "
            "reversal day; None means no new turn today. Trend Context shows the "
            "broader trend, and Turn Context says whether the turn is aligned with "
            "or counter to it.<br>"
            "On turn dates, ▲/▼ shows the new direction; blue means broader trend "
            "Rising and red means Falling."
        ),
    },
    "HMA_16": {
        "display_name": "HMA(16)",
        "definition": (
            "HMA reduces moving-average lag while preserving trend smoothness. "
            "ATR Distance shows price separation from HMA; 14-bar HMA Slope "
            "measures its normalized trend trajectory."
        ),
        "how_to_read": (
            "HMA Direction marks a new turn only: Turned Up/Down appears on the "
            "reversal day; None means no new turn today. Trend Context shows the "
            "broader trend, and Turn Context says whether the turn is aligned with "
            "or counter to it.<br>"
            "On turn dates, ▲/▼ shows the new direction; blue means broader trend "
            "Rising and red means Falling."
        ),
    },
    "HMA_21": {
        "display_name": "HMA (21)",
        "definition": (
            "HMA reduces moving-average lag while preserving trend smoothness. "
            "ATR Distance shows price separation from HMA; 14-bar HMA Slope "
            "measures its normalized trend trajectory. Both drive the 'Signal'."
        ),
        "how_to_read": (
            "'HMA Direction' + 'Trend Context' determine 'Turn Context'.<br>"
            "'HMA Direction' marks a new turn/reversal only: 'Turned Up/Down' appears on the "
            "reversal day, None: no new turn today. 'Trend Context' shows the "
            "broader trend. 'Turn Context' says whether the turn is aligned/counter "
            "to it.<br>"
            "▲/▼ shows the new direction (on turn dates only); 'blue' means broader trend "
            "Rising and 'red' means Falling."
        ),
    },
    "HMA_50": {
        "display_name": "HMA (50)",
        "definition": (
            "HMA reduces moving-average lag while preserving trend smoothness. "
            "ATR Distance shows price separation from HMA; 14-bar HMA Slope "
            "measures its normalized trend trajectory."
        ),
        "how_to_read": (
            "HMA Direction marks a new turn only: Turned Up/Down appears on the "
            "reversal day; None means no new turn today. Trend Context shows the "
            "broader trend, and Turn Context says whether the turn is aligned with "
            "or counter to it.<br>"
            "On turn dates, ▲/▼ shows the new direction; blue means broader trend "
            "Rising and red means Falling."
        ),
    },
    "HMA_55": {
        "display_name": "HMA(55)",
        "definition": (
            "HMA reduces moving-average lag while preserving trend smoothness. "
            "ATR Distance shows price separation from HMA; 14-bar HMA Slope "
            "measures its normalized trend trajectory."
        ),
        "how_to_read": (
            "HMA Direction marks a new turn only: Turned Up/Down appears on the "
            "reversal day; None means no new turn today. Trend Context shows the "
            "broader trend, and Turn Context says whether the turn is aligned with "
            "or counter to it.<br>"
            "On turn dates, ▲/▼ shows the new direction; blue means broader trend "
            "Rising and red means Falling."
        ),
    },
    "HMA_200": {
        "display_name": "HMA (200)",
        "definition": (
            "HMA reduces moving-average lag while preserving trend smoothness. "
            "ATR Distance shows price separation from HMA; 14-bar HMA Slope "
            "measures its normalized trend trajectory."
        ),
        "how_to_read": (
            "HMA Direction marks a new turn only: Turned Up/Down appears on the "
            "reversal day; None means no new turn today. Trend Context shows the "
            "broader trend, and Turn Context says whether the turn is aligned with "
            "or counter to it.<br>"
            "On turn dates, ▲/▼ shows the new direction; blue means broader trend "
            "Rising and red means Falling."
        ),
    },
    "VWMA_10": {
        "display_name": "VWMA (10)",
        "definition": (
            "VWMA weights price by volume "
            "over the last 10 periods."
        ),
        "how_to_read": (
            "VWMA vs SMA: shows how far the volume-wtd average sits "
            "above/below the matching simple average.<br>"
            "Spread Rising/Falling: if the spread increased or decreased today.<br>"
            "1D Direction: compares today's VWMA and SMA with their respective prior-day values.<br>"
            "Volume Activity: compares today's volume vs 10-day average "
            "and also shows its percentile w/n the trailing 120 sessions.<br>"
            "Ex: 1.42× 10D avg means today's volume is 42% above the "
            "10-day average; 93rd pct means today's volume is higher than "
            "about 93% of observations in the 120-session comparison window."
        ),
    },
    "VWMA_20": {
        "display_name": "VWMA (20)",
        "definition": (
            "VVWMA weights price by volume "
            "over the last 20 periods."
        ),
        "how_to_read": (
            "VWMA vs SMA: how far the VWMA sits "
            "above/below the matching SMA.<br>"
            "Spread Rising/Falling: if the spread increased or decreased today.<br>"
            "1D Direction: how VWMA and SMA compares vs prior day.<br>"
            "Volume Activity: compares today's volume vs 20-day average "
            "and also shows its percentile w/n the trailing 120 sessions.<br>"
            "Ex: `0.56×20D avg | 2nd pct`: if today's volume is 8.7M shares, then the 20D avg "
            "is 15.6M (8.7/0.56); 2nd pct means only 2.4 days (120x.02) had "
            "lower volume and 117.6 days (120*.98) had higher in last 120 sessions."
        ),
    },
    "VWMA_50": {
        "display_name": "VWMA (50)",
        "definition": (
            "VWMA weights price by volume "
            "over the last 50 periods."
        ),
        "how_to_read": (
            "VWMA vs SMA: shows how far the volume-wtd average sits "
            "above/below the matching simple average.<br>"
            "Spread Rising/Falling: if the spread increased or decreased today.<br>"
            "1D Direction: compares today's VWMA and SMA with their respective prior-day values.<br>"
            "Volume Activity: compares today's volume vs 50-day average "
            "and also shows its percentile w/n the trailing 120 sessions.<br>"
            "Ex: 1.42× 50D avg means today's volume is 42% above the "
            "50-day average; 93rd pct means today's volume is higher than "
            "about 93% of observations in the 120-session comparison window."
        ),
    },
    # Momentum / oscillators
    "RSI_10": {
        "display_name": "RSI(10)",
        "definition": (
            "A fast 0–100 RSI interpretation that assigns progressively "
            "stronger contrarian scores as the current reading becomes more "
            "extreme."
        ),
        "how_to_read": (
            "<20: Strong Buy | 20–30: Buy | 30–70: Neutral | "
            "70–80: Sell | >80: Strong Sell.<br>"
            "This row uses the current RSI level only; recent direction and "
            "reversal confirmation are not required."
        ),
    },
    "RSI_14": {
        "display_name": "RSI(14)",
        "definition": (
            "An aggressive contrarian RSI model that combines the current "
            "extreme zone with the direction of the last two bar-to-bar moves."
        ),
        "how_to_read": (
            "<30: Buy; if RSI also fell for two consecutive moves: Strong Buy.<br>"
            "30–70: Neutral.<br>"
            ">70: Sell; if RSI is >75 and also rose for two consecutive moves: "
            "Strong Sell.<br>"
            "Strong means the extreme is still worsening, not that a reversal "
            "has begun."
        ),
    },
    "RSI_21": {
        "display_name": "RSI(21)",
        "definition": (
            "A slower contrarian RSI model that strengthens an extreme-zone "
            "signal only after two consecutive moves back toward neutral."
        ),
        "how_to_read": (
            "<30: Buy; if RSI rose for two consecutive moves while still <30: "
            "Strong Buy.<br>"
            "30–70: Neutral.<br>"
            ">70: Sell; if RSI fell for two consecutive moves while still >70: "
            "Strong Sell.<br>"
            "Strong indicates selective early reversal evidence."
        ),
    },
    "RSI_30": {
        "display_name": "RSI(30)",
        "definition": (
            "A slower contrarian RSI model using a symmetric 30–70 zone and one-bar "
            "reversal confirmation."
        ),
        "how_to_read": (
            "<30: Buy; if RSI rose from the prior bar while still <30: "
            "Strong Buy.<br>"
            "30–70: Neutral.<br>"
            ">70: Sell; if RSI fell from the prior bar while still >70: "
            "Strong Sell.<br>"
            "Strong indicates selective early reversal evidence."
        ),
    },
    "WILLR_5": {
        "display_name": "Williams %R(5)",
        "definition": "Shows where the close sits within the recent high-low range (typically -100 to 0).",
        "how_to_read": "Closer to 0 = near recent highs; closer to -100 = near recent lows.",
    },
    "WILLR_14": {
        "display_name": "Williams %R (14)",
        "definition": "Shows where the close sits within the recent high-low range (typically -100 to 0).",
        "how_to_read": "Closer to 0 = near recent highs; closer to -100 = near recent lows.",
    },
    "WILLR_20": {
        "display_name": "Williams %R(20)",
        "definition": "Shows where the close sits within the recent high-low range (typically -100 to 0).",
        "how_to_read": "Closer to 0 = near recent highs; closer to -100 = near recent lows.",
    },
    "UO_5_10_15": {
        "display_name": "UO(5,10,15)",
        "definition": (
            "Ultimate Oscillator combines short-, medium-, and long-horizon "
            "buying pressure relative to true range using a 4:2:1 weighting. "
            "Its staged-reversal framework uses an extreme condition, "
            "price/UO divergence, and Classic Confirmation."
        ),
        "how_to_read": (
            "Watch = UO is in an extreme zone. ◆ = an active confirmed-pivot "
            "price/UO divergence. Bullish Confirmed / Bearish Confirmed means "
            "UO has broken the Classic Confirmation level within the 10-bar "
            "confirmation window. ▲ / ▼ marks a current-session cross of the "
            "50 line. Additional details: see UO.md → Staged Reversal Framework."
        ),
    },
    "UO_7_14_28": {
        "display_name": "UO(7,14,28)",
        "definition": (
            "Ultimate Oscillator combines short-, medium-, and long-horizon "
            "buying pressure relative to true range using a 4:2:1 weighting. "
            "Its staged-reversal framework uses an extreme condition, "
            "price/UO divergence, and Classic Confirmation."
        ),
        "how_to_read": (
            "Watch = UO is in an extreme zone. ◆ = an active confirmed-pivot "
            "price/UO divergence. Bullish Confirmed / Bearish Confirmed means "
            "UO has broken the Classic Confirmation level within the 10-bar "
            "confirmation window. ▲ / ▼ marks a current-session cross of the "
            "50 line. Additional details: see UO.md → Staged Reversal Framework."
        ),
    },
    "UO_10_20_40": {
        "display_name": "UO(10,20,40)",
        "definition": (
            "Ultimate Oscillator combines short-, medium-, and long-horizon "
            "buying pressure relative to true range using a 4:2:1 weighting. "
            "Its staged-reversal framework uses an extreme condition, "
            "price/UO divergence, and Classic Confirmation."
        ),
        "how_to_read": (
            "Watch = UO is in an extreme zone. ◆ = an active confirmed-pivot "
            "price/UO divergence. Bullish Confirmed / Bearish Confirmed means "
            "UO has broken the Classic Confirmation level within the 10-bar "
            "confirmation window. ▲ / ▼ marks a current-session cross of the "
            "50 line. Additional details: see UO.md → Staged Reversal Framework."
        ),
    },
    "CCI_10": {
        "display_name": "CCI (10)",
        "definition": "CCI measures how far price has deviated from its statistical mean.",
        "how_to_read": "Above +150 often indicates strength; below -150 often indicates weakness.",
    },
    "CCI_14": {
        "display_name": "CCI (14)",
        "definition": "Tells you if the price is unusually high/low relative to its recent normal behavior. Measures how far price is from its recent average.",
        "how_to_read": (
            "'Divergence'= price/indicator disagreement; Is price saying one story, but CCI a different one?<br>"
            "⟶ Bearish= Price ⬆️ + CCI ⬇️  | Bullish= Price ⬇️ + CCI ⬆️<br>"
            "'Zero-line'= Has the immediate momentum bias just shifted? (crossed '0')"
        ),
    },
    "CCI_20": {
        "display_name": "CCI (20)",
        "definition": "CCI measures how far price has deviated from its statistical mean.",
        "how_to_read": (
            "'Divergence'= price/indicator disagreement; Is price saying one story, but CCI a different one?<br>"
            "⟶ Bearish= Price ⬆️ + CCI ⬇️  | Bullish= Price ⬇️ + CCI ⬆️<br>"
            "'Zero-line'= Has the immediate momentum bias just shifted? (crossed '0')"
        ),
    },
    "ROC_9": {
        "display_name": "ROC(9)",
        "definition": "ROC(9) measures % return over 9 sessions.",
        "how_to_read": (
            "▲/▼: Positive/Negative crossover<br>"
            "Blue (Red): Bullish (Bearish) Price/ROC divergence"
        ),
    },
    "ROC_12": {
        "display_name": "ROC (12)",
        "definition": "Measures the momentum of price changes. Measures %Δ vs. 12 periods ago.",
        "how_to_read": (
            "▲/▼: Positive/Negative crossover<br>"
            "Blue (Red): Bullish (Bearish) Price/ROC divergence"
        ),
    },
    "ROC_14": {
        "display_name": "ROC(14)",
        "definition": "Measures the momentum of price changes. Measures %Δ vs. 14 periods ago.",
        "how_to_read": (
            "▲/▼: Positive/Negative crossover<br>"
            "Blue (Red): Bullish (Bearish) Price/ROC divergence"
        ),
    },
    "ROC_20": {
        "display_name": "ROC (20)",
        "definition": "ROC(20) measures % return over 20 sessions.",
        "how_to_read": (
            "▲/▼: Positive/Negative crossover<br>"
            "Blue (Red): Bullish (Bearish) Price/ROC divergence"
        ),
    },
    "ROC_50": {
        "display_name": "ROC(50)",
        "definition": "ROC(50) measures % return over 50 sessions.",
        "how_to_read": (
            "▲/▼: Positive/Negative crossover<br>"
            "Blue (Red): Bullish (Bearish) Price/ROC divergence"
        ),
    },    
    # Detrended Price Oscillator
    "DPO_11": {
        "display_name": "DPO (11)",
        "definition": "Detrended Price Oscillator removes the longer trend component to highlight shorter-term cyclical price movement.",
        "how_to_read": "Displayed as DPO / price × 100. Negative values suggest price is below its detrended cycle baseline; '+' values suggest price is above it.",
    },
    "DPO_21": {
        "display_name": "DPO (21)",
        "definition": "Detrended Price Oscillator removes the longer trend component to highlight intermediate cyclical price movement.",
        "how_to_read": "Displayed as DPO / price × 100. '-' values suggest price is below its detrended cycle baseline; '+' values suggest price is above it.",
    },
    "DPO_40": {
        "display_name": "DPO (40)",
        "definition": "Detrended Price Oscillator removes the longer trend component to highlight longer cyclical price movement.",
        "how_to_read": "Displayed as DPO / price × 100. Negative values suggest price is below its detrended cycle baseline; '+'  values suggest price is above it.",
    },
    "BB_PCT_B_ST": {
        "display_name": "BB %B(ST)",
        "definition": (
            "Bollinger %B shows where price sits relative to the "
            "Bollinger(10,1.5) bands. 0 = lower band, 50 = middle band, "
            "and 100 = upper band. Values below 0 or above 100 mean "
            "price is outside the bands."
        ),
        "how_to_read": (
            "Current-location contrarian exhaustion model.<br>"
            "<-20: Strong Buy | -20 to <10: Buy | 10–90: Neutral | "
            ">90 to 120: Sell | >120: Strong Sell.<br>"
            "Extreme readings indicate price stretch; they do not guarantee "
            "an immediate reversal."
        ),
    },
    "BB_BW_ST": {
        "display_name": "BB Bandwidth(ST)",
        "definition": "Bollinger Bandwidth = total Upper-to-Lower band width as a % of the middle band. Bandwidth State = current width vs recent history. Bandwidth Change (1D) = widening, narrowing, or stable. Bandwidth Development: use to quantify compression-to-expansion movements.",
        "how_to_read": "Read Value + Bandwidth State + Bandwidth Change (1D) together: Value = current band width; State = how unusual it is; 1D Change = where it's moving.",
    },
    "BB_PCT_B": {
        "display_name": "BB %B",
        "definition": (
            "Bollinger %B shows where price sits relative to the "
            "Bollinger(20,2.0) bands. 0 = lower band, 50 = middle band, "
            "and 100 = upper band. Values below 0 or above 100 mean "
            "price is outside the bands."
        ),
        "how_to_read": (
            "Current-location contrarian exhaustion model.<br>"
            "<-10: Strong Buy | -10 to <10: Buy | 10–90: Neutral | "
            ">90 to 110: Sell | >110: Strong Sell.<br>"
            "Extreme readings indicate price stretch; they do not guarantee "
            "an immediate reversal."
        ),
    },
    "BB_BW": {
        "display_name": "BB Bandwidth",
        "definition": "Bollinger Bandwidth = total Upper-to-Lower band width as a % of the middle band. Bandwidth State = current width vs recent history. Bandwidth Change (1D) = widening, narrowing, or stable. Bandwidth Development: use to quantify compression-to-expansion movements.",
        "how_to_read": "Read Value + Bandwidth State + Bandwidth Change (1D) together: Value = current band width; State = how unusual it is; 1D Change = where it's moving.",
    },
    "BB_PCT_B_LT": {
        "display_name": "BB %B(LT)",
        "definition": (
            "Bollinger %B shows where price sits relative to the "
            "Bollinger(50,2.5) bands. 0 = lower band, 50 = middle band, "
            "and 100 = upper band. Values below 0 or above 100 mean "
            "price is outside the bands."
        ),
        "how_to_read": (
            "Current-location contrarian exhaustion model.<br>"
            "<0: Strong Buy | 0 to <10: Buy | 10–90: Neutral | "
            ">90 to 100: Sell | >100: Strong Sell.<br>"
            "Extreme readings indicate price stretch; they do not guarantee "
            "an immediate reversal."
        ),
    },
    "BB_BW_LT": {
        "display_name": "BB Bandwidth(LT)",
        "definition": "Bollinger Bandwidth = total Upper-to-Lower band width as a % of the middle band. Bandwidth State = current width vs recent history. Bandwidth Change (1D) = widening, narrowing, or stable. Bandwidth Development: use to quantify compression-to-expansion movements.",
        "how_to_read": "Read Value + Bandwidth State + Bandwidth Change (1D) together: Value = current band width; State = how unusual it is; 1D Change = where it's moving.",
    },
    # Volatility / risk calibration
    "ATR_5": {
        "display_name": "ATR (5)",
        "definition": "Average True Range measures recent absolute price range / volatility over 5 periods.",
        "how_to_read": "Higher ATR means larger recent price ranges. ATR is directional-neutral: it measures volatility, not bullish or bearish direction.",
    },
    "ATR_9": {
        "display_name": "ATR (9)",
        "definition": "Average True Range measures recent absolute price range / volatility over 9 periods.",
        "how_to_read": "ST volatility reference. Higher ATR means larger recent price ranges; lower ATR means quieter price movement.",
    },
    "ATR_10": {
        "display_name": "ATR(10)",
        "definition": "Average True Range measures recent absolute price range / volatility over 10 periods.",
        "how_to_read": "ST volatility reference. Higher ATR means larger recent price ranges. ATR is directional-neutral: it measures volatility, not bullish or bearish direction.",
    },
    "ATR_13": {
        "display_name": "ATR (13)",
        "definition": "Average True Range measures recent absolute price range / volatility over 13 periods.",
        "how_to_read": "ST volatility reference. Higher ATR means larger recent price ranges. ATR is directional-neutral: it measures volatility, not bullish or bearish direction.",
    },
    "ATR_14": {
        "display_name": "ATR(14)",
        "definition": "Average True Range measures recent absolute price range / volatility over 14 periods.",
        "how_to_read": "Intermediate volatility reference. Higher ATR means larger recent price ranges; lower ATR means quieter price movement.",
    },
    "ATR_20": {
        "display_name": "ATR (20)",
        "definition": "Average True Range measures recent absolute price range / volatility over 20 periods.",
        "how_to_read": "Intermediate volatility reference. Higher ATR means larger recent price ranges; lower ATR means quieter price movement.",
    },
    "ATR_21": {
        "display_name": "ATR (21)",
        "definition": "Average True Range measures recent absolute price range / volatility over 21 periods.",
        "how_to_read": "Intermediate volatility reference. Higher ATR means larger recent price ranges. ATR is directional-neutral: it measures volatility, not bullish or bearish direction.",
    },
    "ATR_50": {
        "display_name": "ATR(50)",
        "definition": "Average True Range measures longer-term absolute price range / volatility over 50 periods.",
        "how_to_read": "LT volatility reference. Higher ATR means larger sustained price ranges; lower ATR means quieter longer-term movement.",
    },
    "ATR_100": {
        "display_name": "ATR (100)",
        "definition": "Average True Range measures recent absolute price range / volatility over 100 periods.",
        "how_to_read": "LT volatility reference. Higher ATR means larger recent price ranges; lower ATR means quieter price movement.",
    },
    "ATR_200": {
        "display_name": "ATR (200)",
        "definition": "Average True Range measures recent absolute price range / volatility over 200 periods.",
        "how_to_read": "LT volatility reference. Higher ATR means larger recent price ranges. ATR is directional-neutral: it measures volatility, not bullish or bearish direction.",
    },
    # Trend strength
    "ADX_9": {
        "display_name": "ADX (9)",
        "definition": "Average Directional Index measures trend strength (not direction).",
        "how_to_read": "Faster ADX trend strength. Black ▲/▼: new DI leader; blue/red ◆: confirmed weakening trend at a lower price low/higher price high; blue/red value: DI gap widened/narrowed twice. None changes Signal or predicts a reversal.",
    },
    "ADX_14": {
        "display_name": "ADX (14)",
        "definition": "Average Directional Index measures trend strength (not direction).",
        "how_to_read": "▲/▼: DI Crossover; ◆: ADX/Price Divergence (Blue: Price lower low + ADX lower high | Red: Price higher high + ADX lower high); Blue/Red value: DI spread (Red: narrowing | Blue: Widening)",
    },
    "ADX_20": {
        "display_name": "ADX (20)",
        "definition": "Average Directional Index measures trend strength (not direction).",
        "how_to_read": "Smoother ADX trend strength. Black ▲/▼: new DI leader; ◆: ADX/Price divergence (Blue: ↑ ADX|↓ Price) (Red: ↓ ADX | ↑ Price ); blue/red value: DI gap widened/narrowed twice. None changes Signal or predicts a reversal.",
    },
    "MACD_12_26_9": {
        "display_name": "MACD(12,26,9)",
        "definition": "MACD histogram using parameters 12 (fast), 26 (slow), and 9 (EMA(9) of the 'signal line').",
        "how_to_read": "Histogram value = 'MACD Line' - 'Signal Line'.<br>"
        "A positive histogram value (above zero) signifies that the MACD Line is above the Signal Line.<br>"
        "The MACD line is the spread of the 2 EMAs.<br>"
        " - When the MACD line crosses above the 9-period Signal line, it often generates a bullish (buy) signal.<br>"
        " - When it crosses below, it signals a bearish (sell) movement.<br>"
        " - ▲|▼: MACD/Signal Crossover event (momentum-direction change)",
    },
    "MACD_5_34_1": {
        "display_name": "MACD(5,34,1)",
        "definition": "Moving Average Convergence Divergence histogram using parameters 5, 34, and 1.",
        "how_to_read": "Displayed value is the MACD histogram. Hover also shows the MACD line, signal line, and day-over-day histogram change.",
    },
    "MACD_8_17_5": {
        "display_name": "MACD(8,17,5)",
        "definition": "Moving Average Convergence Divergence histogram using parameters 8, 17, and 5.",
        "how_to_read": "Displayed value is the MACD histogram. Hover also shows the MACD line, signal line, and day-over-day histogram change.",
    },
    "MACD_20_50_10": {
        "display_name": "MACD(20,50,10)",
        "definition": "Moving Average Convergence Divergence histogram using parameters 20, 50, and 10.",
        "how_to_read": "Displayed value is the MACD histogram. Hover also shows the MACD line, signal line, and day-over-day histogram change.",
    },

    "STOCH_14_3_3": {
        "display_name": "Stoch(14,3,3)",
        "definition": (
            "Stochastic Oscillator compares the current close with its recent "
            "high-low range. The displayed value is %K; %D is its smoothed "
            "signal line."
        ),
        "how_to_read": (
            "%K below 20 is oversold and above 80 is overbought. Buy/Sell "
            "identify an extreme-zone condition; Strong Buy/Strong Sell also "
            "require %K/%D reversal positioning and one-bar %K direction "
            "confirmation."
        ),
    },
    "STOCH_5_3_3": {
        "display_name": "Stoch(5,3,3)",
        "definition": (
            "Stochastic Oscillator compares the current close with its recent "
            "high-low range. Displayed value is %K; %D is its smoothed "
            "signal line"
        ),
        "how_to_read": (
            "This shorter variant reacts quickly. %K below 20 is oversold and "
            "above 80 is overbought. Strong states require reversal positioning "
            "relative to %D plus one-bar %K direction confirmation."
        ),
    },
    "STOCH_21_5_5": {
        "display_name": "Stoch(21,5,5)",
        "definition": (
            "Stochastic Oscillator compares the current close with its recent "
            "high-low range. The displayed value is %K; %D is its smoothed "
            "signal line."
        ),
        "how_to_read": (
            "This longer, more heavily smoothed variant changes more slowly. "
            "%K below 20 is oversold and above 80 is overbought. Strong states "
            "also require reversal positioning and one-bar %K direction "
            "confirmation."
        ),
    },
    "BullBearPower_10": {
        "display_name": "BullBear(10)",
        "definition": (
            "BBP = Bull Power + Bear Power vs EMA(10). "
            "Positive = bull pressure; negative = bear pressure."
        ),
        "how_to_read": (
            "Signal: Current BBP trend/pressure state.<br>"
            "Setup: Is a classic Elder-Ray bullish/bearish setup active now?<br>"
            "Divergence: Has a bullish/bearish divergence been confirmed? "
        ),
    },
    "BullBearPower_13": {
        "display_name": "BullBear(13)",
        "definition": (
            "BBP measures buying and selling pressure relative to EMA(13). "
            "BBP = Bull Power + Bear Power vs EMA(13); or (High-EMA)+(Low-EMA). "
            "Positive = bull pressure; negative = bear pressure."
        ),
        "how_to_read": (
            "Signal: Current BBP trend/pressure/direction state.<br>"
            "Setup: Is a classic Elder-Ray bullish/bearish setup active now? (EMA is ↑, BearPower is '-', but improving)<br>"
            "Divergence: Has a bullish/bearish divergence been confirmed? "
        ),
    },
    "BullBearPower_21": {
        "display_name": "BullBear(21)",
        "definition": (
            "BBP = Bull Power + Bear Power vs EMA(21). "
            "Positive = bull pressure; negative = bear pressure."
        ),
        "how_to_read": (
            "Signal: Current BBP trend/pressure state.<br>"
            "Setup: Is a classic Elder-Ray bullish/bearish setup active now? <br>"
            "Divergence: Has a bullish/bearish price-vs-pressure divergence been confirmed? "
        ),
    },

    "BBP_DOWNSIDE_EXHAUSTION_10": {
        "display_name": "BBP Exh (10)",
        "definition": (
            "Flags unusually persistent and large negative BBP pressure "
            "inside a qualified bearish EMA(10) trend."
        ),
        "how_to_read": (
            "Downside Exhaustion (+2): the EMA trend is bearish, BBP is negative "
            "and has fallen for 3 consecutive intervals, and its 3-bar decline "
            "exceeds 0.50 × ATR(14).<br>"
            "None (0): valid observation without the complete exhaustion condition.<br>"
            "This ST variant is provisional and included for observation. "
            "It indicates elevated rebound risk, not a confirmed reversal or generic Buy signal."
        ),
    },
    "BBP_DOWNSIDE_EXHAUSTION_13": {
        "display_name": "BBP Exh (13)",
        "definition": (
            ""
            #"Flags unusually persistent and large negative BBP pressure "
            #"inside a qualified bearish EMA(13) trend."
        ),
        "how_to_read": (
            "Downside Exhaustion (+2): the EMA trend is bearish, BBP is negative "
            "and has fallen for 3 consecutive intervals, and its 3-bar decline "
            "exceeds 0.50 × ATR(14).<br>"
            "None (0): valid observation without the complete exhaustion condition.<br>"
            #"Current production diagnostics supported elevated rebound potential "
            #"for this MT condition. It is not itself a confirmed reversal or generic Buy signal."
        ),
    },
    "BBP_DOWNSIDE_EXHAUSTION_21": {
        "display_name": "BBP Exh (21)",
        "definition": (
            "Flags unusually persistent and large negative BBP pressure "
            "inside a qualified bearish EMA(21) trend."
        ),
        "how_to_read": (
            "Downside Exhaustion (+2): the EMA trend is bearish, BBP is negative "
            "and has fallen for 3 consecutive intervals, and its 3-bar decline "
            "exceeds 0.50 × ATR(14).<br>"
            "None (0): valid observation without the complete exhaustion condition.<br>"
            "This LT variant is provisional and included for observation. "
            "It indicates elevated rebound risk, not a confirmed reversal or generic Buy signal."
        ),
    },

    # Volume-based
    "MFI_10": {
        "display_name": "MFI(10)",
        "definition": (
            "MFI combines typical price and volume into a 0–100 oscillator."
        ),
        "how_to_read": (
            "Low readings indicate oversold opportunity bias; high readings "
            "indicate overbought risk.<br>"
            "≤15: Strong Buy | 15–25: Buy | 25–75: Neutral | "
            "75–85: Sell | ≥85: Strong Sell.<br>"
            "The score describes the current MFI state, not a confirmed reversal."
        ),
    },
    "MFI_14": {
        "display_name": "MFI(14)",
        "definition": (
            "MFI combines typical price and volume into a 0–100 oscillator."
        ),
        "how_to_read": (
            "Low readings indicate oversold opportunity bias; high readings "
            "indicate overbought risk.<br>"
            "≤15: Strong Buy | 15–25: Buy | 25–75: Neutral | "
            "75–85: Sell | ≥85: Strong Sell.<br>"
            "The score describes the current MFI state, not a confirmed reversal."
        ),
    },
    "MFI_30": {
        "display_name": "MFI(30)",
        "definition": (
            "MFI combines typical price and volume into a 0–100 oscillator."
        ),
        "how_to_read": (
            "Low readings indicate oversold opportunity bias; high readings "
            "indicate overbought risk.<br>"
            "≤15: Strong Buy | 15–25: Buy | 25–75: Neutral | "
            "75–85: Sell | ≥85: Strong Sell.<br>"
            "The score describes the current MFI state, not a confirmed reversal."
        ),
    },
    "CMF_10": {
        "display_name": "CMF(10)",
        "definition": (
            "CMF estimates whether volume is associated more "
            "with closes near the upper or lower part of each period's range. "
            "Displayed value is the canonical CMF value x 100."
        ),
        "how_to_read": (
            "'+' values -> accumulation pressure; '-' values "
            "-> distribution pressure.<br>"
            "-10 to +10: Neutral | Above +10: Buy | Below -10: Sell.<br>"
            "Beyond ±25 becomes Strong only when CMF also strengthens in that "
            "direction across 2 consecutive moves."
        ),
    },
    "CMF_21": {
        "display_name": "CMF(21)",
        "definition": (
            "CMF estimates whether volume is associated more "
            "with closes near the upper or lower part of each period's range. "
            "CMF(21) is the standard reference window. Displayed value is "
            "the canonical CMF value x 100."
        ),
        "how_to_read": (
            "'+'=accumulation pressure; '-'=distribution pressure<br>"
            "-10 to +10: Neutral | Above +10: Buy | Below -10: Sell.<br>"
            "Strong states require CMF beyond ±0.20 "
            "and continued strengthening across two consecutive moves."
        ),
    },
    "CMF_50": {
        "display_name": "CMF(50)",
        "definition": (
            "CMF over a slow 50-period window estimates "
            "persistent accumulation or distribution pressure. Displayed "
            "value is the canonical CMF value x 100."
        ),
        "how_to_read": (
            "'+' values -> accumulation pressure; '-' values "
            "-> distribution pressure.<br>"
            "-10 to +10: Neutral | Above +10: Buy | Below -10: Sell.<br>"
            "Beyond ±15 becomes Strong only when CMF also strengthens in that "
            "direction across 2 consecutive moves."
        ),
    },
    "CMF_30": {
        "display_name": "CMF(30)",
        "definition": (
            "CMF over a medium-slow 30-period window estimates "
            "sustained accumulation or distribution pressure. Displayed "
            "value is the canonical CMF value x 100."
        ),
        "how_to_read": (
            "Positive values indicate accumulation pressure; negative values "
            "indicate distribution pressure.<br>"
            "-10 to +10: Neutral | Above +10: Buy | Below -10: Sell.<br>"
            "Beyond ±17.5 becomes Strong only when CMF also strengthens in "
            "that direction across 2 consecutive moves."
        ),
    },
    "OBV": {
        "display_name": "OBV",
        "definition": "On-Balance Volume cumulatively adds/subtracts volume based on up/down closes.",
        "how_to_read": "Rising OBV can confirm an uptrend; falling OBV can confirm a downtrend.",
    },
    # Add more keys as you expand the milestone (MACD, BB, Stoch, etc.)
}


# ----------------------------
# Formatting helpers (v1)
# ----------------------------
def format_date_label(date_key: str) -> str:
    """
    Convert 'YYYY-MM-DD' -> 'M/D' for x-axis display.
    Falls back to the raw string if parsing fails.
    """
    try:
        dt = datetime.strptime(date_key, "%Y-%m-%d")
        return f"{dt.month}/{dt.day}"
    except Exception:
        return date_key
    
def _abbr(n: float) -> str:
    """Human-friendly abbreviation for large magnitudes (e.g., 1532000 -> 1.53M)."""
    if n is None or (isinstance(n, float) and np.isnan(n)):
        return "—"
    a = abs(n)
    if a >= 1_000_000_000:
        return f"{n/1_000_000_000:.2f}B"
    if a >= 1_000_000:
        return f"{n/1_000_000:.2f}M"
    if a >= 1_000:
        return f"{n/1_000:.2f}K"
    return f"{n:.2f}"


def _roc_compact_volume(value: float, reference: float, *, signed: bool = False) -> str:
    """Keep daily volume and its delta on the same, readable unit scale."""
    reference = abs(reference)
    scale, unit = (
        (1_000_000_000.0, "B") if reference >= 1_000_000_000 else
        (1_000_000.0, "M") if reference >= 1_000_000 else
        (1_000.0, "K") if reference >= 1_000 else (1.0, "")
    )
    sign = ("+" if value > 0 else "−" if value < 0 else "") if signed else ""
    return f"{sign}{abs(value) / scale:.2f}{unit}"


def format_cell_value(indicator_key: str, v: Any) -> str:
    """
    Turn a raw indicator value into the string shown inside each heatmap cell.

    Rules:
    - RSI: 1 decimal (or 0 if you prefer later)
    - CMF: 3 decimals (small magnitudes matter)
    - OBV: abbreviated (K/M/B)
    - default: 2 decimals
    """
    if v is None:
        return "—"
    try:
        fv = float(v)
    except Exception:
        return "—"
    if np.isnan(fv):
        return "—"

    if indicator_key.startswith("RSI"):
        return f"{fv:.1f}"
    if indicator_key.startswith("ROC"):
#        return f"{fv:.3f}"             # fractional units
        return f"{fv * 100.0:.2f}"      # percent-point units
    if indicator_key.startswith("BB_PCT_B"):
        return f"{fv * 100.0:.1f}"
    if indicator_key.startswith("BB_BW"):
        return f"{fv * 100.0:.2f}"
    if indicator_key.startswith("CMF"):
        return f"{fv * 100.0:+.1f}"
    if indicator_key.startswith("UO_"):
        return f"{fv:.1f}"
    if indicator_key == "OBV" or indicator_key.startswith("OBV"):
        return _abbr(fv)
    return f"{fv:.2f}"

# ----------------------------
# Formatting + hover helpers (Phase III UX)
# ----------------------------
_SCORE_LABELS = {
    -2: "Strong Sell",
    -1: "Sell",
     0: "Neutral",
     1: "Buy",
     2: "Strong Buy",
}

_BBP_SIGNAL_LABELS = {
    -2: "Bearish Confirmation",
    -1: "Bearish",
     0: "Neutral",
     1: "Bullish",
     2: "Bullish Confirmation",
}

_BBP_EXHAUSTION_SIGNAL_LABELS = {
     0: "None",
     2: "Downside Exhaustion",
}

_SCORE_RULE_KEYS = {
    -2: "strong_sell",
    -1: "sell",
     0: "neutral",
     1: "buy",
     2: "strong_buy",
}


def score_to_label(score: Any) -> str:
    """Map numeric score to the canonical user-facing signal label."""
    try:
        return _SCORE_LABELS.get(int(score), "")
    except Exception:
        return ""


def score_to_bbp_signal_label(score: Any) -> str:
    """Map a BBP score to its display-only directional-regime label."""
    try:
        return _BBP_SIGNAL_LABELS.get(int(score), "")
    except Exception:
        return ""


def score_to_bbp_exhaustion_signal_label(score: Any) -> str:
    """Map a BBP exhaustion score to its binary display label."""
    try:
        return _BBP_EXHAUSTION_SIGNAL_LABELS.get(int(score), "")
    except Exception:
        return ""


def score_to_rule_key(score: Any) -> Optional[str]:
    """Map numeric score to the rulebook state key."""
    try:
        return _SCORE_RULE_KEYS.get(int(score))
    except Exception:
        return None


def _is_missing(v: Any) -> bool:
    """Safe missing-value check for None / NaN-like values."""
    if v is None:
        return True
    try:
        return bool(np.isnan(float(v)))
    except Exception:
        return False


def format_hover_value(indicator_key: str, v: Any) -> str:
    """
    Format values for hover/expander display.

    This is deliberately separate from format_cell_value() so we can keep
    in-cell text stable while using cleaner hover-specific formatting.
    """
    if _is_missing(v):
        return "—"

    try:
        fv = float(v)
    except Exception:
        return "—"

    if indicator_key == "__PRICE__":
        return f"${fv:,.2f}"
    if indicator_key.startswith("RSI"):
        return f"{fv:.1f}"
    if indicator_key.startswith("ROC"):
#        return f"{fv:.3f}"          # fractional units
        return f"{fv * 100.0:.2f}"   # percent-point units   
    if indicator_key.startswith("BB_PCT_B"):
        return f"{fv * 100.0:.1f}"
    if indicator_key.startswith("BB_BW"):
        return f"{fv * 100.0:.2f}"
    if indicator_key.startswith("CMF"):
        return f"{fv * 100.0:+.1f}"
    if indicator_key.startswith("DPO_"):
        return f"{fv:+.2f}%"             # percent-point units   
    if indicator_key == "OBV" or indicator_key.startswith("OBV"):
        return _abbr(fv)
    return f"{fv:.2f}"


def format_signed_number(v: Any, decimals: int = 2) -> str:
    """Format signed numeric deltas such as +4.81 / -1.22."""
    if _is_missing(v):
        return "—"
    try:
        fv = float(v)
    except Exception:
        return "—"
    return f"{fv:+,.{decimals}f}"


def format_signed_percent(v: Any, decimals: int = 2) -> str:
    """Format signed percentages such as +0.99% / -1.22%."""
    if _is_missing(v):
        return "—"
    try:
        fv = float(v)
    except Exception:
        return "—"
    return f"{fv:+.{decimals}f}%"


def safe_pct_delta(curr: Any, prev: Any) -> Optional[float]:
    """
    Compute percent change from prev -> curr as a display percentage.
    Returns None when calculation is not valid.
    """
    if _is_missing(curr) or _is_missing(prev):
        return None
    try:
        curr_f = float(curr)
        prev_f = float(prev)
    except Exception:
        return None
    if prev_f == 0:
        return None
    return ((curr_f - prev_f) / abs(prev_f)) * 100.0


def infer_trend(curr: Any, prev: Any, tolerance: float = 1e-12) -> str:
    """Return Rising / Falling / Flat for day-over-day movement."""
    if _is_missing(curr) or _is_missing(prev):
        return ""
    try:
        curr_f = float(curr)
        prev_f = float(prev)
    except Exception:
        return ""
    delta = curr_f - prev_f
    if abs(delta) <= tolerance:
        return "Flat"
    return "Rising" if delta > 0 else "Falling"


def _humanize_indicator_token(token: str) -> str:
    """
    Convert raw indicator tokens into a cleaner display form.

    Examples:
      EMA_20           -> EMA(20)
      RSI_14           -> RSI(14)
      UO_7_14_28       -> UO(7,14,28)
      EMA_13_13        -> EMA(13)      # repeated-parameter alias
      EMA_21_21        -> EMA(21)      # repeated-parameter alias
      MACD_12_26_9     -> MACD(12,26,9)

    Important:
    - This is presentation-only.
    - It should not change rule semantics.
    - It focuses on root indicator tokens, not extended derivation suffixes
      such as _slope / _signal / _hist in this phase.
    """
    if not token or "_" not in token:
        return token

    # Already humanized / display-like token; leave it alone.
    if "(" in token and ")" in token:
        return token

    parts = token.split("_")
    head, tail = parts[0], parts[1:]

    # Root repeated-parameter alias collapse:
    # EMA_13_13 -> EMA(13), EMA_21_21 -> EMA(21), etc.
    # Restrict this to known moving-average alias families where the repeated
    # form is known to be a presentation alias rather than a true multi-param series.
    if head in {"EMA", "SMA", "VWMA", "HMA"} and len(tail) == 2 and tail[0] == tail[1]:
        if tail[0].replace(".", "", 1).isdigit():
            return f"{head}({tail[0]})"

    # Standard numeric-parameter families:
    # RSI_10 -> RSI(10), SMA_100 -> SMA(100), MACD_12_26_9 -> MACD(12,26,9), etc.
    if all(p.replace(".", "", 1).isdigit() for p in tail):
        return f"{head}({','.join(tail)})"

    return token


# Hover text clean-up: 
def should_fallback_to_raw_rule(expr: str) -> bool:
    """
    Return True when a rule expression is complex enough that the
    presentation-only translator is more likely to degrade readability
    than improve it.

    Hybrid strategy:
    - simple rules -> translated English-ish text
    - complex rules -> raw rule expression
    """
    if not expr:
        return False

    expr = str(expr)

    complex_markers = [
        "abs(",
        "* ATRP_",
        "*ATRP_",
        "/SMA_",
        "/EMA_",
        "/VWMA_",
        "/HMA_",
    ]

    return any(marker in expr for marker in complex_markers)


def _translate_pct_b_rule(expr: str) -> str:
    """
    Translate canonical raw-fraction Bollinger %B rules into the same
    display-scale units shown in heatmap cells.

    Examples:
      pct_b < -0.20
          -> %B < -20

      pct_b >= -0.20 and pct_b < 0.10
          -> -20 <= %B < 10

      pct_b >= 0.10 and pct_b <= 0.90
          -> 10 <= %B <= 90

    Presentation-only: the thresholds are read from the rulebook expression
    and multiplied by 100 for display. No rule semantics are changed here.
    """
    if not expr:
        return ""

    import re

    text = str(expr).strip()

    def _display_threshold(raw_value: str) -> str:
        value = float(raw_value) * 100.0

        if np.isclose(value, round(value)):
            return str(int(round(value)))

        return f"{value:.2f}".rstrip("0").rstrip(".")

    number = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)"

    single = re.fullmatch(
        rf"pct_b\s*(<=|>=|<|>)\s*({number})",
        text,
    )

    if single:
        operator, raw_value = single.groups()

        display_value = _display_threshold(raw_value)

        display_operator = {
            "<": "<",
            "<=": "<=",
            ">": ">",
            ">=": ">=",
        }[operator]

        return f"%B {display_operator} {display_value}"

    compound = re.fullmatch(
        rf"pct_b\s*(<=|>=|<|>)\s*({number})"
        rf"\s+and\s+"
        rf"pct_b\s*(<=|>=|<|>)\s*({number})",
        text,
    )

    if compound:
        op1, raw1, op2, raw2 = compound.groups()

        value1 = _display_threshold(raw1)
        value2 = _display_threshold(raw2)

        # Canonical %B interval form:
        # pct_b >= lower and pct_b < upper
        # pct_b >= lower and pct_b <= upper
        if op1 in {">", ">="} and op2 in {"<", "<="}:
            lower_op = "<" if op1 == ">" else "<="
            upper_op = op2

            return (
                f"{value1} {lower_op} %B "
                f"{upper_op} {value2}"
            )

    # Fail safely: preserve the exact source expression if an unexpected
    # future %B rule shape is introduced.
    return text


def translate_rule_text(expr: str) -> str:
    """
    Lightweight adapter-side translation of common rule-expression patterns.

    This is presentation-only. It should improve readability without altering
    rule meaning. Unknown patterns fall back to the raw expression.
    """
    if not expr:
        return ""

    text = str(expr)

    simple_replacements = {
        "Close > ": "Price is above ",
        "Close < ": "Price is below ",
        "close > ": "Price is above ",
        "close < ": "Price is below ",

        # NOTE:
        # Do NOT translate '>= 0' / '<= 0' generically here.
        # Those replacements corrupt chained comparisons such as:
        #   -0.10 <= CMF_21 <= 0.10
        # by partially matching the second comparator.
        #
        # Keep slope thresholds raw for now as well; prettifying derived
        # suffix expressions belongs to a later pass.
        #
        # "_slope > 0": " is rising",
        # "_slope < 0": " is falling",

        "abs(Close/": "Price is close to ",
        "abs(close/": "Price is close to ",
    }

    for old, new in simple_replacements.items():
        text = text.replace(old, new)

    # Humanize root indicator tokens directly from the rule text, not only from
    # INDICATOR_DEFS keys. This catches cases like:
    #   RSI_10        -> RSI(10)
    #   SMA_100       -> SMA(100)
    #   EMA_13_13     -> EMA(13)
    #   MACD_12_26_9  -> MACD(12,26,9)
    import re

    # Direction-helper cleanup.
    #
    # These helpers default to 2 comparisons when the bars argument is
    # omitted, but some rules explicitly request a 1-period comparison:
    #
    #   rising_2bar(RSI(14))
    #       -> has risen across 2 consecutive moves: RSI(14)
    #
    #   rising_2bar(RSI(30), 1)
    #       -> has risen from the prior period: RSI(30)
    #
    # Handle negated helpers in the same pass so a substring replacement
    # cannot produce malformed wording such as "not_has risen ...".
    direction_helper_pattern = re.compile(
        r"\b"
        r"(not_)?"
        r"(rising|falling)_2bar"
        r"\(\s*"
        r"([^,()]+?)"
        r"\s*"
        r"(?:,\s*(\d+)\s*)?"
        r"\)"
    )

    def _direction_helper_repl(match: re.Match) -> str:
        is_negated = bool(match.group(1))
        direction = match.group(2)
        series_text = match.group(3).strip()
        explicit_bars = match.group(4)

        bars = int(explicit_bars) if explicit_bars is not None else 2

        if direction == "rising":
            verb = "risen"
        else:
            verb = "fallen"

        negation = " not" if is_negated else ""

        if bars == 1:
            return (
                f"has{negation} {verb} from the prior period: "
                f"{series_text}"
            )

        move_word = "move" if bars == 1 else "moves"
        return (
            f"has{negation} {verb} across "
            f"{bars} consecutive {move_word}: {series_text}"
        )

    text = direction_helper_pattern.sub(
        _direction_helper_repl,
        text,
    )

    token_pattern = re.compile(r"\b[A-Za-z][A-Za-z0-9]*_(?:\d+(?:\.\d+)?)(?:_(?:\d+(?:\.\d+)?))*\b")

    def _token_repl(match: re.Match) -> str:
        raw = match.group(0)
        return _humanize_indicator_token(raw)

    text = token_pattern.sub(_token_repl, text)

    # Keep ATRP display readable as a first-pass presentation alias.
    text = re.sub(r"\bATRP_(\d+(?:\.\d+)?)\b", r"ATR%(\1)", text)

    return text


# ----------------------------
# Indicator family / doc helpers (Phase III education UX)
# ----------------------------
def get_indicator_family(row_key: str) -> str:
    """
    Resolve a row key like EMA_20 or MACD_12_26_9 to an indicator family name.

    This is intentionally adapter-owned because row-key interpretation belongs
    with the adapter metadata layer, not the Streamlit layout layer.
    """
    if not row_key:
        return ""

    # Crossover rows must be resolved before generic EMA_/SMA_ prefix checks.
    # Otherwise EMA_9_X_EMA_21 would be treated as EMA and SMA crossover rows
    # would be treated as SMA.
    if row_key in {
        "EMA_9_X_EMA_21",
        "SMA_20_X_SMA_50",
        "SMA_50_X_SMA_200",
    }:
        return "Crossover"

    if row_key.startswith("EMA_"):
        return "EMA"
    if row_key.startswith("SMA_"):
        return "SMA"
    if row_key.startswith("VWMA_"):
        return "VWMA"
    if row_key.startswith("HMA_"):
        return "HMA"
    if row_key.startswith("RSI_"):
        return "RSI"
    if row_key.startswith("MACD_"):
        return "MACD"
    if row_key.startswith("STOCH_"):
        return "STOCH"
    if row_key.startswith("ROC_"):
        return "ROC"
    if row_key.startswith("WILLR_"):
        return "WILLR"
    if row_key.startswith("ADX_"):
        return "ADX"
    if row_key.startswith("ATR_"):
        return "ATR"
    if row_key.startswith("ATRP_"):
        return "ATR"
    if row_key.startswith("MFI_"):
        return "MFI"
    if row_key.startswith("CMF_"):
        return "CMF"
    if row_key.startswith("CCI_"):
        return "CCI"
    if row_key.startswith("UO_"):
        return "UO"
    if row_key.startswith("DPO_"):
        return "DPO"
    if row_key == "OBV" or row_key.startswith("OBV_"):
        return "OBV"
    if row_key.startswith("BullBearPower_"):
        return "BullBearPower"

    # Future-proofed even if currently deferred / out of scope
    if row_key.startswith("BB_") or row_key.startswith("BOLL_") or row_key.startswith("Bollinger"):
        return "Bollinger"

# In `get_indicator_family()` but not here (a/o 4/22/26)
#    if row_key.startswith("SMA_"):
#        return "SMA"
#    if row_key.startswith("ATR_"):
#        return "ATR"
#    if row_key.startswith("ATRP_"):
#        return "ATR"

#    # Future-proofed even if currently deferred / out of scope
#    if row_key.startswith("BB_") or row_key.startswith("BOLL_") or row_key.startswith("Bollinger"):
#        return "Bollinger"

    return row_key


def get_indicator_doc_slug(row_key: str) -> str:
    """
    Resolve the markdown documentation slug for a row key.

    Usually this matches the indicator family, but specialized semantic rows
    may route to their own long-form documentation.
    """
    row_key = str(row_key).strip()

    if row_key.startswith("BBP_DOWNSIDE_EXHAUSTION_"):
        return "BBP_DownsideExhaustion"

    return get_indicator_family(row_key)

# ----------------------------
# Contract adapter (pure)
# ----------------------------
# Shared display vocabulary for standalone Bandwidth and enhanced %B hover.
# Numeric, percentile, and rule semantics remain owned by the upstream producer.
_BOLLINGER_BW_STATE_DISPLAY = {
    "Very Compressed": "Very Narrow",
    "Compressed": "Narrow",
    "Normal": "Typical",
    "Expanded": "Wide",
    "Very Expanded": "Very Wide",
}


def _display_bollinger_bw_state(raw_state: Any, percentile: Any = None) -> str:
    """Return consistent historical Bandwidth State text for both hover types."""
    display = _BOLLINGER_BW_STATE_DISPLAY.get(raw_state, "Unavailable")
    if display == "Unavailable":
        return display
    try:
        rank = float(percentile)
    except (TypeError, ValueError, OverflowError):
        return display
    if not np.isfinite(rank) or not 0 <= rank <= 1:
        return display
    # Fractional percentile labels should read "2.1st", not "2.1th".
    rank_label = f"{rank * 100:.1f}"
    if rank_label.endswith(".0"):
        rank_label = rank_label[:-2]
    decimal_digit = int(rank_label[-1]) if "." in rank_label else 0
    if decimal_digit:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(decimal_digit, "th")
    else:
        whole = int(rank_label.split(".", 1)[0])
        suffix = (
            "th" if whole % 100 in (11, 12, 13)
            else {1: "st", 2: "nd", 3: "rd"}.get(whole % 10, "th")
        )
    return f"{display} ({rank_label}{suffix} percentile)"


def build_plotly_heatmap_inputs(
    *,
    rolling_payload: dict,
    indicator_keys: List[str],
    indicator_defs: Optional[Dict[str, Dict[str, str]]] = None,
    ohlcv_df: Optional[Any] = None,   # (for hover-only)
) -> PlotlyHeatmapInputs:
    """
    Convert the rolling heatmap “contract payload” into Plotly-ready matrices.

    Expected rolling_payload shape (minimum needed for v1):
      {
        "meta": {"ticker": str, "asof": "YYYY-MM-DD", "window_days": int},
        "dates": ["YYYY-MM-DD", ...],                 # x-axis
        "rows": {
          "<indicator_key>": {
            "display_name": str,
            "values": [float|None, ...],              # raw indicator values (text)
            "scores": [int|None, ...],                # -2..+2 preferred; drives colors
          },
          ...
        }
      }

    z uses scores (color), text uses values (display), customdata carries everything else.
    """
    defs = indicator_defs or INDICATOR_DEFS

    dates: List[str] = list(rolling_payload.get("dates", []))
    rows: Dict[str, dict] = dict(rolling_payload.get("rows", {}))
    extras = rolling_payload.get("extras") if isinstance(rolling_payload.get("extras"), dict) else {}
    price_block = extras.get("price") if isinstance(extras.get("price"), dict) else None
    raw_dates = dates
    x = [format_date_label(d) for d in raw_dates]

    # Date -> current price map for indicator-specific hover context
    price_values = list(price_block.get("values", [])) if isinstance(price_block, dict) else []
    if len(price_values) < len(raw_dates):
        price_values = price_values + [None] * (len(raw_dates) - len(price_values))
    price_by_date = dict(zip(raw_dates, price_values))

    def _normalize_hover_date_key(value: Any) -> str:
        """Return YYYY-MM-DD where possible for adapter-local date lookups."""
        try:
            return pd.Timestamp(value).strftime("%Y-%m-%d")
        except Exception:
            return str(value)[:10]

    def _lookup_hover_mapping(mapping: Dict[str, Any], date_value: Any, default: Any = None) -> Any:
        """Lookup adapter-local date maps using normalized and raw date keys."""
        normalized_key = _normalize_hover_date_key(date_value)
        if normalized_key in mapping:
            return mapping.get(normalized_key)

        raw_key = str(date_value)
        if raw_key in mapping:
            return mapping.get(raw_key)

        return default

    # Date -> OHLCV / computed-indicator row map for hover-only context.
    # This consumes already-computed indicator columns from ohlcv_df.
    # It does not create new score, signal, rule, or numeric-layer truth.
    ohlcv_by_date: Dict[str, Dict[str, Any]] = {}
    close_history_by_date: Dict[str, List[float]] = {}

    # Full trailing-close histories and SMA projection helper columns are
    # required only by crossover-event hover calculations. Avoid building
    # those structures for ordinary indicator rows such as RSI, CMF, STOCH,
    # MACD, and moving-average state rows.
    crossover_hover_row_keys = {
        "EMA_9_X_EMA_21",
        "SMA_20_X_SMA_50",
        "SMA_50_X_SMA_200",
    }
    needs_crossover_hover_context = any(
        str(indicator_key).strip() in crossover_hover_row_keys
        for indicator_key in indicator_keys
    )

    if ohlcv_df is not None:
        try:
            hover_df = ohlcv_df.copy().sort_index()

            # Hover-only support for next-bar SMA crossover projection.
            # These helper columns are not score truth, rule truth, or numeric-layer
            # outputs. They are adapter-local context derived from existing OHLCV.
            close_col = "Adj Close" if "Adj Close" in hover_df.columns else "Close"

            if (
                needs_crossover_hover_context
                and close_col in hover_df.columns
            ):
                close_series = pd.to_numeric(
                    hover_df[close_col],
                    errors="coerce",
                )

                # Keep enough trailing close history to simulate SMA crossover
                # behavior under a constant-close future-price assumption.
                # This work is intentionally limited to crossover-row requests.
                max_crossover_sma_len = 200
                raw_date_keys = [
                    str(idx_val)
                    for idx_val in hover_df.index
                ]
                normalized_date_keys = [
                    _normalize_hover_date_key(idx_val)
                    for idx_val in hover_df.index
                ]
                close_values = close_series.tolist()

                for pos, normalized_date_key in enumerate(
                    normalized_date_keys
                ):
                    start_pos = max(
                        0,
                        pos - max_crossover_sma_len + 1,
                    )
                    trailing_values = close_values[
                        start_pos : pos + 1
                    ]
                    trailing_history = [
                        float(value)
                        for value in trailing_values
                        if not _is_missing(value)
                    ]

                    close_history_by_date[
                        normalized_date_key
                    ] = trailing_history

                    raw_date_key = raw_date_keys[pos]
                    if raw_date_key != normalized_date_key:
                        close_history_by_date[
                            raw_date_key
                        ] = trailing_history

                for sma_len in (20, 50, 200):
                    hover_df[f"__SMA_SUM_{sma_len}"] = (
                        close_series
                        .rolling(
                            sma_len,
                            min_periods=sma_len,
                        )
                        .sum()
                    )
                    hover_df[f"__SMA_OLDEST_{sma_len}"] = (
                        close_series.shift(sma_len - 1)
                    )

            hover_df.index = hover_df.index.astype(str)
            hover_records = hover_df.to_dict(orient="index")
            ohlcv_by_date = {}

            for raw_date_key, row_dict in hover_records.items():
                normalized_date_key = _normalize_hover_date_key(raw_date_key)

                ohlcv_by_date[raw_date_key] = row_dict
                ohlcv_by_date[normalized_date_key] = row_dict

        except Exception:
            ohlcv_by_date = {}
            close_history_by_date = {}

    # MACD/ADX first-visible-date hover support.
    # Find the immediately preceding full-history OHLCV observation once.
    # This is display-only; no calculations, scoring, or acquisition.
    first_visible_prior_ohlcv: Dict[str, Any] = {}

    if (
        raw_dates
        and any(str(k).startswith(("MACD_", "ADX_", "ROC_")) for k in indicator_keys)
        and ohlcv_df is not None
    ):
        try:
            history_df = ohlcv_df.sort_index()
            first_date = pd.Timestamp(raw_dates[0]).normalize()
            history_dates = pd.to_datetime(history_df.index)
            if history_dates.tz is not None:
                history_dates = history_dates.tz_localize(None)

            prior_rows = history_df.loc[
                history_dates.normalize() < first_date
            ]
            if not prior_rows.empty:
                first_visible_prior_ohlcv = (
                    prior_rows.iloc[-1].to_dict()
                )
        except (TypeError, ValueError, AttributeError, KeyError):
            first_visible_prior_ohlcv = {}

    # Initialize variables
    row_keys: List[str] = []
    y: List[str] = []
    z: List[List[float]] = []
    text: List[List[str]] = []
    customdata: List[List[dict]] = []

    # -------------------------------------------------
    # Local rulebook lookup (presentation-only, adapter-owned)
    # -------------------------------------------------
    _rulebook_cache: Optional[dict] = None

    crossover_specs = {
        "EMA_9_X_EMA_21": {
            "ma_type": "EMA",
            "fast_col": "EMA_9",
            "slow_col": "EMA_21",
            "fast_label": "EMA(9)",
            "slow_label": "EMA(21)",
            "fast_len": 9,
            "slow_len": 21,
        },
        "SMA_20_X_SMA_50": {
            "ma_type": "SMA",
            "fast_col": "SMA_20",
            "slow_col": "SMA_50",
            "fast_label": "SMA(20)",
            "slow_label": "SMA(50)",
            "fast_len": 20,
            "slow_len": 50,
        },
        "SMA_50_X_SMA_200": {
            "ma_type": "SMA",
            "fast_col": "SMA_50",
            "slow_col": "SMA_200",
            "fast_label": "SMA(50)",
            "slow_label": "SMA(200)",
            "fast_len": 50,
            "slow_len": 200,
        },
    }

    CROSSOVER_MAX_REQUIRED_MOVE_PCT = 20.0
    CROSSOVER_MAX_ESTIMATED_DAYS = 60
    CROSSOVER_MAX_SIMULATION_BARS = 60

    def _is_crossover_key(indicator_key: str) -> bool:
        return indicator_key in crossover_specs

    def _to_float_or_none(value: Any) -> Optional[float]:
        if _is_missing(value):
            return None
        try:
            return float(value)
        except Exception:
            return None

    def _format_value_with_delta(
        *,
        label: str,
        curr_value: Any,
        prev_value: Any,
        decimals: int = 2,
        prefix: str = "",
    ) -> str:
        curr_float = _to_float_or_none(curr_value)
        if curr_float is None:
            return ""

        prev_float = _to_float_or_none(prev_value)
        delta_abs = None
        if prev_float is not None:
            delta_abs = curr_float - prev_float

        delta_pct = safe_pct_delta(curr_float, prev_float)

        suffix = ""
        if delta_abs is not None or delta_pct is not None:
            suffix = (
                f" ({format_signed_number(delta_abs, decimals=decimals)}"
                f"{f', {format_signed_percent(delta_pct, decimals=1)}' if delta_pct is not None else ''})"
            )

        return f"{label}: {prefix}{curr_float:,.{decimals}f}{suffix}"

    def _format_price_value(value: Any) -> str:
        value_float = _to_float_or_none(value)
        if value_float is None:
            return ""
        return f"${value_float:,.2f}"

    def _format_spread_pct_of_price_line(
        *,
        spread_value: Any,
        price_value: Any,
        prev_spread_value: Any,
        prev_price_value: Any,
    ) -> str:
        spread_float = _to_float_or_none(spread_value)
        price_float = _to_float_or_none(price_value)

        if spread_float is None or price_float is None or price_float <= 0:
            return ""

        spread_pct = (spread_float / price_float) * 100.0

        prev_spread_float = _to_float_or_none(prev_spread_value)
        prev_price_float = _to_float_or_none(prev_price_value)

        suffix = ""
        if (
            prev_spread_float is not None
            and prev_price_float is not None
            and prev_price_float > 0
        ):
            prev_spread_pct = (prev_spread_float / prev_price_float) * 100.0
            bps_delta = (spread_pct - prev_spread_pct) * 100.0
            suffix = f" ({bps_delta:+.0f} bps vs. prior day)"

        return f"Spread % of Price: {format_signed_percent(spread_pct, decimals=2)}{suffix}"

    def _format_ma_vs_price_line(
        *,
        label: str,
        ma_value: Any,
        price_value: Any,
    ) -> str:
        ma_float = _to_float_or_none(ma_value)
        price_float = _to_float_or_none(price_value)

        if ma_float is None:
            return ""

        suffix = ""
        if price_float is not None and price_float > 0:
            pct_vs_price = ((ma_float / price_float) - 1.0) * 100.0
            suffix = f" ({format_signed_percent(pct_vs_price, decimals=1)} vs. price)"

        return f"{label}: ${ma_float:,.2f}{suffix}"

    def _has_crossover_between(prev_spread: float, current_spread: float) -> bool:
        if prev_spread > 0 and current_spread <= 0:
            return True
        if prev_spread < 0 and current_spread >= 0:
            return True
        return False

    def _simulate_sma_constant_close_projection(
        *,
        spec: Dict[str, Any],
        close_history: List[float],
        current_price: Any,
        spread_value: Any,
    ) -> Tuple[Optional[int], Optional[float], Optional[str]]:
        """
        Simulate future SMA crossover timing under a constant-close assumption.

        Returns:
            projected bars to cross,
            projected MA cross level,
            reason when unavailable.

        This is hover-only projection metadata.
        """
        current_price_float = _to_float_or_none(current_price)
        spread_float = _to_float_or_none(spread_value)

        if current_price_float is None or current_price_float <= 0:
            return None, None, "current price unavailable"

        if spread_float is None:
            return None, None, "insufficient spread history"

        try:
            fast_len = int(spec.get("fast_len"))
            slow_len = int(spec.get("slow_len"))
        except Exception:
            return None, None, "invalid crossover parameters"

        if fast_len <= 0 or slow_len <= 0 or fast_len == slow_len:
            return None, None, "invalid crossover parameters"

        required_len = max(fast_len, slow_len)
        history = [
            float(value)
            for value in close_history
            if not _is_missing(value)
        ]

        if len(history) < required_len:
            return None, None, "insufficient close history"

        simulated_closes = list(history[-required_len:])
        prev_spread_float = spread_float

        if abs(prev_spread_float) <= 1e-12:
            current_level = sum(simulated_closes[-fast_len:]) / fast_len
            return 0, current_level, None

        for bars_ahead in range(1, CROSSOVER_MAX_SIMULATION_BARS + 1):
            simulated_closes.append(current_price_float)

            fast_ma = sum(simulated_closes[-fast_len:]) / fast_len
            slow_ma = sum(simulated_closes[-slow_len:]) / slow_len
            current_spread_float = fast_ma - slow_ma

            if _has_crossover_between(prev_spread_float, current_spread_float):
                projected_level = (fast_ma + slow_ma) / 2.0
                return bars_ahead, projected_level, None

            prev_spread_float = current_spread_float

        return (
            None,
            None,
            f"no cross within {CROSSOVER_MAX_SIMULATION_BARS} bars at current close",
        )

    def _simulate_ema_constant_close_projection(
        *,
        spec: Dict[str, Any],
        fast_value: Any,
        slow_value: Any,
        current_price: Any,
        spread_value: Any,
    ) -> Tuple[Optional[int], Optional[float], Optional[str]]:
        """
        Simulate future EMA crossover timing under a constant-close assumption.

        Returns:
            projected bars to cross,
            projected MA cross level,
            reason when unavailable.

        This is hover-only projection metadata.
        """
        fast_float = _to_float_or_none(fast_value)
        slow_float = _to_float_or_none(slow_value)
        current_price_float = _to_float_or_none(current_price)
        spread_float = _to_float_or_none(spread_value)

        if fast_float is None or slow_float is None:
            return None, None, "insufficient MA history"

        if current_price_float is None or current_price_float <= 0:
            return None, None, "current price unavailable"

        if spread_float is None:
            return None, None, "insufficient spread history"

        try:
            fast_len = int(spec.get("fast_len"))
            slow_len = int(spec.get("slow_len"))
        except Exception:
            return None, None, "invalid crossover parameters"

        if fast_len <= 0 or slow_len <= 0 or fast_len == slow_len:
            return None, None, "invalid crossover parameters"

        alpha_fast = 2.0 / (fast_len + 1.0)
        alpha_slow = 2.0 / (slow_len + 1.0)

        prev_spread_float = spread_float

        if abs(prev_spread_float) <= 1e-12:
            return 0, (fast_float + slow_float) / 2.0, None

        simulated_fast = fast_float
        simulated_slow = slow_float

        for bars_ahead in range(1, CROSSOVER_MAX_SIMULATION_BARS + 1):
            simulated_fast = (
                alpha_fast * current_price_float
                + (1.0 - alpha_fast) * simulated_fast
            )
            simulated_slow = (
                alpha_slow * current_price_float
                + (1.0 - alpha_slow) * simulated_slow
            )
            current_spread_float = simulated_fast - simulated_slow

            if _has_crossover_between(prev_spread_float, current_spread_float):
                projected_level = (simulated_fast + simulated_slow) / 2.0
                return bars_ahead, projected_level, None

            prev_spread_float = current_spread_float

        return (
            None,
            None,
            f"no cross within {CROSSOVER_MAX_SIMULATION_BARS} bars at current close",
        )

    def _build_constant_close_projection_lines(
        *,
        spec: Dict[str, Any],
        close_history: List[float],
        fast_value: Any,
        slow_value: Any,
        current_price: Any,
        spread_value: Any,
        event_value: Any,
    ) -> Tuple[str, str]:
        """
        Build hover lines for constant-close crossover simulation.

        This answers:
            If future closes stay at the current close, how many bars until
            the fast and slow moving averages cross?
        """
        current_price_float = _to_float_or_none(current_price)

        event_float = _to_float_or_none(event_value)
        if event_float is not None and abs(event_float) > 0.5:
            level_float = None
            fast_float = _to_float_or_none(fast_value)
            slow_float = _to_float_or_none(slow_value)
            if fast_float is not None and slow_float is not None:
                level_float = (fast_float + slow_float) / 2.0

            level_line = "Projected Cross Level: N/A - crossover event on this date"
            if level_float is not None:
                level_line = f"Projected Cross Level: ~${level_float:,.2f} - crossover event on this date"

            return (
                "Projected Bars to Cross: 0 trading days - crossover event on this date",
                level_line,
            )

        ma_type = str(spec.get("ma_type", "")).upper()

        if ma_type == "SMA":
            bars_to_cross, projected_level, reason = _simulate_sma_constant_close_projection(
                spec=spec,
                close_history=close_history,
                current_price=current_price,
                spread_value=spread_value,
            )
        elif ma_type == "EMA":
            bars_to_cross, projected_level, reason = _simulate_ema_constant_close_projection(
                spec=spec,
                fast_value=fast_value,
                slow_value=slow_value,
                current_price=current_price,
                spread_value=spread_value,
            )
        else:
            bars_to_cross, projected_level, reason = None, None, "unsupported crossover type"

        if bars_to_cross is None:
            return (
                f"Projected Bars to Cross: N/A - {reason}",
                "Projected Cross Level: N/A - no projected cross level",
            )

        day_word = "day" if bars_to_cross == 1 else "days"
        bars_line = (
            f"Projected Bars to Cross: {bars_to_cross} trading {day_word} "
            "- constant-close simulation"
        )

        if projected_level is None:
            level_line = "Projected Cross Level: N/A - no projected cross level"
        elif current_price_float is not None and current_price_float > 0:
            level_line = (
                f"Projected Cross Level: ~${projected_level:,.2f} "
                f"- assumes future closes stay near ${current_price_float:,.2f}"
            )
        else:
            level_line = f"Projected Cross Level: ~${projected_level:,.2f}"

        return bars_line, level_line
        
    def _days_between(date_a: Any, date_b: Any) -> Optional[int]:
        try:
            d0 = datetime.fromisoformat(str(date_a)[:10])
            d1 = datetime.fromisoformat(str(date_b)[:10])
            return abs((d0 - d1).days)
        except Exception:
            return None

    def _event_direction(value: Any) -> str:
        event_value = _to_float_or_none(value)
        if event_value is None:
            return "Insufficient data"
        if event_value > 0.5:
            return "Bullish crossover"
        if event_value < -0.5:
            return "Bearish crossover"
        return "No crossover event"

    def _days_since_last_crossover(values: List[Any], dates: List[Any], idx: int) -> Optional[int]:
        if idx < 0 or idx >= len(values) or idx >= len(dates):
            return None

        current_date = dates[idx]
        for prior_idx in range(idx, -1, -1):
            prior_value = _to_float_or_none(values[prior_idx])
            if prior_value is None:
                continue
            if abs(prior_value) > 0.5:
                return _days_between(current_date, dates[prior_idx])

        return None

    def _resolve_crossover_cross_type(
        *,
        event_value: Any,
        spread_value: Any,
    ) -> str:
        """
        Return the active/next crossover direction for hover display only.

        Event days use the event value directly. Non-event days infer the next
        possible cross direction from current spread:
          spread < 0 -> fast MA is below slow MA -> next cross is Bullish
          spread > 0 -> fast MA is above slow MA -> next cross is Bearish
        """
        event_float = _to_float_or_none(event_value)
        if event_float is not None:
            if event_float > 0.5:
                return "Bullish"
            if event_float < -0.5:
                return "Bearish"

        spread_float = _to_float_or_none(spread_value)
        if spread_float is None:
            return "N/A"
        if spread_float < 0:
            return "Bullish"
        if spread_float > 0:
            return "Bearish"
        return "At crossover boundary"

    def _calculate_sma_next_cross_required_price(
        *,
        current_row: Dict[str, Any],
        fast_len: Any,
        slow_len: Any,
    ) -> Tuple[Optional[float], Optional[str]]:
        """
        Return the next close required for next-bar SMA fast == SMA slow.

        Formula:
            SMA_fast_next = (fast_sum_current - fast_oldest + X) / fast_len
            SMA_slow_next = (slow_sum_current - slow_oldest + X) / slow_len

        Solving fast == slow:
            X = (fast_len * slow_sum_after_drop - slow_len * fast_sum_after_drop)
                / (slow_len - fast_len)

        This is hover-only projection metadata.
        """
        try:
            fast_len = int(fast_len)
            slow_len = int(slow_len)
        except Exception:
            return None, "invalid crossover parameters"

        if fast_len <= 0 or slow_len <= 0 or fast_len == slow_len:
            return None, "invalid crossover parameters"

        fast_sum = _to_float_or_none(current_row.get(f"__SMA_SUM_{fast_len}"))
        slow_sum = _to_float_or_none(current_row.get(f"__SMA_SUM_{slow_len}"))
        fast_oldest = _to_float_or_none(current_row.get(f"__SMA_OLDEST_{fast_len}"))
        slow_oldest = _to_float_or_none(current_row.get(f"__SMA_OLDEST_{slow_len}"))

        if (
            fast_sum is None
            or slow_sum is None
            or fast_oldest is None
            or slow_oldest is None
        ):
            return None, "insufficient MA history"

        fast_sum_after_drop = fast_sum - fast_oldest
        slow_sum_after_drop = slow_sum - slow_oldest

        denominator = slow_len - fast_len
        if denominator == 0:
            return None, "invalid crossover parameters"

        required_price = (
            (fast_len * slow_sum_after_drop)
            - (slow_len * fast_sum_after_drop)
        ) / denominator

        return required_price, None

    def _calculate_ema_next_cross_required_price(
        *,
        fast_value: Any,
        slow_value: Any,
        fast_len: Any,
        slow_len: Any,
    ) -> Tuple[Optional[float], Optional[str]]:
        """
        Return the next close required for next-bar EMA fast == EMA slow.

        Formula:
            EMA_fast_next = alpha_fast * X + (1 - alpha_fast) * EMA_fast_current
            EMA_slow_next = alpha_slow * X + (1 - alpha_slow) * EMA_slow_current

        Solving fast == slow:
            X = ((1 - alpha_slow) * slow_current
                 - (1 - alpha_fast) * fast_current)
                / (alpha_fast - alpha_slow)

        This is hover-only projection metadata.
        """
        fast_float = _to_float_or_none(fast_value)
        slow_float = _to_float_or_none(slow_value)

        if fast_float is None or slow_float is None:
            return None, "insufficient MA history"

        try:
            fast_len = int(fast_len)
            slow_len = int(slow_len)
        except Exception:
            return None, "invalid crossover parameters"

        if fast_len <= 0 or slow_len <= 0 or fast_len == slow_len:
            return None, "invalid crossover parameters"

        alpha_fast = 2.0 / (fast_len + 1.0)
        alpha_slow = 2.0 / (slow_len + 1.0)
        denominator = alpha_fast - alpha_slow

        if abs(denominator) <= 1e-12:
            return None, "invalid crossover parameters"

        required_price = (
            ((1.0 - alpha_slow) * slow_float)
            - ((1.0 - alpha_fast) * fast_float)
        ) / denominator

        return required_price, None

    def _calculate_next_cross_required_price(
        *,
        spec: Dict[str, Any],
        current_row: Dict[str, Any],
        fast_value: Any,
        slow_value: Any,
    ) -> Tuple[Optional[float], Optional[str]]:
        """Route required-price calculation by crossover MA type."""
        ma_type = str(spec.get("ma_type", "")).upper()
        fast_len = spec.get("fast_len")
        slow_len = spec.get("slow_len")

        if ma_type == "SMA":
            return _calculate_sma_next_cross_required_price(
                current_row=current_row,
                fast_len=fast_len,
                slow_len=slow_len,
            )

        if ma_type == "EMA":
            return _calculate_ema_next_cross_required_price(
                fast_value=fast_value,
                slow_value=slow_value,
                fast_len=fast_len,
                slow_len=slow_len,
            )

        return None, "unsupported crossover type"

    def _estimate_days_to_cross_line(
        *,
        spread_value: Any,
        prev_spread_value: Any,
    ) -> str:
        """
        Estimate days to cross using one-day spread velocity.

        This is intentionally labeled as a naive spread-velocity estimate.
        It is not a model, not a score, and not a trading forecast.
        """
        spread_float = _to_float_or_none(spread_value)
        prev_spread_float = _to_float_or_none(prev_spread_value)

        if spread_float is None or prev_spread_float is None:
            return "Estimated Days to Cross: N/A - insufficient spread history"

        if abs(spread_float) <= 1e-12:
            return "Estimated Days to Cross: 0 trading days - at crossover boundary"

        spread_delta = spread_float - prev_spread_float

        if abs(spread_delta) <= 1e-12:
            return "Estimated Days to Cross: N/A - spread is flat"

        # To move toward a bullish cross, negative spread must rise toward 0.
        if spread_float < 0 and spread_delta <= 0:
            return "Estimated Days to Cross: N/A - spread is widening"

        # To move toward a bearish cross, positive spread must fall toward 0.
        if spread_float > 0 and spread_delta >= 0:
            return "Estimated Days to Cross: N/A - spread is widening"

        estimated_days = int(np.ceil(abs(spread_float) / abs(spread_delta)))

        if estimated_days > CROSSOVER_MAX_ESTIMATED_DAYS:
            return (
                "Estimated Days to Cross: N/A - estimate exceeds "
                f"{CROSSOVER_MAX_ESTIMATED_DAYS} trading days"
            )

        day_word = "day" if estimated_days == 1 else "days"
        return (
            f"Estimated Days to Cross: {estimated_days} trading {day_word} "
            "- naive spread-velocity estimate"
        )

    def _build_crossover_projection_lines(
        *,
        spec: Dict[str, Any],
        current_row: Dict[str, Any],
        fast_value: Any,
        slow_value: Any,
        current_price: Any,
        event_value: Any,
        spread_value: Any,
        prev_spread_value: Any,
    ) -> Tuple[str, str, str]:
        """
        Build guarded projection lines for crossover hover display.

        Fields:
            Required Price for Cross
            Required Move
            Estimated Days to Cross

        All outputs are display-only hover metadata.
        """
        event_float = _to_float_or_none(event_value)
        if event_float is not None and abs(event_float) > 0.5:
            return (
                "Price Needed to Force Cross: Already crossed on this date",
                "Required Move: N/A - crossover event already occurred",
                "Estimated Days to Cross: 0 trading days - crossover event on this date",
            )

        required_price, reason = _calculate_next_cross_required_price(
            spec=spec,
            current_row=current_row,
            fast_value=fast_value,
            slow_value=slow_value,
        )

        estimated_days_line = _estimate_days_to_cross_line(
            spread_value=spread_value,
            prev_spread_value=prev_spread_value,
        )

        if reason:
            return (
                f"Price Needed to Force Cross: N/A - {reason}",
                f"Required Move: N/A - {reason}",
                estimated_days_line,
            )

        required_price_float = _to_float_or_none(required_price)
        if required_price_float is None:
            return (
                "Price Needed to Force Cross: N/A - insufficient MA history",
                "Required Move: N/A - insufficient MA history",
                estimated_days_line,
            )

        if required_price_float <= 0:
            return (
                "Price Needed to Force Cross: N/A - required price is not positive",
                "Required Move: N/A - required price is not positive",
                estimated_days_line,
            )

        current_price_float = _to_float_or_none(current_price)
        required_price_line = f"Price Needed to Force Cross: ${required_price_float:,.2f}"

        if current_price_float is None or current_price_float <= 0:
            return (
                required_price_line,
                "Required Move: N/A - current price unavailable",
                estimated_days_line,
            )

        required_move_abs = required_price_float - current_price_float
        required_move_pct = ((required_price_float / current_price_float) - 1.0) * 100.0

        guard_suffix = ""
        if abs(required_move_pct) > CROSSOVER_MAX_REQUIRED_MOVE_PCT:
            guard_suffix = " - impractical one-day trigger"

        required_move_line = (
            "Required Move: "
            f"{format_signed_number(required_move_abs, decimals=2)} "
            f"({format_signed_percent(required_move_pct, decimals=1)})"
            f"{guard_suffix}"
        )

        if guard_suffix:
            required_price_line = f"{required_price_line}{guard_suffix}"

        return required_price_line, required_move_line, estimated_days_line

    def _load_rulebook() -> dict:
        nonlocal _rulebook_cache
        if _rulebook_cache is not None:
            return _rulebook_cache

        try:
            import json
            from pathlib import Path

            candidate_paths = [
                Path("master_rules_normalized.json"),
                Path("src/config/master_rules_normalized.json"),
            ]
            for p in candidate_paths:
                if p.exists():
                    with p.open("r", encoding="utf-8") as f:
                        _rulebook_cache = json.load(f)
                    return _rulebook_cache
        except Exception:
            pass

        _rulebook_cache = {}
        return _rulebook_cache

    def _rulebook_indicator_name(indicator_key: str) -> Optional[str]:
        """
        Map a row key like RSI_14 / STOCH_14_3_3 to the rulebook indicator family.
        """
        if indicator_key.startswith("RSI_"):
            return "RSI"
        if indicator_key.startswith("MACD_"):
            return "MACD"
        if indicator_key.startswith("STOCH_"):
            return "Stochastic"
        if indicator_key.startswith("ROC_"):
            return "ROC"
        if indicator_key.startswith("WILLR_"):
            return "Williams_R"
        if indicator_key.startswith("ADX_"):
            return "ADX"
        if indicator_key.startswith("MFI_"):
            return "MFI"
        if indicator_key.startswith("CMF_"):
            return "CMF"
        if indicator_key == "OBV" or indicator_key.startswith("OBV"):
            return "OBV"
        if _is_crossover_key(indicator_key):
            return "Crossover"
        if indicator_key.startswith("EMA_"):
            return "EMA"
        if indicator_key.startswith("SMA_"):
            return "SMA"
        if indicator_key.startswith("HMA_"):
            return "HMA"
        if indicator_key.startswith("CCI_"):
            return "CCI"
        if indicator_key.startswith("UO_"):
            return "Ultimate_Oscillator"
        if indicator_key.startswith("BBP_DOWNSIDE_EXHAUSTION_"):
            return "BBP_Downside_Exhaustion"
        if indicator_key.startswith("BullBearPower_"):
            return "BullBearPower"
        if indicator_key.startswith("VWMA_"):
            return "VWMA"
        if indicator_key.startswith("ATR_"):
            return "ATR"
        if indicator_key.startswith("BB_PCT_B") or indicator_key.startswith("BB_BW"):
            return "Bollinger"
        if indicator_key.startswith("DPO_"):
            return "DPO"
        return None

    def _rulebook_param_key(indicator_key: str) -> Optional[str]:
        """
        Extract the param portion from a row key.
        Examples:
          RSI_14 -> 14
          MACD_12_26_9 -> 12_26_9
          OBV -> 0
        """
        if indicator_key == "OBV":
            return "0"
        if _is_crossover_key(indicator_key):
            return indicator_key
        # Explicit Bollinger display-row mappings
        if indicator_key == "BB_PCT_B_ST" or indicator_key == "BB_BW_ST":
            return "10_1.5"
        if indicator_key == "BB_PCT_B" or indicator_key == "BB_BW":
            return "20_2.0"
        if indicator_key == "BB_PCT_B_LT" or indicator_key == "BB_BW_LT":
            return "50_2.5"
        if indicator_key.startswith("BBP_DOWNSIDE_EXHAUSTION_"):
            return indicator_key.rsplit("_", 1)[1]
        if "_" not in indicator_key:
            return None
        return indicator_key.split("_", 1)[1]

    def _find_rule_block(indicator_key: str, score: Any) -> tuple[str, str, str, dict]:
        """
        Return (rule_expr, rule_notes, rule_text, all_state_rules) for the row.
        Presentation-only. Falls back cleanly on misses.
        """
        rule_state = score_to_rule_key(score)
        if not rule_state:
            return "", "", "", {}

        ind_name = _rulebook_indicator_name(indicator_key)
        param_key = _rulebook_param_key(indicator_key)
        if not ind_name or not param_key:
            return "", "", "", {}

        rules = _load_rulebook()
        categories = rules.get("categories", {}) if isinstance(rules, dict) else {}

        for _cat_name, indicators in categories.items():
            if not isinstance(indicators, dict):
                continue
            ind_block = indicators.get(ind_name)
            if not isinstance(ind_block, dict):
                continue

            feature_scopes = ind_block.get("feature_scopes", {})
            heatmap_scope = feature_scopes.get("heatmap", {}) if isinstance(feature_scopes, dict) else {}
            rule_block = heatmap_scope.get(param_key)
            if not isinstance(rule_block, dict):
                continue

            rule_expr = str(rule_block.get(rule_state, "") or "")
            rule_notes = str(rule_block.get("notes", "") or "")

            if rule_expr:
                if indicator_key.startswith("BB_PCT_B"):
                    # %B is stored/rule-scored in raw fractional units but
                    # displayed to users on a ×100 scale. Translate directly
                    # from the rulebook expression so hover thresholds match
                    # the displayed %B value without duplicating rule truth.
                    rule_text = _translate_pct_b_rule(rule_expr)

                elif should_fallback_to_raw_rule(rule_expr):
                    # Keep complex expressions raw to preserve readability and accuracy.
                    # Token normalization / helper cleanup will still be handled in the
                    # translator path for simpler rules only.
                    rule_text = rule_expr

                else:
                    rule_text = translate_rule_text(rule_expr)
            else:
                rule_text = ""

            return rule_expr, rule_notes, rule_text, {
                k: str(rule_block.get(k, "") or "")
                for k in ("strong_buy", "buy", "neutral", "sell", "strong_sell")
            }

        return "", "", "", {}

    # ----------------------------
    # Phase III (UI-only): Display-Only Price row
    # ----------------------------
    if price_block and isinstance(price_block.get("values"), list):
        price_vals = price_block.get("values", [])
        if len(price_vals) == len(raw_dates):
            row_keys.append("__PRICE__")
            y.append("Price")

            z_row = [float("nan")] * len(raw_dates)
            text_row = []
            cd_row = []

            # ----------------------------------------
            # Optional OHLCV context (hover-only)
            # ----------------------------------------
            volume_series = {}
            volume_5d_avg = {}
            volume_10d_avg = {}
            volume_3m_avg = {}

            if ohlcv_df is not None:
                try:
                    df = ohlcv_df.copy()
                    df = df.sort_index()

                    # Normalize index to string YYYY-MM-DD
                    df.index = df.index.astype(str)

                    if "Volume" in df.columns:
                        volume_series = df["Volume"].to_dict()
                        volume_5d_avg = (
                            df["Volume"]
                            .rolling(5)
                            .mean()
                            .to_dict()
                        )
                        volume_10d_avg = (
                            df["Volume"]
                            .rolling(10)
                            .mean()
                            .to_dict()
                        )
                        volume_3m_avg = (
                            df["Volume"]
                            .rolling(63)
                            .mean()
                            .to_dict()
                        )
                except Exception:
                    volume_series = {}
                    volume_5d_avg = {}
                    volume_10d_avg = {}
                    volume_3m_avg = {}

            def _format_volume_vs_avg_line(label: str, vol_value: Any, avg_value: Any) -> str:
                """Return a preformatted Price-row volume-vs-average hover line."""
                if _is_missing(vol_value) or _is_missing(avg_value):
                    return ""

                try:
                    avg_float = float(avg_value)
                    if avg_float == 0:
                        return ""

                    rel_pct = ((float(vol_value) - avg_float) / avg_float) * 100.0
                    return (
                        f"Volume vs {label}: {format_signed_percent(rel_pct, decimals=1)} "
                        f"({_abbr(avg_float)})<br>"
                    )
                except Exception:
                    return ""

            for idx, (d_raw, v) in enumerate(zip(raw_dates, price_vals)):
                prev_v = price_vals[idx - 1] if idx > 0 else None

                if idx == 0 and first_visible_prior_ohlcv:
                    price_column = (
                        "Adj Close"
                        if "Adj Close" in first_visible_prior_ohlcv
                        else "Close"
                    )
                    prior_price = first_visible_prior_ohlcv.get(
                        price_column
                    )
                    if not _is_missing(prior_price):
                        prev_v = prior_price

                # ----------------------------
                # Value + formatting
                # ----------------------------
                if v is None:
                    text_row.append("")
                else:
                    try:
                        text_row.append(f"${float(v):,.2f}")
                    except Exception:
                        text_row.append("")

                formatted_value = format_hover_value("__PRICE__", v)

                # ----------------------------
                # Delta calculations
                # ----------------------------
                delta_abs = None
                if not _is_missing(v) and not _is_missing(prev_v):
                    try:
                        delta_abs = float(v) - float(prev_v)
                    except Exception:
                        delta_abs = None

                delta_pct = safe_pct_delta(v, prev_v)

                # ----------------------------
                # Volume metrics
                # ----------------------------
                vol = volume_series.get(d_raw)
                vol_5d_avg = volume_5d_avg.get(d_raw)
                vol_10d_avg = volume_10d_avg.get(d_raw)
                vol_3m_avg = volume_3m_avg.get(d_raw)

                vol_5d_rel = None
                if vol is not None and vol_5d_avg not in (None, 0):
                    try:
                        vol_5d_rel = ((float(vol) - float(vol_5d_avg)) / float(vol_5d_avg)) * 100.0
                    except Exception:
                        vol_5d_rel = None

                vol_10d_rel = None
                if vol is not None and vol_10d_avg not in (None, 0):
                    try:
                        vol_10d_rel = ((float(vol) - float(vol_10d_avg)) / float(vol_10d_avg)) * 100.0
                    except Exception:
                        vol_10d_rel = None

                vol_3m_rel = None
                if vol is not None and vol_3m_avg not in (None, 0):
                    try:
                        vol_3m_rel = ((float(vol) - float(vol_3m_avg)) / float(vol_3m_avg)) * 100.0
                    except Exception:
                        vol_3m_rel = None

                # ----------------------------
                # Preformatted hover fragments (Price-row)
                # ----------------------------
                delta_abs_fmt = format_signed_number(delta_abs, decimals=2)
                delta_pct_suffix = f" ({format_signed_percent(delta_pct, decimals=2)})" if delta_pct is not None else ""

                volume_block = ""
                if not _is_missing(vol):
                    volume_block = f"Volume: {_abbr(float(vol))}<br>"

                volume_vs_avg_block = (
                    _format_volume_vs_avg_line("5D", vol, vol_5d_avg)
                    + _format_volume_vs_avg_line("10D", vol, vol_10d_avg)
                    + _format_volume_vs_avg_line("3M", vol, vol_3m_avg)
                )

                # price row stays display-only / non-semantic
                trend_line = ""
                signal_line = ""
                rule_block = ""
                notes_block = ""
                definition_block = ""
                how_to_read_block = ""

                # ----------------------------
                # Customdata enrichment ('Price'-row)
                # ----------------------------
                cd_row.append(
                    {
                        "indicator_key": "__PRICE__",
                        "display_name": "Price",   # To get rid of "Price" "display_name": "",
                        "date": d_raw,
                        "raw_value": v,
                        "formatted_value": formatted_value,
                        "score": None,
                        "score_label": "",
                        "delta_abs": delta_abs,
                        "delta_pct": delta_pct,
                        "trend": "",

                        # volume metrics
                        "volume": vol,
                        "volume_5d_avg": vol_5d_avg,
                        "volume_10d_avg": vol_10d_avg,
                        "volume_3m_avg": vol_3m_avg,
                        "volume_vs_5d_avg_pct": vol_5d_rel,
                        "volume_vs_10d_avg_pct": vol_10d_rel,
                        "volume_vs_3m_avg_pct": vol_3m_rel,


                        # Custom indicator-specific content
                        "macd_context_block": "",
                        "macd_interpretation_block": "",
                        "adx_context_block": "",
                        "adx_di_crossover": None,
                        "adx_crossover_block": "",
                        "adx_visual_divergence": None,
                        "adx_visual_spread_style": None,
                        "adx_visual_divergence_block": "",
                        "adx_visual_spread_block": "",
                        "adx_interpretation_block": "",
                        "stoch_context_block": "",
                        "cmf_context_block": "",
                        "cmf_interpretation_block": "",
                        "bullbear_context_block": "",
                        "dpo_context_block": "",
                        "band_context_block": "",
                        "bb_bw_context_block": "",
                        "ma_context_block": "",
                        "crossover_context_block": "",
                        "crossover_summary_block": "",
                        "vwma_post_signal_block": "",
                        "hma_post_signal_block": "",
                        "hma_context_interpretation_block": "",
                        "cci_context_block": "",
                        "cci_interpretation_block": "",
                        "uo_context_block": "",
                        "uo_semantic_state": None,
                        "uo_divergence_direction": None,
                        "uo_centerline_crossover": None,
                        "bbp_exhaustion_context_block": "",

                        # no rule semantics
                        "rule_expr": "",
                        "rule_notes": "",
                        "rule_text": "",

                        # no educational text for price row
                        "definition": "",
                        "how_to_read": "",

                        # preformatted hover fields
                        "delta_abs_fmt": delta_abs_fmt,
                        "delta_pct_suffix": delta_pct_suffix,
                        "delta_line": f"Δ vs prior day: {delta_abs_fmt}{delta_pct_suffix}<br>",
                        "trend_line": trend_line,
                        "alignment_line": "",
                        "roc_rvol_block": "",
                        "roc_event_block": "",
                        "roc_standing_block": "",
                        "roc_interpretation_block": "",
                        "roc_value_line": "",
                        "mfi_value_line": "",
                        "mfi_event_block": "",
                        "mfi_standing_block": "",
                        "mfi_volume_activity_block": "",
                        "mfi_interpretation_block": "",
                        "signal_line": signal_line,
                        "rule_block": rule_block,
                        "notes_block": notes_block,
                        "definition_block": definition_block,
                        "how_to_read_block": how_to_read_block,
                        "volume_block": volume_block,
                        "volume_vs_avg_block": volume_vs_avg_block,

                        "meta": rolling_payload.get("meta", {}),
                    }
                )

            z.append(z_row)
            text.append(text_row)
            customdata.append(cd_row)

    for key in indicator_keys:
        row = rows.get(key) or {}

        # display reader-friendly TI names
        row_display = row.get("display_name")
        defs_display = defs.get(key, {}).get("display_name")

        # Prefer payload label unless it looks like a raw indicator key (e.g., "RSI_14").
        if row_display and defs_display and row_display.strip() == key:
            display_name = defs_display
        else:
            display_name = row_display or defs_display or key

        values = list(row.get("values", []))
        scores = list(row.get("scores", []))
        row_extras = list(row.get("extras", []))

        # Normalize lengths (defensive)
        if len(values) < len(x):
            values = values + [None] * (len(x) - len(values))
        if len(scores) < len(x):
            scores = scores + [None] * (len(x) - len(scores))
        if len(row_extras) < len(x):
            row_extras = row_extras + [{}] * (len(x) - len(row_extras))

        row_keys.append(key)
        y.append(display_name)

        z_row: List[float] = []
        text_row: List[str] = []
        cd_row: List[dict] = []

        for idx, (d_raw, v, s, extra_map) in enumerate(zip(raw_dates, values, scores, row_extras)):
            prev_v = values[idx - 1] if idx > 0 else None
            prev_extra_map = row_extras[idx - 1] if idx > 0 else {}

            # CMF predecessors come from full history, not the visible window.
            if key.startswith("CMF_") and isinstance(extra_map, dict):
                true_prior = extra_map.get("cmf_prior_value")
                if not _is_missing(true_prior):
                    try:
                        if np.isfinite(float(true_prior)):
                            prev_v = float(true_prior)
                    except (TypeError, ValueError, OverflowError):
                        pass

            # ROC's predecessor comes from full history, including when the
            # preceding session is outside the visible heatmap window.
            if key.startswith("ROC_") and isinstance(extra_map, dict):
                true_prior = _to_float_or_none(extra_map.get("roc_prior_value"))
                if true_prior is not None:
                    prev_v = true_prior

            # Bollinger %B delta/trend must use the real chronological
            # predecessor, including on the first visible heatmap date.
            if key.startswith("BB_PCT_B") and isinstance(extra_map, dict):
                true_prior = _to_float_or_none(
                    extra_map.get("bb_pct_b_prior_value")
                )
                if true_prior is not None:
                    prev_v = true_prior

            # ADX: true chronological predecessor may predate visible dates.
            if key.startswith("ADX_") and idx == 0 and first_visible_prior_ohlcv:
                prior_adx = _to_float_or_none(first_visible_prior_ohlcv.get(key))
                if prior_adx is not None:
                    prev_v = prior_adx

            # MACD's first displayed observation may have a valid historical
            # predecessor outside the visible window. Use the upstream
            # full-history histogram only for that first displayed date.
            # Other indicators retain their existing visible-window behavior.
            if (
                key.startswith("MACD_")
                and idx == 0
                and isinstance(extra_map, dict)
            ):
                prior_histogram = extra_map.get("macd_prior_macd_hist")
                if not _is_missing(prior_histogram):
                    prev_v = prior_histogram

            delta_abs = None
            if not _is_missing(v) and not _is_missing(prev_v):
                try:
                    delta_abs = float(v) - float(prev_v)
                except Exception:
                    delta_abs = None

            delta_pct = safe_pct_delta(v, prev_v)
            trend = infer_trend(v, prev_v)

            # MACD signal-line crossover event, display-only.
            # Histogram = MACD Line - Signal Line.
            # Full-history predecessor is already resolved for the first
            # visible MACD date above.
            macd_signal_crossover = None
            if (
                key.startswith("MACD_")
                and not _is_missing(v)
                and not _is_missing(prev_v)
            ):
                current_hist = float(v)
                previous_hist = float(prev_v)

                if previous_hist <= 0.0 and current_hist > 0.0:
                    macd_signal_crossover = "Bullish"
                elif previous_hist >= 0.0 and current_hist < 0.0:
                    macd_signal_crossover = "Bearish"

            # STOCH K/D event truth is supplied upstream from full history.
            # A predecessor outside the displayed window is still eligible.
            stoch_kd_crossover_value = None
            if key.startswith("STOCH_") and isinstance(extra_map, dict):
                upstream_cross = extra_map.get("stoch_kd_crossover")
                if upstream_cross in ("Bullish", "Bearish"):
                    stoch_kd_crossover_value = upstream_cross
                if idx == 0 and not _is_missing(extra_map.get("stoch_prior_k")):
                    prev_v = extra_map["stoch_prior_k"]
                    # Preserve the pre-existing opening fields' correct delta.
                    delta_abs = float(v) - float(prev_v) if not _is_missing(v) else None
                    delta_pct = safe_pct_delta(v, prev_v)
                    trend = infer_trend(v, prev_v)

            # ROC-only display context. Numeric truth remains in canonical
            # fractional ROC units; these fields are derived for hover only.
            alignment_line = ""

            formatted_value = format_hover_value(key, v)
            score_label = score_to_label(s)

            # Preserve the canonical engine label in score_label. Primary BBP
            # and BBP Downside Exhaustion each use their own display vocabulary
            # because neither score represents the generic Buy/Sell labels.
            if key.startswith("BullBearPower_"):
                signal_display_label = score_to_bbp_signal_label(s)
            elif key.startswith("BBP_DOWNSIDE_EXHAUSTION_"):
                signal_display_label = (
                    score_to_bbp_exhaustion_signal_label(s)
                )
            elif (
                key.startswith("UO_")
                and isinstance(extra_map, dict)
            ):
                uo_signal_state = extra_map.get(
                    "uo_semantic_state"
                )

                uo_signal_labels = {
                    "Bullish Confirmed": "Bullish Confirmed",
                    "Bullish Watch": "Bullish Setup (Watch)",
                    "Bullish Divergence": (
                        "Bullish Setup (Divergence)"
                    ),
                    "No Active Setup": "No Active Setup",
                    "Bearish Watch": "Bearish Setup (Watch)",
                    "Bearish Divergence": (
                        "Bearish Setup (Divergence)"
                    ),
                    "Bearish Confirmed": "Bearish Confirmed",
                }

                signal_display_label = (
                    uo_signal_labels.get(
                        str(uo_signal_state),
                        score_label,
                    )
                )
            else:
                signal_display_label = score_label

            rule_expr, rule_notes, rule_text, all_state_rules = _find_rule_block(key, s)

            # Only override HMA prose when the entire active five-state rule set
            # matches the reviewed specification; Neutral has an empty rule.
            hma_curated_rule_valid = False
            if key.startswith("HMA_") and not _is_missing(s):
                try:
                    hma_period = int(key.split("_", 1)[1])
                except (ValueError, IndexError):
                    hma_period = None
                hma_rule_key = score_to_rule_key(s)
                if hma_period is not None and hma_rule_key:
                    hma_curated = get_hma_rule_explanation(
                        hma_period, hma_rule_key, all_state_rules
                    )
                    if hma_curated:
                        rule_text = hma_curated
                        hma_curated_rule_valid = True

            # MFI: explain only when the value, score, and full active five-state
            # rule set agree. Never substitute a stale explanation on mismatch.
            if key.startswith("MFI_"):
                try:
                    mfi_period = int(key.split("_", 1)[1])
                except (ValueError, IndexError):
                    mfi_period = -1
                mfi_rule = get_mfi_rule_explanation(
                    mfi_period, score_to_rule_key(s), s, all_state_rules, v
                )
                rule_text = mfi_rule or ""

            # BB_BW keeps canonical Neutral / 0. The companion %B rule is
            # independently verified before it can be displayed as context.
            # Rule Notes come from the same horizon's existing rulebook entry.
            if key.startswith("BB_BW"):
                rule_expr = ""
                rule_text = ""

            definition = defs.get(key, {}).get("definition", "")
            how_to_read = defs.get(key, {}).get("how_to_read", "")

            macd_context_block = ""
            macd_interpretation_block = ""
            stoch_context_block = ""
            stoch_divergence_value = None
            stoch_divergence_evidence = {}
            cmf_context_block = ""
            cmf_interpretation_block = ""
            cmf_easing_marker = ""
            bullbear_context_block = ""
            bbp_context_interpretation_block = ""
            bbp_exhaustion_context_block = ""
            elder_ray_setup_value = None
            elder_ray_divergence_value = None

            cci_context_block = ""
            cci_interpretation_block = ""
            cci_divergence_value = None
            cci_zero_line_crossover_value = None

            # UO context-only display fields.
            # Semantic/event truth is derived upstream in technical.py.
            uo_context_block = ""
            uo_semantic_state_value = None
            uo_divergence_direction_value = None
            uo_centerline_crossover_value = None

            dpo_context_block = ""
            band_context_block = ""
            bb_bw_context_block = ""
            bb_pct_b_post_rule_block = ""
            ma_context_block = ""
            vwma_post_signal_block = ""
            vwma_context_interpretation_block = ""

            # HMA context-only display fields.
            # Semantic truth is derived upstream in technical.py.
            hma_post_signal_block = ""
            hma_context_interpretation_block = ""
            hma_turn_value = None
            hma_trend_context_value = None
            hma_turn_context_value = None

            vwma_volume_extreme_event_value = None
            adx_context_block = ""
            adx_crossover_block = ""
            adx_interpretation_block = ""
            adx_di_crossover = None
            adx_visual_divergence = None
            adx_visual_spread_style = None
            adx_visual_divergence_block = ""
            adx_visual_spread_block = ""
            crossover_context_block = ""
            crossover_summary_block = ""
            crossover_cell_text = ""
            crossover_spread = None

            # CCI:
            # Consume upstream-derived context only. Divergence and zero-line
            # crossover truth are computed in technical.py and transported through
            # the rolling payload extras. The adapter owns display formatting only.
            if (
                key.startswith("CCI_")
                and isinstance(extra_map, dict)
            ):
                cci_divergence = extra_map.get(
                    "cci_divergence"
                )
                cci_zero_line_crossover = extra_map.get(
                    "cci_zero_line_crossover"
                )

                if cci_divergence in {
                    "Bullish",
                    "Bearish",
                    "None",
                }:
                    cci_divergence_value = cci_divergence

                if cci_zero_line_crossover in {
                    "Uptrend Bias",
                    "Downtrend Bias",
                    "None",
                }:
                    cci_zero_line_crossover_value = (
                        cci_zero_line_crossover
                    )

                cci_context_lines = []

                if cci_divergence_value is not None:
                    cci_context_lines.append(
                        f"CCI Divergence: "
                        f"{cci_divergence_value}"
                    )

                if cci_zero_line_crossover_value is not None:
                    cci_context_lines.append(
                        f"CCI Zero-Line Crossover: "
                        f"{cci_zero_line_crossover_value}"
                    )

                if cci_context_lines:
                    cci_context_block = (
                        "<br>".join(cci_context_lines)
                        + "<br>"
                    )

            # UO:
            # Consume upstream staged-reversal and pressure context only.
            # Pivot, divergence, confirmation, expiry, and score truth are
            # computed upstream in technical.py. This adapter formats them only.
            if (
                key.startswith("UO_")
                and isinstance(extra_map, dict)
            ):
                uo_semantic_state = extra_map.get(
                    "uo_semantic_state"
                )
                uo_zone = extra_map.get(
                    "uo_zone"
                )
                uo_divergence_direction = extra_map.get(
                    "uo_divergence_direction"
                )
                uo_confirmation_status = extra_map.get(
                    "uo_confirmation_status"
                )
                uo_confirmation_level = extra_map.get(
                    "uo_confirmation_level"
                )
                uo_confirmation_event_date = extra_map.get(
                    "uo_confirmation_event_date"
                )
                uo_confirmation_sessions_remaining = extra_map.get(
                    "uo_confirmation_sessions_remaining"
                )
                uo_prior_pivot_date = extra_map.get(
                    "uo_prior_pivot_date"
                )
                uo_current_pivot_date = extra_map.get(
                    "uo_current_pivot_date"
                )
                uo_divergence_event_date = extra_map.get(
                    "uo_divergence_event_date"
                )
                uo_prior_price_pivot = extra_map.get(
                    "uo_prior_price_pivot"
                )
                uo_current_price_pivot = extra_map.get(
                    "uo_current_price_pivot"
                )
                uo_prior_uo_pivot = extra_map.get(
                    "uo_prior_uo_pivot"
                )
                uo_current_uo_pivot = extra_map.get(
                    "uo_current_uo_pivot"
                )
                uo_pressure_bias = extra_map.get(
                    "uo_pressure_bias"
                )
                uo_centerline_crossover = extra_map.get(
                    "uo_centerline_crossover"
                )
                uo_pressure_fast = extra_map.get(
                    "uo_pressure_fast"
                )
                uo_pressure_medium = extra_map.get(
                    "uo_pressure_medium"
                )
                uo_pressure_slow = extra_map.get(
                    "uo_pressure_slow"
                )

                if uo_semantic_state in {
                    "Bullish Watch",
                    "Bullish Divergence",
                    "Bullish Confirmed",
                    "No Active Setup",
                    "Bearish Watch",
                    "Bearish Divergence",
                    "Bearish Confirmed",
                }:
                    uo_semantic_state_value = (
                        uo_semantic_state
                    )

                if uo_divergence_direction in {
                    "Bullish",
                    "Bearish",
                }:
                    uo_divergence_direction_value = (
                        uo_divergence_direction
                    )

                if uo_centerline_crossover in {
                    "Cross Above 50",
                    "Uptrend Bias",
                }:
                    uo_centerline_crossover_value = (
                        "Uptrend Bias"
                    )
                elif uo_centerline_crossover in {
                    "Cross Below 50",
                    "Downtrend Bias",
                }:
                    uo_centerline_crossover_value = (
                        "Downtrend Bias"
                    )

                uo_context_lines = []

                if not _is_missing(uo_zone):
                    uo_context_lines.append(
                        f"Zone: {uo_zone}"
                    )

                if not _is_missing(uo_pressure_bias):
                    pressure_bias_text = (
                        f"Pressure Bias: {uo_pressure_bias}"
                    )

                    if (
                        uo_centerline_crossover_value
                        == "Uptrend Bias"
                    ):
                        pressure_bias_text += " ▲"
                    elif (
                        uo_centerline_crossover_value
                        == "Downtrend Bias"
                    ):
                        pressure_bias_text += " ▼"

                    uo_context_lines.append(
                        pressure_bias_text
                    )

                prev_uo_pressure_fast = (
                    prev_extra_map.get("uo_pressure_fast")
                    if isinstance(prev_extra_map, dict)
                    else None
                )
                prev_uo_pressure_medium = (
                    prev_extra_map.get("uo_pressure_medium")
                    if isinstance(prev_extra_map, dict)
                    else None
                )
                prev_uo_pressure_slow = (
                    prev_extra_map.get("uo_pressure_slow")
                    if isinstance(prev_extra_map, dict)
                    else None
                )

                pressure_values = (
                    (
                        "Fast",
                        uo_pressure_fast,
                        prev_uo_pressure_fast,
                    ),
                    (
                        "Medium",
                        uo_pressure_medium,
                        prev_uo_pressure_medium,
                    ),
                    (
                        "Slow",
                        uo_pressure_slow,
                        prev_uo_pressure_slow,
                    ),
                )

                pressure_parts = []

                for (
                    pressure_name,
                    pressure_value,
                    previous_pressure_value,
                ) in pressure_values:
                    if _is_missing(pressure_value):
                        continue

                    pressure_text = (
                        f"{pressure_name} "
                        f"{format_signed_number(
                            pressure_value,
                            decimals=2,
                        )}"
                    )

                    pressure_delta_abs = None
                    if not _is_missing(
                        previous_pressure_value
                    ):
                        try:
                            pressure_delta_abs = (
                                float(pressure_value)
                                - float(
                                    previous_pressure_value
                                )
                            )
                        except Exception:
                            pressure_delta_abs = None

                    pressure_delta_pct = safe_pct_delta(
                        pressure_value,
                        previous_pressure_value,
                    )

                    if (
                        pressure_delta_abs is not None
                        or pressure_delta_pct is not None
                    ):
                        delta_parts = []

                        if pressure_delta_abs is not None:
                            delta_parts.append(
                                format_signed_number(
                                    pressure_delta_abs,
                                    decimals=2,
                                )
                            )

                        if pressure_delta_pct is not None:
                            delta_parts.append(
                                format_signed_percent(
                                    pressure_delta_pct,
                                    decimals=1,
                                )
                            )

                        pressure_text += (
                            " ("
                            + ", ".join(delta_parts)
                            + ")"
                        )

                    pressure_parts.append(
                        pressure_text
                    )

                pressure_mix_label = None

                if all(
                    not _is_missing(value)
                    for value in (
                        uo_pressure_fast,
                        uo_pressure_medium,
                        uo_pressure_slow,
                    )
                ):
                    try:
                        pressure_fast_float = float(
                            uo_pressure_fast
                        )
                        pressure_medium_float = float(
                            uo_pressure_medium
                        )
                        pressure_slow_float = float(
                            uo_pressure_slow
                        )

                        if (
                            pressure_fast_float
                            > pressure_medium_float
                            > pressure_slow_float
                        ):
                            pressure_mix_label = (
                                "recent pressure strengthening"
                            )
                        elif (
                            pressure_fast_float
                            < pressure_medium_float
                            < pressure_slow_float
                        ):
                            pressure_mix_label = (
                                "recent pressure weakening"
                            )
                        else:
                            pressure_mix_label = (
                                "mixed / transitional"
                            )
                    except Exception:
                        pressure_mix_label = None

                if pressure_parts:
                    pressure_mix_text = (
                        "Pressure Mix: "
                        + " | ".join(pressure_parts)
                    )

                    if pressure_mix_label:
                        pressure_mix_text += (
                            "<br> - "
                            f"{pressure_mix_label}"
                        )

                    uo_context_lines.append(
                        pressure_mix_text
                    )

                active_divergence = (
                    uo_semantic_state_value
                    in {
                        "Bullish Divergence",
                        "Bearish Divergence",
                    }
                )

                if (
                    active_divergence
                    and uo_divergence_direction_value
                    is not None
                ):
                    divergence_text = (
                        "Divergence: Active - "
                        f"{uo_divergence_direction_value}"
                    )

                    pivot_parts = []

                    if (
                        not _is_missing(uo_prior_pivot_date)
                        and not _is_missing(
                            uo_prior_price_pivot
                        )
                        and not _is_missing(
                            uo_prior_uo_pivot
                        )
                    ):
                        try:
                            pivot_parts.append(
                                "Prior: "
                                f"{_format_uo_hover_date(uo_prior_pivot_date)}, "
                                f"${float(uo_prior_price_pivot):.2f}, "
                                f"UO {float(uo_prior_uo_pivot):.2f}"
                            )
                        except (
                            TypeError,
                            ValueError,
                        ):
                            pass

                    if (
                        not _is_missing(uo_current_pivot_date)
                        and not _is_missing(
                            uo_current_price_pivot
                        )
                        and not _is_missing(
                            uo_current_uo_pivot
                        )
                    ):
                        try:
                            pivot_parts.append(
                                "Current: "
                                f"{_format_uo_hover_date(uo_current_pivot_date)}, "
                                f"${float(uo_current_price_pivot):.2f}, "
                                f"UO {float(uo_current_uo_pivot):.2f}"
                            )
                        except (
                            TypeError,
                            ValueError,
                        ):
                            pass

                    if not _is_missing(
                        uo_divergence_event_date
                    ):
                        pivot_parts.append(
                            "Event: "
                            f"{_format_uo_hover_date(uo_divergence_event_date)}"
                        )

                    if pivot_parts:
                        divergence_text += (
                            "<br> - "
                            + " | ".join(pivot_parts)
                        )

                    uo_context_lines.append(
                        divergence_text
                    )
                else:
                    uo_context_lines.append(
                        "Divergence: None"
                    )

                if (
                    uo_confirmation_status
                    == "Pending"
                ):
                    confirmation_parts = []

                    if not _is_missing(
                        uo_confirmation_level
                    ):
                        try:
                            confirmation_parts.append(
                                "Trigger: "
                                f"{float(uo_confirmation_level):.2f}"
                            )
                        except (
                            TypeError,
                            ValueError,
                        ):
                            pass

                    if not _is_missing(
                        uo_confirmation_sessions_remaining
                    ):
                        try:
                            confirmation_parts.append(
                                f"{int(
                                    uo_confirmation_sessions_remaining
                                )} sessions remaining"
                            )
                        except (
                            TypeError,
                            ValueError,
                        ):
                            pass

                    confirmation_text = (
                        "Classic Confirmation: Pending"
                    )

                    if confirmation_parts:
                        confirmation_text += (
                            " ("
                            + " | ".join(confirmation_parts)
                            + ")"
                        )

                    uo_context_lines.append(
                        confirmation_text
                    )

                elif uo_confirmation_status in {
                    "Bullish Confirmed",
                    "Bearish Confirmed",
                }:
                    confirmation_parts = []

                    if not _is_missing(
                        uo_confirmation_level
                    ):
                        try:
                            confirmation_parts.append(
                                "Trigger: "
                                f"{float(uo_confirmation_level):.2f}"
                            )
                        except (
                            TypeError,
                            ValueError,
                        ):
                            pass

                    if not _is_missing(
                        uo_confirmation_event_date
                    ):
                        confirmation_parts.append(
                            "Event: "
                            f"{_format_uo_hover_date(
                                uo_confirmation_event_date
                            )}"
                        )

                    confirmation_text = (
                        "Classic Confirmation: "
                        f"{uo_confirmation_status}"
                    )

                    if confirmation_parts:
                        confirmation_text += (
                            " ("
                            + " | ".join(confirmation_parts)
                            + ")"
                        )

                    uo_context_lines.append(
                        confirmation_text
                    )

                elif uo_confirmation_status == "Expired":
                    uo_context_lines.append(
                        "Classic Confirmation: "
                        "Expired (10-bar window elapsed)"
                    )

                else:
                    uo_context_lines.append(
                        "Classic Confirmation: None"
                    )

                if uo_context_lines:
                    uo_context_block = (
                        "<br>".join(uo_context_lines)
                        + "<br>"
                    )

                # Explain the authoritative upstream UO state via the shared
                # fail-closed display-only module. An invalid/missing state or
                # altered rulebook mapping retains the original rule fallback.
                uo_curated = get_uo_rule_explanation(
                    indicator_key=key,
                    semantic_state=uo_semantic_state_value,
                    active_rules=all_state_rules,
                    score=s,
                )
                if uo_curated is not None:
                    rule_text = uo_curated

            # MACD: Custom hover content (deltas) 
            if key.startswith("MACD_") and isinstance(extra_map, dict) and extra_map:
                parts = []

                prev_extra_map = row_extras[idx - 1] if idx > 0 else {}

                macd_line = extra_map.get("macd_line")
                prev_macd_line = extra_map.get("macd_prior_macd_line")

                macd_line_delta_abs = None
                if not _is_missing(macd_line) and not _is_missing(prev_macd_line):
                    try:
                        macd_line_delta_abs = float(macd_line) - float(prev_macd_line)
                    except Exception:
                        macd_line_delta_abs = None

                macd_line_delta_pct = safe_pct_delta(macd_line, prev_macd_line)

                if not _is_missing(macd_line):
                    macd_line_suffix = ""
                    if macd_line_delta_abs is not None or macd_line_delta_pct is not None:
                        macd_line_suffix = (
                            f" ({format_signed_number(macd_line_delta_abs, decimals=2)}"
                            f"{f', {format_signed_percent(macd_line_delta_pct, decimals=1)}' if macd_line_delta_pct is not None else ''})"
                        )
                    parts.append(f"MACD Line: {format_signed_number(macd_line, decimals=2)}{macd_line_suffix}")

                macd_signal = extra_map.get("macd_signal")
                prev_macd_signal = extra_map.get("macd_prior_macd_signal")

                macd_signal_delta_abs = None
                if not _is_missing(macd_signal) and not _is_missing(prev_macd_signal):
                    try:
                        macd_signal_delta_abs = float(macd_signal) - float(prev_macd_signal)
                    except Exception:
                        macd_signal_delta_abs = None

                macd_signal_delta_pct = safe_pct_delta(macd_signal, prev_macd_signal)

                if not _is_missing(macd_signal):
                    macd_signal_suffix = ""
                    if macd_signal_delta_abs is not None or macd_signal_delta_pct is not None:
                        macd_signal_suffix = (
                            f" ({format_signed_number(macd_signal_delta_abs, decimals=2)}"
                            f"{f', {format_signed_percent(macd_signal_delta_pct, decimals=1)}' if macd_signal_delta_pct is not None else ''})"
                        )
                    parts.append(f"Signal Line: {format_signed_number(macd_signal, decimals=2)}{macd_signal_suffix}")

                if parts:
                    macd_context_block = "<br>" + "<br>".join(parts) + "<br>"

                # MACD semantic explanations use the authoritative score and
                # full-history evidence transported by technical.py.
                # Never derive history from adjacent displayed cells.
                macd_variant = key.split("_", 1)[1]
                macd_state = score_to_rule_key(s)

                if macd_state and not _is_missing(v):
                    curated_rule = get_macd_rule_explanation(
                        variant=macd_variant,
                        state=macd_state,
                        score=s,
                        active_rules=all_state_rules,
                        macd_line=extra_map.get("macd_line"),
                        histogram=v,
                        prior_histogram=extra_map.get(
                            "macd_prior_macd_hist"
                        ),
                        two_prior_histogram=extra_map.get(
                            "macd_prior2_macd_hist"
                        ),
                    )

                    curated_context = get_macd_context_interpretation(
                        variant=macd_variant,
                        state=macd_state,
                        score=s,
                        active_rules=all_state_rules,
                        macd_line=extra_map.get("macd_line"),
                        signal_line=extra_map.get("macd_signal"),
                        histogram=v,
                        prior_histogram=extra_map.get(
                            "macd_prior_macd_hist"
                        ),
                        two_prior_histogram=extra_map.get(
                            "macd_prior2_macd_hist"
                        ),
                        prior_macd_line=extra_map.get(
                            "macd_prior_macd_line"
                        ),
                        prior_signal_line=extra_map.get(
                            "macd_prior_macd_signal"
                        ),
                    )

                    # Keep the existing generic rulebook explanation unless
                    # both shared helpers accept the observation.
                    if curated_rule is not None and curated_context is not None:
                        rule_text = curated_rule
                        backdrop, development, bottom_line = curated_context

                        indent = "&nbsp;&nbsp;"

                        def _macd_indented(value: str) -> str:
                            return "<br>".join(
                                indent + line
                                for line in _wrap_hover_text(
                                    value, width=67
                                ).split("<br>")
                            )

                        macd_interpretation_block = (
                            "<br><b>Context Interpretation</b><br>"
                            "<br><b>MACD — Trend Backdrop:</b><br>"
                            + _macd_indented(backdrop)
                            + "<br><br><b>Momentum — Current Development:</b><br>"
                            + _macd_indented(development)
                            + "<br><br><b>Bottom-line:</b><br>"
                            + _macd_indented(bottom_line)
                            + "<br>"
                        )

            # STOCH emerging divergence is an upstream, event-date-only fact.
            # Keep numeric reference evidence available for the subsequent
            # independent text-overlay and explanatory hover updates.
            if key.startswith("STOCH_") and isinstance(extra_map, dict):
                event = extra_map.get("stoch_divergence")
                if event in {"Bullish", "Bearish"}:
                    evidence_keys = (
                        "stoch_divergence_reference_date",
                        "stoch_divergence_reference_known_date",
                        "stoch_divergence_reference_price",
                        "stoch_divergence_current_price",
                        "stoch_divergence_reference_k",
                        "stoch_divergence_current_k",
                    )
                    if all(extra_map.get(item) is not None for item in evidence_keys):
                        stoch_divergence_value = event
                        stoch_divergence_evidence = {
                            item: extra_map[item] for item in evidence_keys
                        }

            # STOCH: Custom hover context derived from the existing rolling
            # payload. This is display-only metadata; scoring remains owned by
            # the rulebook and signal-classifier path.
            if key.startswith("STOCH_") and isinstance(extra_map, dict) and extra_map:
                parts = []

                stoch_k = v
                prev_stoch_k = prev_v
                stoch_d = extra_map.get("stoch_d")
                prev_stoch_d = (
                    extra_map.get("stoch_prior_d")
                    if not _is_missing(extra_map.get("stoch_prior_d"))
                    else (
                        prev_extra_map.get("stoch_d")
                        if isinstance(prev_extra_map, dict)
                        else None
                    )
                )

                stoch_d_delta_abs = None
                if not _is_missing(stoch_d) and not _is_missing(prev_stoch_d):
                    try:
                        stoch_d_delta_abs = float(stoch_d) - float(prev_stoch_d)
                    except Exception:
                        stoch_d_delta_abs = None

                stoch_d_delta_pct = safe_pct_delta(stoch_d, prev_stoch_d)

                if not _is_missing(stoch_d):
                    stoch_d_suffix = ""
                    if stoch_d_delta_abs is not None or stoch_d_delta_pct is not None:
                        stoch_d_suffix = (
                            f" ({format_signed_number(stoch_d_delta_abs, decimals=2)}"
                            f"{f', {format_signed_percent(stoch_d_delta_pct, decimals=1)}' if stoch_d_delta_pct is not None else ''})"
                        )

                    parts.append(
                        f"%D: {float(stoch_d):.2f}{stoch_d_suffix}"
                    )

                spread = None
                prev_spread = None
                spread_delta_abs = None
                spread_delta_bps = None

                if not _is_missing(stoch_k) and not _is_missing(stoch_d):
                    try:
                        spread = float(stoch_k) - float(stoch_d)
                    except Exception:
                        spread = None

                if (
                    not _is_missing(prev_stoch_k)
                    and not _is_missing(prev_stoch_d)
                ):
                    try:
                        prev_spread = (
                            float(prev_stoch_k) - float(prev_stoch_d)
                        )
                    except Exception:
                        prev_spread = None

                if spread is not None and prev_spread is not None:
                    spread_delta_abs = spread - prev_spread
                    spread_delta_bps = spread_delta_abs * 100.0

                if spread is not None:
                    spread_suffix = ""
                    if spread_delta_abs is not None:
                        spread_suffix = (
                            f" ({format_signed_number(spread_delta_abs, decimals=2)}, "
                            f"{format_signed_number(spread_delta_bps, decimals=0)} bps)"
                        )

                    parts.append(
                        f"Spread: {format_signed_number(spread, decimals=2)}"
                        f"{spread_suffix}"
                    )

                stoch_d_trend = infer_trend(stoch_d, prev_stoch_d)
                spread_trend = infer_trend(spread, prev_spread)

                secondary_trends = []
                if stoch_d_trend:
                    secondary_trends.append(f"%D: {stoch_d_trend}")
                if spread_trend:
                    secondary_trends.append(f"Spread: {spread_trend}")

                if secondary_trends:
                    parts.append(
                        "Trend: " + " | ".join(secondary_trends)
                    )

                zone = ""
                if not _is_missing(stoch_k):
                    try:
                        stoch_k_float = float(stoch_k)
                        if stoch_k_float < 20.0:
                            zone = "Oversold"
                        elif stoch_k_float > 80.0:
                            zone = "Overbought"
                        else:
                            zone = "Neutral"
                    except Exception:
                        zone = ""

                if zone:
                    parts.append("")
                    parts.append(f"Zone: {zone}")

                position = ""
                if spread is not None:
                    if abs(spread) <= 1e-12:
                        position = "%K equal to %D"
                    elif spread > 0:
                        position = "%K above %D"
                    else:
                        position = "%K below %D"

                if position:
                    parts.append(f"Position: {position}")

                cross = "None"
                if stoch_kd_crossover_value == "Bullish":
                    cross = "Bullish crossover today"
                elif stoch_kd_crossover_value == "Bearish":
                    cross = "Bearish crossover today"
                elif spread is not None and prev_spread is not None:
                    if prev_spread <= 0.0 and spread > 0.0:
                        cross = "Bullish crossover today"
                    elif prev_spread >= 0.0 and spread < 0.0:
                        cross = "Bearish crossover today"

                parts.append(f"Cross: {cross}")

                if parts:
                    # Same six existing fields, reordered for the approved
                    # STOCH hover design; do not alter the numeric evidence.
                    factual = {
                        line.split(":", 1)[0]: line
                        for line in parts if line
                    }
                    number_fields = [
                        _bold_hover_prefix(factual[label], label)
                        for label in ("%D", "Spread")
                        if label in factual
                    ]
                    ordered = []
                    if "Position" in factual:
                        ordered.append(_bold_hover_prefix(
                            factual["Position"], "Position"
                        ))
                    if number_fields:
                        ordered.append(" | ".join(number_fields))
                    for label in ("Trend", "Zone", "Cross"):
                        if label in factual:
                            ordered.append(_bold_hover_prefix(
                                factual[label], label
                            ))
                    stoch_context_block = (
                        "<b>Context & Interpretation:</b><br>"
                        + "<br>".join(ordered) + "<br>"
                    )
                    if stoch_divergence_value in ("Bullish", "Bearish"):
                        ev = stoch_divergence_evidence
                        price_label = "Low" if stoch_divergence_value == "Bullish" else "High"

                        # Display-only date formatting; preserve full source metadata.
                        reference_date = ev["stoch_divergence_reference_date"]
                        try:
                            reference_ts = pd.Timestamp(reference_date)
                            reference_display = (
                                f"{reference_ts.month}/{reference_ts.day}"
                                if not pd.isna(reference_ts)
                                else str(reference_date)
                            )
                        except (TypeError, ValueError, OverflowError):
                            reference_display = str(reference_date)

                        stoch_context_block = stoch_context_block + (
                            f"<b>Divergence:</b> Emerging {stoch_divergence_value} "
                            f"(reference {reference_display}) — "
                            f"Price {price_label}: {ev['stoch_divergence_reference_price']:.2f}"
                            f" → {ev['stoch_divergence_current_price']:.2f}; "
                            f"%K: {ev['stoch_divergence_reference_k']:.2f}"
                            f" → {ev['stoch_divergence_current_k']:.2f}. "
                            "Reversal unconfirmed.<br>"
                        )

                # Single shared semantic owner; leave existing Rule untouched if
                # live rulebook or historical evidence fails the guard.
                stoch_variant = key.split("_", 1)[1]
                stoch_state = score_to_rule_key(s)
                if stoch_state:
                    curated_rule = get_stoch_rule_explanation(
                        stoch_variant, stoch_state, s, all_state_rules,
                        stoch_k, stoch_d, prev_stoch_k,
                    )
                    curated_context = get_stoch_context_interpretation(
                        stoch_variant, stoch_state, s, all_state_rules,
                        stoch_k, stoch_d, prev_stoch_k, prev_stoch_d,
                    )
                    if curated_rule is not None and curated_context is not None:
                        rule_text = curated_rule
                        range_text, momentum_text, bottom_text = curated_context
                        # Explanations follow, rather than repeat, the six
                        # existing factual fields. Missing/guarded evidence
                        # still leaves the factual context intact.
                        stoch_context_block += (
                            "<br><b>Stochastic — Range Position:</b><br>"
                            + _wrap_hover_text(range_text, width=72)
                            + "<br><b>Momentum — Current Development:</b><br>"
                            + _wrap_hover_text(momentum_text, width=72)
                            + "<br><b>Bottom-line:</b><br>"
                            + _wrap_hover_text(bottom_text, width=72) + "<br>"
                        )

            # ROC: one-session alignment, distinct from confirmed divergence.
            # Price comes from ROC's adjusted-price-consistent source.
            if key.startswith("ROC_") and isinstance(extra_map, dict):
                current_price = _to_float_or_none(extra_map.get("roc_price_current"))
                previous_price = _to_float_or_none(extra_map.get("roc_price_prior"))
                price_trend = infer_trend(current_price, previous_price)
                roc_trend = trend
                roc_now = _to_float_or_none(v)
                symbol = {"Rising": "+", "Falling": "-", "Flat": "0"}
                if roc_now is not None:
                    alignment_words = {
                        ("Rising", "Rising", 1): "Confirming upside momentum",
                        ("Falling", "Falling", -1): "Confirming downside momentum",
                        ("Rising", "Falling", 1): "Upside momentum weakening",
                        ("Falling", "Rising", -1): "Downside momentum easing",
                        ("Rising", "Rising", -1): "Downside momentum easing",
                        ("Falling", "Falling", 1): "Upside momentum weakening",
                        ("Rising", "Falling", -1): "Downside momentum intensifying despite rising price",
                        ("Falling", "Rising", 1): "Upside momentum strengthening despite falling price",
                    }.get(
                        (price_trend, roc_trend, 1 if roc_now > 0 else -1 if roc_now < 0 else 0)
                    )
                    if not alignment_words and price_trend in symbol and roc_trend in symbol:
                        alignment_words = (
                            "ROC at zero" if roc_now == 0 else
                            "Price and ROC have a flat component"
                        )
                    if alignment_words and price_trend in symbol and roc_trend in symbol:
                        alignment_line = (
                            f"<b>Alignment:</b> P({symbol[price_trend]}) | "
                            f"ROC({symbol[roc_trend]}) | {alignment_words}<br>"
                        )

            # CMF: only historical confirmation belongs before the Rule.
            # Pressure and static Strong threshold are now explained by the
            # source-guarded Rule and Context Interpretation respectively.
            if key.startswith("CMF_"):
                def _finite_cmf_hover(raw: Any) -> Optional[float]:
                    try:
                        value = float(raw)
                        return value if np.isfinite(value) else None
                    except (TypeError, ValueError, OverflowError):
                        return None

                cmf_value = _finite_cmf_hover(v)
                prev_cmf_value = _finite_cmf_hover(prev_v)
                prior_2_cmf_value = None
                prior_3_cmf_value = None
                prior_4_cmf_value = None
                if isinstance(extra_map, dict):
                    prior_2_cmf_value = _finite_cmf_hover(
                        extra_map.get("cmf_prior2_value")
                    )
                    # The 4-move Neutral overlay requires real full-history
                    # predecessors; do not infer these from visible cells.
                    prior_3_cmf_value = _finite_cmf_hover(
                        extra_map.get("cmf_prior3_value")
                    )
                    prior_4_cmf_value = _finite_cmf_hover(
                        extra_map.get("cmf_prior4_value")
                    )
                if prior_2_cmf_value is None and idx > 1:
                    prior_2_cmf_value = _finite_cmf_hover(values[idx - 2])

                confirmation = "Not available"
                if (
                    cmf_value is not None
                    and prev_cmf_value is not None
                    and prior_2_cmf_value is not None
                ):
                    if cmf_value > prev_cmf_value > prior_2_cmf_value:
                        confirmation = "Rising across 2 moves"
                    elif cmf_value < prev_cmf_value < prior_2_cmf_value:
                        confirmation = "Falling across 2 moves"
                    else:
                        confirmation = "Not met"
                cmf_context_block = (
                    f"<b>2-move confirmation:</b> {confirmation}<br>"
                )

                # Rules in the shared module must agree with the authoritative
                # score, all five rulebook expressions and actual predecessor
                # values before overriding the existing Rule text.
                try:
                    cmf_period = int(key.split("_", 1)[1])
                except (ValueError, IndexError):
                    cmf_period = -1
                cmf_state = score_to_rule_key(s)
                cmf_rule = get_cmf_rule_explanation(
                    cmf_period, cmf_state, s, all_state_rules,
                    cmf_value, prev_cmf_value, prior_2_cmf_value,
                )
                if cmf_rule:
                    rule_text = cmf_rule
                    cmf_easing_marker = get_cmf_easing_marker(
                        cmf_period, cmf_state, s, all_state_rules,
                        cmf_value, prev_cmf_value, prior_2_cmf_value,
                        prior_3_cmf_value, prior_4_cmf_value,
                    )
                    cmf_context = get_cmf_context_interpretation(
                        cmf_period, cmf_state, s, all_state_rules,
                        cmf_value, prev_cmf_value, prior_2_cmf_value,
                        extra_map.get("cmf_price_current") if isinstance(extra_map, dict) else None,
                        extra_map.get("cmf_price_prior") if isinstance(extra_map, dict) else None,
                        extra_map.get("cmf_price_basis") if isinstance(extra_map, dict) else None,
                    )
                    if cmf_context is not None:
                        pressure_text, bottom_text = cmf_context
                        cmf_interpretation_block = (
                            "<br><b>Context Interpretation</b><br>"
                            "<b>CMF Interpretation:</b> "
                            + _wrap_hover_text(pressure_text, width=80)
                            + "<br><b>Bottom-line:</b> "
                            + _wrap_hover_text(bottom_text, width=80)
                            + "<br>"
                        )

            # DPO: Custom hover content (raw value + deltas)
            if key.startswith("DPO_") and isinstance(extra_map, dict) and extra_map:
                parts = []

                raw_dpo = extra_map.get("raw_dpo")
                dpo_delta = extra_map.get("dpo_delta")
                dpo_delta_pct = extra_map.get("dpo_delta_pct")

                if not _is_missing(v):
                    parts.append(f"DPO % of price: {format_signed_number(v, decimals=2)}%")

                if not _is_missing(raw_dpo):
                    parts.append(f"Raw DPO: {format_signed_number(raw_dpo, decimals=2)}")

                if not _is_missing(dpo_delta):
                    parts.append(
                        f"Raw DPO Δ vs prior day: {format_signed_number(dpo_delta, decimals=2)}"
                    )

                if not _is_missing(dpo_delta_pct):
                    parts.append(
                        f"DPO % Δ vs prior day: {format_signed_number(dpo_delta_pct, decimals=2)} pct pts"
                    )

                if parts:
                    dpo_context_block = "<br>" + "<br>".join(parts) + "<br>"

            # BULL BEAR: Secondary Elder-Ray + component context.
            # Primary score/color is the strict trend-confirmation state.
            if key.startswith("BullBearPower_") and isinstance(extra_map, dict) and extra_map:
                parts = []

                elder_ray_setup = extra_map.get(
                    "elder_ray_setup"
                )
                if elder_ray_setup in {
                    "Bullish",
                    "Bearish",
                    "None",
                }:
                    elder_ray_setup_value = elder_ray_setup
                    parts.append(
                        f"Elder-Ray Setup: {elder_ray_setup}"
                    )

                elder_ray_divergence = extra_map.get(
                    "elder_ray_divergence"
                )
                elder_ray_divergence_value = elder_ray_divergence

                if elder_ray_divergence in {
                    "Bullish",
                    "Bearish",
                    "None",
                }:
                    parts.append(
                        f"Elder-Ray Divergence: {elder_ray_divergence}"
                    )

                bull_val = extra_map.get("BullPower")
                prev_bull_val = prev_extra_map.get("BullPower") if isinstance(prev_extra_map, dict) else None
                bear_val = extra_map.get("BearPower")
                prev_bear_val = prev_extra_map.get("BearPower") if isinstance(prev_extra_map, dict) else None

                bull_delta_abs = None
                if not _is_missing(bull_val) and not _is_missing(prev_bull_val):
                    try:
                        bull_delta_abs = float(bull_val) - float(prev_bull_val)
                    except Exception:
                        bull_delta_abs = None
                bull_delta_pct = safe_pct_delta(bull_val, prev_bull_val)

                bear_delta_abs = None
                if not _is_missing(bear_val) and not _is_missing(prev_bear_val):
                    try:
                        bear_delta_abs = float(bear_val) - float(prev_bear_val)
                    except Exception:
                        bear_delta_abs = None
                bear_delta_pct = safe_pct_delta(bear_val, prev_bear_val)

                if not _is_missing(bull_val):
                    bull_suffix = ""
                    if bull_delta_abs is not None or bull_delta_pct is not None:
                        bull_suffix = (
                            f" ({format_signed_number(bull_delta_abs, decimals=2)}"
                            f"{f', {format_signed_percent(bull_delta_pct, decimals=1)}' if bull_delta_pct is not None else ''})"
                        )
                    parts.append(f"Bull: {format_signed_number(bull_val, decimals=2)}{bull_suffix}")

                if not _is_missing(bear_val):
                    bear_suffix = ""
                    if bear_delta_abs is not None or bear_delta_pct is not None:
                        bear_suffix = (
                            f" ({format_signed_number(bear_delta_abs, decimals=2)}"
                            f"{f', {format_signed_percent(bear_delta_pct, decimals=1)}' if bear_delta_pct is not None else ''})"
                        )
                    parts.append(f"Bear: {format_signed_number(bear_val, decimals=2)}{bear_suffix}")

                if parts:
                    bullbear_context_block = "<br>".join(parts) + "<br>"

                if not _is_missing(s):
                    try:
                        bbp_period = int(key.rsplit("_", 1)[1])
                    except (ValueError, IndexError):
                        bbp_period = None
                    bbp_state = score_to_rule_key(s)
                    if bbp_period is not None and bbp_state:
                        bbp_rule = get_bbp_rule_explanation(
                            bbp_period, bbp_state, all_state_rules,
                            current_bbp=v,
                            prior_bbp=extra_map.get("bbp_prior_value"),
                            two_sessions_ago_bbp=extra_map.get("bbp_two_sessions_ago"),
                        )
                        if bbp_rule:
                            rule_text = bbp_rule
                        bbp_context = get_bbp_context_interpretation(
                            bbp_state, elder_ray_setup_value,
                            elder_ray_divergence_value,
                        )
                        if bbp_rule and bbp_context:
                            bbp_context_interpretation_block = _format_hover_block(
                                "Context Interpretation", bbp_context, width=80
                            )

            # BBP DOWNSIDE EXHAUSTION:
            # Format upstream-derived factual context only.
            # Do not recompute lagged BBP / EMA / ATR semantics here.
            if (
                key.startswith("BBP_DOWNSIDE_EXHAUSTION_")
                and isinstance(extra_map, dict)
                and extra_map
            ):
                parts = []

                bbp_3bar_decline = extra_map.get(
                    "bbp_3bar_decline"
                )
                bbp_3bar_decline_atr_ratio = extra_map.get(
                    "bbp_3bar_decline_atr_ratio"
                )
                ema_5bar_decline = extra_map.get(
                    "ema_5bar_decline"
                )
                ema_5bar_decline_atr_ratio = extra_map.get(
                    "ema_5bar_decline_atr_ratio"
                )

                if not _is_missing(bbp_3bar_decline):
                    try:
                        bbp_move = float(bbp_3bar_decline)

                        if bbp_move > 0.0:
                            bbp_move_text = f"↓ {abs(bbp_move):.2f}"
                        elif bbp_move < 0.0:
                            bbp_move_text = f"↑ {abs(bbp_move):.2f}"
                        else:
                            bbp_move_text = "→ 0.00"

                        parts.append(
                            f"3-bar BBP move: {bbp_move_text}"
                        )
                    except (TypeError, ValueError):
                        pass

                if not _is_missing(bbp_3bar_decline_atr_ratio):
                    try:
                        parts.append(
                            "3-bar BBP decline / ATR14: "
                            f"{float(bbp_3bar_decline_atr_ratio):.2f}×"
                        )
                    except (TypeError, ValueError):
                        pass

                if not _is_missing(ema_5bar_decline):
                    try:
                        ema_move = float(ema_5bar_decline)

                        if ema_move > 0.0:
                            ema_move_text = f"↓ {abs(ema_move):.2f}"
                        elif ema_move < 0.0:
                            ema_move_text = f"↑ {abs(ema_move):.2f}"
                        else:
                            ema_move_text = "→ 0.00"

                        parts.append(
                            f"5-bar EMA move: {ema_move_text}"
                        )
                    except (TypeError, ValueError):
                        pass

                if not _is_missing(ema_5bar_decline_atr_ratio):
                    try:
                        parts.append(
                            "5-bar EMA decline / ATR14: "
                            f"{float(ema_5bar_decline_atr_ratio):.2f}×"
                        )
                    except (TypeError, ValueError):
                        pass

                if parts:
                    bbp_exhaustion_context_block = (
                        "<br>" + "<br>".join(parts) + "<br>"
                    )

            # ADX: Custom hover content (+DI / -DI / spread with deltas)
            if key.startswith("ADX_"):
                parts = []

                length_part = key.split("_", 1)[1] if "_" in key else ""
                dip_col = f"DIp_{length_part}"
                din_col = f"DIn_{length_part}"

                current_row = _lookup_hover_mapping(ohlcv_by_date, d_raw, {})
                prev_date = raw_dates[idx - 1] if idx > 0 else None
                prev_row = (
                    first_visible_prior_ohlcv if idx == 0
                    else _lookup_hover_mapping(ohlcv_by_date, prev_date, {})
                )

                dip_val = current_row.get(dip_col) if isinstance(current_row, dict) else None
                din_val = current_row.get(din_col) if isinstance(current_row, dict) else None
                prev_dip_val = prev_row.get(dip_col) if isinstance(prev_row, dict) else None
                prev_din_val = prev_row.get(din_col) if isinstance(prev_row, dict) else None

                def _format_adx_component_line(label: str, curr_value: Any, prev_value: Any) -> str:
                    """Return an ADX component line with value, absolute delta, and relative delta."""
                    if _is_missing(curr_value):
                        return ""

                    delta_abs = None
                    if not _is_missing(prev_value):
                        try:
                            delta_abs = float(curr_value) - float(prev_value)
                        except Exception:
                            delta_abs = None

                    delta_pct = safe_pct_delta(curr_value, prev_value)

                    suffix = ""
                    if delta_abs is not None or delta_pct is not None:
                        suffix = (
                            f" ({format_signed_number(delta_abs, decimals=2)}"
                            f"{f', {format_signed_percent(delta_pct, decimals=1)}' if delta_pct is not None else ''})"
                        )

                    return f"<b>{label}:</b> {float(curr_value):.2f}{suffix}"

                dip_line = _format_adx_component_line("+DI", dip_val, prev_dip_val)
                if dip_line:
                    parts.append(dip_line)

                din_line = _format_adx_component_line("-DI", din_val, prev_din_val)
                if din_line:
                    parts.append(din_line)

                spread_val = None
                prev_spread_val = None

                if not _is_missing(dip_val) and not _is_missing(din_val):
                    try:
                        spread_val = float(dip_val) - float(din_val)
                    except Exception:
                        spread_val = None

                if not _is_missing(prev_dip_val) and not _is_missing(prev_din_val):
                    try:
                        prev_spread_val = float(prev_dip_val) - float(prev_din_val)
                    except Exception:
                        prev_spread_val = None

                if spread_val is not None:
                    spread_delta_abs = None
                    if prev_spread_val is not None:
                        try:
                            spread_delta_abs = float(spread_val) - float(prev_spread_val)
                        except Exception:
                            spread_delta_abs = None

                    # Show point and relative changes even on a DI crossover.
                    # The separate event line identifies the leadership reversal;
                    # a relative change is not a same-direction widening rate.
                    # Zero/missing prior Spread still has no valid percentage.
                    spread_delta_pct = safe_pct_delta(spread_val, prev_spread_val)

                    spread_suffix = ""
                    if spread_delta_abs is not None or spread_delta_pct is not None:
                        spread_suffix = (
                            f" ({format_signed_number(spread_delta_abs, decimals=2)}"
                            f"{f', {format_signed_percent(spread_delta_pct, decimals=1)}' if spread_delta_pct is not None else ''})"
                        )

                    parts.append(
                        f"<b>Spread:</b> {format_signed_number(spread_val, decimals=2)}{spread_suffix}"
                    )

                if parts:
                    # Preserve the Trend -> +DI line break, but no empty line.
                    adx_context_block = "<br>".join(parts) + "<br>"

                # Fail closed on rulebook/score/evidence mismatch: retain
                # generic Rule rather than misstate a derived interpretation.
                adx_state = score_to_rule_key(s)
                try:
                    adx_period = int(length_part)
                except (TypeError, ValueError):
                    adx_period = None
                if adx_period is not None and adx_state:
                    curated = get_adx_rule_explanation(
                        adx_period, adx_state, s, all_state_rules,
                        v, dip_val, din_val,
                    )
                    if curated is not None:
                        rule_text = curated
                        adx_di_crossover = get_adx_di_crossover(
                            dip_val, din_val, prev_dip_val, prev_din_val,
                        )
                        if (
                            adx_di_crossover
                            and spread_val is not None
                            and prev_spread_val is not None
                        ):
                            leader = (
                                "+DI overtook −DI"
                                if adx_di_crossover == "Bullish"
                                else "−DI overtook +DI"
                            )
                            adx_crossover_block = (
                                "<b>DI Crossover:</b> "
                                f"({adx_di_crossover}) {leader}, reversing the "
                                f"Spread from {prev_spread_val:+.2f} to "
                                f"{spread_val:+.2f} points.<br>"
                            )
                        # Already-confirmed full-history price/ADX event.
                        # DI alignment qualifies its meaning, not its existence.
                        # Never derive a swing or look ahead in the adapter.
                        if isinstance(extra_map, dict):
                            direction = extra_map.get("adx_visual_divergence")
                            pattern = extra_map.get("adx_visual_price_pattern")
                            expected_pattern = {
                                "Bullish": "lower_low", "Bearish": "higher_high",
                            }.get(direction)
                            alignment = extra_map.get("adx_visual_di_alignment")
                            if expected_pattern == pattern and alignment in ("Aligned", "Contrary", "Tied"):
                                try:
                                    old_price = float(extra_map["adx_visual_prior_price"])
                                    new_price = float(extra_map["adx_visual_current_price"])
                                    old_peak = float(extra_map["adx_visual_prior_adx_peak"])
                                    new_peak = float(extra_map["adx_visual_current_adx_peak"])
                                    old_date = pd.Timestamp(extra_map["adx_visual_prior_pivot"])
                                    new_date = pd.Timestamp(extra_map["adx_visual_current_pivot"])
                                    confirmed = pd.Timestamp(extra_map["adx_visual_confirmation"])
                                    if (
                                        all(np.isfinite(n) for n in (old_price, new_price, old_peak, new_peak))
                                        and new_peak < old_peak
                                        and ((new_price < old_price) if direction == "Bullish"
                                             else (new_price > old_price))
                                        and confirmed.strftime("%Y-%m-%d") == str(d_raw)[:10]
                                    ):
                                        adx_visual_divergence = direction
                                        price_move = "lower swing low" if direction == "Bullish" else "higher swing high"
                                        actor = "Bears" if direction == "Bullish" else "Bulls"
                                        opposite = "Bulls" if direction == "Bullish" else "Bears"
                                        if alignment == "Aligned":
                                            interpretation = (
                                                f"{actor} still control direction, but trend strength "
                                                "did not confirm the new price extreme."
                                            )
                                        elif alignment == "Contrary":
                                            interpretation = (
                                                f"{opposite} now control directional movement; "
                                                "this price/ADX mismatch does not establish a new trend."
                                            )
                                        else:
                                            interpretation = (
                                                "Neither DI currently leads; ADX alone cannot "
                                                "establish trend direction."
                                            )
                                        divergence_text = (
                                            f"({direction}) Price made a {price_move} "
                                            f"(${old_price:.2f} → ${new_price:.2f}; "
                                            f"{old_date.month}/{old_date.day} → {new_date.month}/{new_date.day}); "
                                            f"nearby ADX({adx_period}) peaks fell "
                                            f"({old_peak:.2f} → {new_peak:.2f}). "
                                            + interpretation
                                        )
                                        adx_visual_divergence_block = (
                                            "<b>Price/ADX Divergence:</b> "
                                            + _wrap_hover_text(divergence_text, width=82) + "<br>"
                                        )
                                except (KeyError, ValueError, TypeError, OverflowError):
                                    pass
                            spread_style = extra_map.get("adx_visual_spread_style")
                            spread_leader = extra_map.get("adx_visual_spread_leader")
                            if (
                                spread_style in ("Widening", "Narrowing")
                                and spread_leader in ("Bulls", "Bears")
                                and adx_di_crossover is None
                            ):
                                adx_visual_spread_style = spread_style
                                movement = ("gaining control" if spread_style == "Widening"
                                            else "losing some control")
                                font_color = "Blue" if spread_style == "Widening" else "Red"
                                adx_visual_spread_block = (
                                    f"<b>Spread Color:</b> ({font_color}) {spread_leader} are {movement} "
                                    "for two consecutive DI moves (ADX >20).<br>"
                                )
                        price_column = (
                            "Adj Close" if "Adj Close" in current_row
                            else "Close"
                        )
                        interpreted = get_adx_development_interpretation(
                            adx_period, adx_state, s, all_state_rules,
                            v, dip_val, din_val,
                            prev_v, prev_dip_val, prev_din_val,
                            current_row.get(price_column),
                            prev_row.get(price_column),
                        )
                        if interpreted:
                            context_text, bottom_text = interpreted
                            adx_interpretation_block = (
                                "<b>Context Interpretation:</b> "
                                + _wrap_hover_text(context_text, width=88) + "<br>"
                            )
                            if bottom_text:
                                adx_interpretation_block += (
                                    "<b>Bottom-line:</b> "
                                    + _wrap_hover_text(bottom_text, width=88)
                                    + "<br>"
                                )

            # ----------------------------
            # Preformatted hover fragments ('Indicator'-row)
            # ----------------------------
            if key.startswith("CMF_"):
                cmf_delta_display = (
                    delta_abs * 100.0
                    if delta_abs is not None
                    else None
                )

                # Suppress relative change when the prior raw value would
                # round to 0.0 on the one-decimal display scale. This avoids
                # enormous or undefined percentages around the zero line.
                cmf_delta_pct = delta_pct

                if not _is_missing(prev_v):
                    try:
                        if abs(float(prev_v)) < 0.0005:
                            cmf_delta_pct = None
                    except Exception:
                        cmf_delta_pct = None

                delta_abs_fmt = format_signed_number(
                    cmf_delta_display,
                    decimals=1,
                )
                delta_pct_suffix = (
                    " ("
                    + format_signed_percent(
                        cmf_delta_pct,
                        decimals=1,
                    )
                    + ")"
                    if cmf_delta_pct is not None
                    else ""
                )
                delta_unit_suffix = ""

            elif key.startswith("BB_PCT_B"):
                # %B raw fraction is displayed ×100; its absolute delta must
                # use the same units. Relative percentage remains unchanged.
                pct_b_delta_display = (
                    delta_abs * 100.0 if delta_abs is not None else None
                )
                delta_abs_fmt = format_signed_number(
                    pct_b_delta_display, decimals=1,
                )
                delta_pct_suffix = (
                    " (" + format_signed_percent(delta_pct, decimals=1) + ")"
                    if delta_pct is not None else ""
                )
                delta_unit_suffix = ""

            elif key.startswith("BB_BW"):
                bb_bw_delta_display = (
                    delta_abs * 100.0
                    if delta_abs is not None
                    else None
                )

                delta_abs_fmt = format_signed_number(
                    bb_bw_delta_display,
                    decimals=2,
                )
                delta_pct_suffix = (
                    " ("
                    + format_signed_percent(
                        delta_pct,
                        decimals=1,
                    )
                    + ")"
                    if delta_pct is not None
                    else ""
                )
                delta_unit_suffix = ""

            elif key.startswith("ROC_"):
                roc_delta_display = (
                    delta_abs * 100.0
                    if delta_abs is not None
                    else None
                )

                delta_abs_fmt = format_signed_number(
                    roc_delta_display,
                    decimals=2,
                )
                delta_pct_suffix = (
                    " ("
                    + format_signed_percent(
                        delta_pct,
                        decimals=1,
                    )
                    + ")"
                    if delta_pct is not None
                    else ""
                )
                delta_unit_suffix = (
                    " pps"
                    if roc_delta_display is not None
                    else ""
                )

            else:
                delta_abs_fmt = format_signed_number(
                    delta_abs,
                    decimals=2,
                )
                delta_pct_suffix = (
                    " ("
                    + format_signed_percent(
                        delta_pct,
                        decimals=1,
                    )
                    + ")"
                    if delta_pct is not None
                    else ""
                )
                delta_unit_suffix = ""

            delta_line = "" if _is_crossover_key(key) else (
                f"Δ vs prior day: "
                f"{delta_abs_fmt}"
                f"{delta_unit_suffix}"
                f"{delta_pct_suffix}<br>"
            )
            trend_line = "" if _is_crossover_key(key) else (f"Trend: {trend}<br>" if trend else "")
            if key.startswith("HMA_"):
                signal_line = (
                    f"<b>Signal:</b> {signal_display_label}<br>"
                    if signal_display_label
                    else ""
                )
            else:
                signal_line = (
                    f"<br><b>Signal:</b> {signal_display_label}<br>"
                    if signal_display_label
                    else ""
                )

            # Approved BBP Downside Exhaustion layout uses one shared hover
            # fragment in all three consumers; normal fallback remains intact.
            if key.startswith("BBP_DOWNSIDE_EXHAUSTION_") and not _is_missing(s):
                try:
                    exhaustion_period = int(key.rsplit("_", 1)[1])
                except (ValueError, IndexError):
                    exhaustion_period = None
                exhaustion_explanation = (
                    get_bbp_exhaustion_hover_explanation(
                        exhaustion_period,
                        score_to_rule_key(s),
                        all_state_rules,
                        current_bbp=v,
                        bbp_decline=extra_map.get("bbp_3bar_decline"),
                        bbp_atr_ratio=extra_map.get("bbp_3bar_decline_atr_ratio"),
                        ema_decline=extra_map.get("ema_5bar_decline"),
                        ema_atr_ratio=extra_map.get("ema_5bar_decline_atr_ratio"),
                        consecutive_decline=extra_map.get("bbp_3bar_consecutive_decline"),
                    ) if isinstance(extra_map, dict) else None
                )
                if exhaustion_explanation and bbp_exhaustion_context_block:
                    exhaustion_rule, exhaustion_context = exhaustion_explanation
                    # Original metrics are already formatted upstream and remain
                    # byte-for-byte identical; only their placement changes.
                    metrics = bbp_exhaustion_context_block[4:-4]
                    bbp_exhaustion_context_block = (
                        "<b>Rule:</b> " + _wrap_hover_text(exhaustion_rule, width=80) + "<br>"
                        + "<br><b>Context Interpretation</b><br>"
                        + metrics + "<br>"
                        + exhaustion_context.replace(
                            "<br><b>Context Interpretation</b><br>", "", 1
                        )
                    )
                    rule_text = ""

            # CCI approved display semantics: do not change score, raw value,
            # existing delta/percentage fields, or upstream event detection.
            if key.startswith("CCI_") and isinstance(extra_map, dict):
                try:
                    cci_period = int(key.split("_", 1)[1])
                except (ValueError, IndexError):
                    cci_period = -1
                cci_state = score_to_rule_key(s)
                cci_evidence_keys = (
                    "cci_divergence_prior_pivot_date",
                    "cci_divergence_current_pivot_date",
                    "cci_divergence_prior_price",
                    "cci_divergence_current_price",
                    "cci_divergence_prior_cci",
                    "cci_divergence_current_cci",
                    "cci_divergence_price_basis",
                )
                cci_pivots = {
                    field: extra_map[field] for field in cci_evidence_keys
                    if field in extra_map
                }
                cci_rule = get_cci_rule_explanation(
                    cci_period, cci_state, s, all_state_rules, v
                )
                cci_context = get_cci_context_interpretation(
                    cci_period, cci_state, s, all_state_rules, v,
                    extra_map.get("cci_prior_value"),
                    cci_divergence_value, cci_zero_line_crossover_value,
                    cci_pivots,
                )
                if cci_rule:
                    rule_text = cci_rule
                if cci_context is not None and cci_rule:
                    level, development, bottom_line = cci_context
                    divergence_display = (
                        _format_cci_divergence_evidence(
                            cci_divergence_value, cci_pivots
                        ) if cci_divergence_value is not None else "Unavailable"
                    )
                    crossover_display = (
                        cci_zero_line_crossover_value
                        if cci_zero_line_crossover_value is not None
                        else "Unavailable"
                    )
                    cci_interpretation_block = (
                        "<b>Context Interpretation:</b><br>"
                        f"<b>Divergence:</b> {divergence_display}<br>"
                        f"<b>Zero-line Crossover:</b> {crossover_display}<br>"
                        "<br><b>CCI Level — Relative Position</b><br>"
                        + _wrap_hover_text(level, width=80)
                        + "<br><b>Momentum — Current Development</b><br>"
                        + _wrap_hover_text(development, width=80)
                        + "<br><b>Bottom-line</b><br>"
                        + _wrap_hover_text(bottom_line, width=80)
                        + "<br>"
                    )
                    cci_context_block = ""  # Replaced by approved ordering.
                    # Keep generic fields unchanged for every other indicator.
                    signal_line = str(signal_line).removeprefix("<br>")
                    delta_line = _bold_hover_prefix(delta_line, "Δ vs prior day")
                    trend_line = _bold_hover_prefix(trend_line, "Trend")
            # Guarded Bollinger Rule: validate the actual %B value, score,
            # and entire active five-state rulebook. For BW, these come from
            # the sibling %B observation; BW's own s/score stays Neutral / 0.
            bb_rule = None
            bb_companion_score = None
            if key.startswith(("BB_PCT_B", "BB_BW")):
                bb_variant = _rulebook_param_key(key)
                bb_value = v
                bb_score = s
                bb_rules = all_state_rules
                if key.startswith("BB_BW"):
                    bb_value = _to_float_or_none(
                        extra_map.get("bb_pct_b_companion_value")
                    ) if isinstance(extra_map, dict) else None
                    candidate = extra_map.get("bb_pct_b_companion_score") if isinstance(extra_map, dict) else None
                    bb_score = (
                        candidate if isinstance(candidate, int)
                        and not isinstance(candidate, bool)
                        and candidate in (-2, -1, 0, 1, 2) else None
                    )
                    if bb_score is not None:
                        _, _, _, bb_rules = _find_rule_block(key, bb_score)
                bb_rule = get_bollinger_pct_b_rule_explanation(
                    bb_variant, score_to_rule_key(bb_score), bb_score,
                    bb_rules, bb_value,
                ) if bb_value is not None and bb_score is not None else None
                if bb_rule:
                    rule_text = bb_rule
                    if key.startswith("BB_BW"):
                        bb_companion_score = bb_score

            rule_block = _format_hover_block(
                "Rule (%B)" if key.startswith("BB_BW") else "Rule",
                rule_text, width=80,
            )
            if key.startswith("ADX_") and rule_text:
                rule_block = _compact_hover_rule(rule_block).removeprefix("<br>")
                delta_line = _bold_hover_prefix(delta_line, "Δ vs prior day")
                trend_line = _bold_hover_prefix(trend_line, "Trend")
                # Bold the inline price/volume labels without changing their values.
                delta_line = delta_line.replace(" | Price:", " | <b>Price:</b>").replace(
                    " | Vol:", " | <b>Vol:</b>"
                )
                trend_line = trend_line.replace(" | Price:", " | <b>Price:</b>").replace(
                    " | Vol:", " | <b>Vol:</b>"
                )
                signal_line = signal_line.removeprefix("<br>")
            if key.startswith(("BB_PCT_B", "BB_BW")):
                rule_block = _compact_hover_rule(rule_block)
                delta_line = _bold_hover_prefix(delta_line, "Δ vs prior day")
                trend_line = _bold_hover_prefix(trend_line, "Trend")
                signal_line = signal_line.removeprefix("<br>")
                if key.startswith("BB_BW"):
                    companion_label = (
                        score_to_label(bb_companion_score)
                        if bb_companion_score is not None else "Unavailable"
                    )
                    signal_line = f"<b>Signal (%B):</b> {companion_label}<br>"
            if key.startswith("CMF_"):
                # Compact CMF layout keeps all approved labels on one line.
                rule_block = _compact_hover_rule(rule_block).removeprefix("<br>")
                delta_line = _bold_hover_prefix(delta_line, "Δ vs prior day")
                trend_line = _bold_hover_prefix(trend_line, "Trend")
            if cci_interpretation_block:
                rule_block = _compact_hover_rule(rule_block)
                rule_block = rule_block.removeprefix("<br>")
            notes_block = _format_hover_block("Notes", rule_notes, width=80)
            definition_block = _format_hover_block("Definition", definition, width=78)
            how_to_read_block = _format_hover_block("How to Read", how_to_read, width=80)
            if key.startswith("ADX_") and adx_interpretation_block:
                # Preserve all educational fields while reclaiming vertical space.
                notes_block = notes_block.replace(
                    "<br><b>Notes:</b><br>", "<br><b>Notes:</b> ", 1
                )
                definition_block = definition_block.replace(
                    "<br><b>Definition:</b><br>", "<br><b>Definition:</b> ", 1
                )
                how_to_read_block = how_to_read_block.replace(
                    "<br><b>How to Read:</b><br>", "<br><b>How to Read:</b> ", 1
                )

            # indicator rows do not use volume hover fields
            volume_block = ""
            volume_vs_avg_block = ""

            # CROSSOVER: Custom hover content using already-computed MA context.
            # This avoids treating the event value itself as an EMA/SMA value.
            if _is_crossover_key(key):
                spec = crossover_specs.get(key, {})
                current_row = _lookup_hover_mapping(ohlcv_by_date, d_raw, {})
                prev_date = raw_dates[idx - 1] if idx > 0 else None
                prev_row = (
                    _lookup_hover_mapping(ohlcv_by_date, prev_date, {})
                    if prev_date is not None
                    else {}
                )

                fast_col = spec.get("fast_col")
                slow_col = spec.get("slow_col")
                fast_label = spec.get("fast_label", "Fast MA")
                slow_label = spec.get("slow_label", "Slow MA")

                fast_val = current_row.get(fast_col) if isinstance(current_row, dict) else None
                slow_val = current_row.get(slow_col) if isinstance(current_row, dict) else None
                prev_fast_val = prev_row.get(fast_col) if isinstance(prev_row, dict) else None
                prev_slow_val = prev_row.get(slow_col) if isinstance(prev_row, dict) else None

                price_val = price_by_date.get(d_raw)
                prev_price_val = price_by_date.get(prev_date) if prev_date is not None else None

                spread_val = None
                prev_spread_val = None

                fast_float = _to_float_or_none(fast_val)
                slow_float = _to_float_or_none(slow_val)
                prev_fast_float = _to_float_or_none(prev_fast_val)
                prev_slow_float = _to_float_or_none(prev_slow_val)

                if fast_float is not None and slow_float is not None:
                    spread_val = fast_float - slow_float

                if prev_fast_float is not None and prev_slow_float is not None:
                    prev_spread_val = prev_fast_float - prev_slow_float

                event_direction = _event_direction(v)
                event_value = _to_float_or_none(v)
                days_since = _days_since_last_crossover(values, raw_dates, idx)

                cross_type = _resolve_crossover_cross_type(
                    event_value=v,
                    spread_value=spread_val,
                )

                spread_line = _format_value_with_delta(
                    label="Spread",
                    curr_value=spread_val,
                    prev_value=prev_spread_val,
                    decimals=2,
                )

                price_line = _format_value_with_delta(
                    label="Price",
                    curr_value=price_val,
                    prev_value=prev_price_val,
                    decimals=2,
                    prefix="$",
                )

                if spread_line and price_line:
                    crossover_summary_line = f"{spread_line} | {price_line}"
                elif spread_line:
                    crossover_summary_line = spread_line
                elif price_line:
                    crossover_summary_line = price_line
                else:
                    crossover_summary_line = ""

                crossover_summary_block = (
                    f"{crossover_summary_line}<br>"
                    if crossover_summary_line
                    else ""
                )

                parts = []

                spread_pct_line = _format_spread_pct_of_price_line(
                    spread_value=spread_val,
                    price_value=price_val,
                    prev_spread_value=prev_spread_val,
                    prev_price_value=prev_price_val,
                )
                if spread_pct_line:
                    parts.append(spread_pct_line)
                    parts.append("")

                fast_line = _format_ma_vs_price_line(
                    label="Fast MA",
                    ma_value=fast_val,
                    price_value=price_val,
                )
                if fast_line:
                    parts.append(fast_line)

                slow_line = _format_ma_vs_price_line(
                    label="Slow MA",
                    ma_value=slow_val,
                    price_value=price_val,
                )
                if slow_line:
                    parts.append(slow_line)

                parts.append("")

                parts.append(f"Cross type: {cross_type}")

                close_history = _lookup_hover_mapping(close_history_by_date, d_raw, [])
                projected_bars_line, projected_level_line = (
                    _build_constant_close_projection_lines(
                        spec=spec,
                        close_history=close_history,
                        fast_value=fast_val,
                        slow_value=slow_val,
                        current_price=price_val,
                        spread_value=spread_val,
                        event_value=v,
                    )
                )

                required_price_line, required_move_line, estimated_days_line = (
                    _build_crossover_projection_lines(
                        spec=spec,
                        current_row=current_row,
                        fast_value=fast_val,
                        slow_value=slow_val,
                        current_price=price_val,
                        event_value=v,
                        spread_value=spread_val,
                        prev_spread_value=prev_spread_val,
                    )
                )

                parts.append(projected_bars_line)
                parts.append(projected_level_line)
                parts.append("")
                parts.append(required_price_line)
                parts.append(required_move_line)
                parts.append(estimated_days_line)
                parts.append("")

                parts.append(f"Event: {event_direction}")

                if event_value is not None:
                    parts.append(f"Event value: {event_value:.0f}")

                if days_since is not None:
                    parts.append(f"Days since last crossover: {days_since}")
                else:
                    parts.append("Days since last crossover: N/A - no prior event in window")

                parts.append("Condition:")
                parts.append("Bullish = prior spread <= 0 and current spread > 0")
                parts.append("Bearish = prior spread >= 0 and current spread < 0")

                crossover_context_block = "<br>".join(parts) + "<br>"

                if spread_val is not None:
                    crossover_spread = spread_val
                    crossover_cell_text = format_signed_number(spread_val, decimals=2)

            # BOLLINGERS: Custom hover content (deltas)
            #if key in {"BB_PCT_B", "BB_BW"} and isinstance(extra_map, dict) and extra_map:
            if key in {"BB_PCT_B_ST", "BB_BW_ST", "BB_PCT_B", "BB_BW", "BB_PCT_B_LT", "BB_BW_LT"} and isinstance(extra_map, dict):
                parts = []
                current_price = price_by_date.get(d_raw)

                try:
                    current_price = float(current_price) if not _is_missing(current_price) else None
                except Exception:
                    current_price = None

                for band_key, label_txt in (("mid", "Mid"), ("upper", "Upper"), ("lower", "Lower")):
                    band_val = extra_map.get(band_key)
                    if _is_missing(band_val):
                        continue

                    pct_vs_price = None
                    if current_price not in (None, 0):
                        try:
                            pct_vs_price = ((float(band_val) / float(current_price)) - 1.0) * 100.0
                        except Exception:
                            pct_vs_price = None

                    if pct_vs_price is None:
                        parts.append(f"{label_txt}: {float(band_val):.2f}")
                    else:
                        parts.append(f"{label_txt}: {float(band_val):.2f} ({pct_vs_price:+.1f}% vs. Price)")

                if parts:
                    band_context_block = "<br>" + "<br>".join(parts) + "<br>"

                # Shared state/development/breach/Bottom-line presentation.
                # BW displays its own numeric value in the opening; the
                # companion %B signal/rule are explicitly labeled above.
                if key.startswith(("BB_PCT_B", "BB_BW")):
                    # All values and event semantics originate upstream.
                    # Each line has one information job; this block appears
                    # AFTER Signal/Rule in all three heatmap consumers.
                    def _bb_number(name: str) -> Optional[float]:
                        return _to_float_or_none(extra_map.get(name))

                    lines = []
                    width = _bb_number("bandwidth_value")
                    delta_1d = _bb_number("bandwidth_delta_1d")
                    rel_1d = _bb_number("bandwidth_relative_change")
                    if key.startswith("BB_BW"):
                        # The row's Value already supplies current Bandwidth.
                        pass
                    elif width is not None:
                        suffix = ""
                        if delta_1d is not None:
                            movement = (
                                "Rising" if delta_1d > 0 else
                                "Falling" if delta_1d < 0 else "Flat"
                            )
                            suffix = f" ({delta_1d * 100:+.2f}"
                            if rel_1d is not None:
                                suffix += f", {rel_1d * 100:+.1f}%"
                            suffix += f" | {movement})"
                        lines.append(
                            f"<b>Bandwidth:</b> {width * 100:.2f}{suffix}"
                        )
                    elif key.startswith("BB_PCT_B"):
                        lines.append("<b>Bandwidth:</b> Unavailable")

                    state = extra_map.get("volatility_state")
                    percentile = _bb_number("bandwidth_percentile")
                    lines.append(
                        "<b>Bandwidth State:</b> "
                        + _display_bollinger_bw_state(state, percentile)
                    )

                    bw_direction = extra_map.get("bandwidth_direction")
                    lines.append(
                        "<b>Bandwidth Change (1D):</b> "
                        + (bw_direction if bw_direction in (
                            "Expanding", "Contracting", "Stable"
                        ) else "Unavailable")
                    )

                    delta_5d = _bb_number("bandwidth_delta_5d")
                    rel_5d = _bb_number("bandwidth_relative_5d")
                    streak = extra_map.get("bandwidth_direction_streak")
                    streak_exact = extra_map.get("bandwidth_streak_exact")
                    if delta_5d is not None and rel_5d is not None:
                        development = (
                            f"{delta_5d * 100:+.2f} points "
                            f"({rel_5d * 100:+.1f}%) over 5 sessions"
                        )
                        if (
                            bw_direction in ("Expanding", "Contracting")
                            and isinstance(streak, int) and not isinstance(streak, bool)
                            and streak > 0
                        ):
                            known = "" if streak_exact is True else "at least "
                            development += (
                                f"; {known}{streak} consecutive "
                                f"{bw_direction} sessions"
                            )
                        if extra_map.get("bandwidth_compression_exit") is True:
                            development += "; Compression Exit today"
                    else:
                        development = "Unavailable"
                    lines.append(
                        "<b>Bandwidth Development:</b> "
                        + _wrap_hover_text(development, width=80)
                    )

                    breach = extra_map.get("bb_breach_status")
                    allowed_breach = {
                        "Fresh Lower Breach", "Continuing Lower Breach",
                        "Lower-Band Re-entry", "Fresh Upper Breach",
                        "Continuing Upper Breach", "Upper-Band Re-entry",
                        "No Active Breach", "Transition Unavailable",
                        "Outside Lower Band (Onset Unknown)",
                        "Outside Upper Band (Onset Unknown)",
                    }
                    if breach not in allowed_breach:
                        breach = "Unavailable"
                    count = extra_map.get("bb_breach_count")
                    exact = extra_map.get("bb_breach_count_exact")
                    if breach.startswith("Continuing ") and (
                        isinstance(count, int) and not isinstance(count, bool)
                        and count >= 2
                    ):
                        qualifier = "" if exact is True else "at least "
                        breach += f" ({qualifier}{count} consecutive closes)"
                    lines.append(f"<b>Breach Status:</b> {breach}")

                    variant = _rulebook_param_key(key)
                    bottom_score = (
                        bb_companion_score if key.startswith("BB_BW") else s
                    )
                    bottom_value = (
                        _bb_number("bb_pct_b_companion_value")
                        if key.startswith("BB_BW") else v
                    )
                    bottom_rules = (
                        _find_rule_block(key, bottom_score)[3]
                        if key.startswith("BB_BW") and bottom_score is not None
                        else all_state_rules
                    )
                    state_key = score_to_rule_key(bottom_score)
                    bottom = get_bollinger_pct_b_bottom_line(
                        variant, state_key, bottom_score, bottom_rules, bottom_value,
                        breach_status=extra_map.get("bb_breach_status"),
                        breach_count=extra_map.get("bb_breach_count"),
                        breach_count_exact=extra_map.get("bb_breach_count_exact"),
                        bandwidth_state=state,
                        bandwidth_percentile=percentile,
                        bandwidth_direction=bw_direction,
                        bandwidth_relative_5d=rel_5d,
                        bandwidth_direction_streak=streak,
                        bandwidth_compression_exit=extra_map.get(
                            "bandwidth_compression_exit"
                        ),
                    ) if bb_rule else None
                    if bottom:
                        lines.append(
                            "<b>Bottom-line:</b> "
                            + _wrap_hover_text(bottom, width=80)
                        )
                    bb_pct_b_post_rule_block = "<br>".join(lines) + "<br>"

            volume_value = None
            volume_delta = None
            volume_delta_pct = None

            # Generic SCD Single Indicator volume context.
            #
            # Consume already-loaded OHLCV only. These values are factual
            # display context and do not affect indicator computation,
            # signal truth, scores, or rule semantics.
            #
            # Crossover event rows intentionally retain their specialized
            # hover and do not consume this generic two-line header.
            if not _is_crossover_key(key):
                current_volume_row = _lookup_hover_mapping(
                    ohlcv_by_date,
                    d_raw,
                    {},
                )

                prev_volume_date = (
                    raw_dates[idx - 1]
                    if idx > 0
                    else None
                )

                prev_volume_row = (
                    _lookup_hover_mapping(
                        ohlcv_by_date,
                        prev_volume_date,
                        {},
                    )
                    if prev_volume_date is not None
                    else {}
                )

                if (
                    idx == 0
                    and key.startswith(("MACD_", "ROC_"))
                    and first_visible_prior_ohlcv
                ):
                    prev_volume_row = first_visible_prior_ohlcv

                volume_value = _to_float_or_none(
                    current_volume_row.get("Volume")
                    if isinstance(
                        current_volume_row,
                        dict,
                    )
                    else None
                )

                prev_volume_value = _to_float_or_none(
                    prev_volume_row.get("Volume")
                    if isinstance(
                        prev_volume_row,
                        dict,
                    )
                    else None
                )

                if (
                    volume_value is not None
                    and prev_volume_value is not None
                ):
                    volume_delta = (
                        volume_value
                        - prev_volume_value
                    )

                    if prev_volume_value != 0:
                        volume_delta_pct = (
                            volume_delta
                            / prev_volume_value
                            * 100.0
                        )

            # ROC IVE hover uses the already-calculated full-history evidence.
            # This is display-only; no divergence or crossover is detected here.
            roc_event_block = ""
            # Verified per-cell event flags for sparse Plotly overlays.
            # Only the already-validated ROC hover path may set these.
            roc_visual_crossover = None
            roc_visual_divergence = None
            roc_rvol_block = ""
            roc_standing_block = ""
            roc_interpretation_block = ""
            roc_value_line = ""
            if key.startswith("ROC_") and isinstance(extra_map, dict) and not _is_missing(v):
                try:
                    roc_period = int(key.split("_", 1)[1])
                except (ValueError, IndexError):
                    roc_period = -1
                roc_state = score_to_rule_key(s)
                approved_rule = get_roc_rule_explanation(
                    roc_period, roc_state, s, all_state_rules, v
                )
                if approved_rule is not None:
                    rule_text = approved_rule
                    rule_block = _compact_hover_rule(
                        _format_hover_block("Rule", rule_text, width=80)
                    ).removeprefix("<br>")
                    signal_line = str(signal_line).removeprefix("<br>")

                    roc_price = _to_float_or_none(extra_map.get("roc_price_current"))
                    prior_price = _to_float_or_none(extra_map.get("roc_price_prior"))
                    prior_roc = _to_float_or_none(extra_map.get("roc_prior_value"))
                    rvol = _to_float_or_none(extra_map.get("roc_relative_volume_20"))
                    current_val = _to_float_or_none(v)

                    def _roc_signed(raw: float, decimals: int = 2) -> str:
                        return f"{raw:+.{decimals}f}".replace("-", "−")

                    def _roc_display_date(raw: Any, with_year: bool = True) -> str:
                        ts = pd.Timestamp(raw)
                        return f"{ts.month}/{ts.day}/{str(ts.year)[-2:]}" if with_year else f"{ts.month}/{ts.day}"

                    # Event fields are dated upstream. Confirm all supplied
                    # geometry against the underlying numeric comparisons.
                    crossover = extra_map.get("roc_zero_line_crossover")
                    if crossover not in ("Positive", "Negative") or (
                        current_val is not None and (
                            (crossover == "Positive" and current_val <= 0)
                            or (crossover == "Negative" and current_val >= 0)
                        )
                    ):
                        crossover = None
                    if crossover:
                        roc_visual_crossover = crossover
                        side = "above" if crossover == "Positive" else "below"
                        roc_event_block += (
                            f"<b>Zero-line Crossover:</b> {crossover} confirmed today "
                            f"(3rd consecutive session {side} 0)<br>"
                        )

                    divergence = extra_map.get("roc_divergence")
                    price_move = roc_move = None
                    if divergence in ("Bullish", "Bearish"):
                        try:
                            date_old = pd.Timestamp(extra_map["roc_divergence_prior_pivot_date"])
                            date_new = pd.Timestamp(extra_map["roc_divergence_current_pivot_date"])
                            date_confirm = pd.Timestamp(extra_map["roc_divergence_confirmation_date"])
                            p0 = float(extra_map["roc_divergence_prior_price"])
                            p1 = float(extra_map["roc_divergence_current_price"])
                            r0 = float(extra_map["roc_divergence_prior_roc_fraction"])
                            r1 = float(extra_map["roc_divergence_current_roc_fraction"])
                            price_move = float(extra_map["roc_divergence_price_delta_pct"])
                            roc_move = float(extra_map["roc_divergence_roc_delta_pps"])
                            same_date = date_confirm.strftime("%Y-%m-%d") == str(d_raw)[:10]
                            valid = (
                                same_date and date_old < date_new < date_confirm
                                and all(np.isfinite(x) for x in (p0, p1, r0, r1, price_move, roc_move))
                                and p0 > 0 and p1 > 0
                                and abs(100 * (p1 / p0 - 1) - price_move) < 1e-6
                                and abs(100 * (r1 - r0) - roc_move) < 1e-6
                                and ((price_move >= 0.5 and roc_move <= -0.5)
                                     if divergence == "Bearish" else
                                     (price_move <= -0.5 and roc_move >= 0.5))
                            )
                            if not valid:
                                divergence = None
                        except (KeyError, ValueError, TypeError, OverflowError):
                            divergence = None
                    else:
                        divergence = None
                    if divergence:
                        roc_visual_divergence = divergence
                        same_year = date_old.year == date_new.year == date_confirm.year
                        label = "highs" if divergence == "Bearish" else "lows"
                        roc_event_block += (
                            f"<b>Divergence:</b> {divergence} "
                            f"({_roc_display_date(date_new, not same_year)} pivot, "
                            f"confirmed {_roc_display_date(date_confirm, not same_year)})<br>"
                            f"<b>Pivot {label}:</b> {_roc_display_date(date_old, not same_year)} "
                            f"(${p0:.2f}) → {_roc_display_date(date_new, not same_year)} "
                            f"(${p1:.2f}), {_roc_signed(price_move, 1)}%<br>"
                            f"<b>ROC at those {label}:</b> {_roc_signed(r0 * 100)}% "
                            f"→ {_roc_signed(r1 * 100)}%, {_roc_signed(roc_move)} pps<br>"
                        )

                    if rvol is not None and rvol >= 0:
                        change = (rvol - 1) * 100
                        relation = "below" if change < 0 else "above" if change > 0 else "at"
                        roc_rvol_block = (
                            "<b>Relative Volume (20 prior sessions):</b> "
                            f"{rvol:.2f}× ("
                            + (f"{abs(change):.0f}% {relation} average" if change else "at average")
                            + ")<br>"
                        )

                    stand = _to_float_or_none(extra_map.get("roc_historical_percentile"))
                    higher = _to_float_or_none(extra_map.get("roc_historical_higher_count"))
                    if stand is not None and higher is not None and 0 <= stand <= 100 and 0 <= higher <= 120:
                        rank = int(round(stand))
                        suffix = ("th" if rank % 100 in (11, 12, 13) else
                                  {1: "st", 2: "nd", 3: "rd"}.get(rank % 10, "th"))
                        roc_standing_block = (
                            f"<b>Historical ROC Standing:</b> {rank}{suffix} percentile "
                            f"(~{int(higher)}/120 observations were higher)<br>"
                        )

                    interpreted = get_roc_hover_interpretation(
                        roc_period, roc_state, s, all_state_rules, v,
                        prior_roc=prior_roc, price_today=roc_price,
                        price_yesterday=prior_price, rvol20=rvol,
                        crossover=crossover, divergence=divergence,
                        price_pivot_delta_pct=price_move if divergence else None,
                        roc_pivot_delta_pps=roc_move if divergence else None,
                    )
                    if interpreted is not None:
                        context_text, bottom_text = interpreted
                        roc_interpretation_block = (
                            "<b>Context Interpretation:</b> "
                            + _wrap_hover_text(context_text, width=88) + "<br>"
                            "<b>Bottom-line:</b> "
                            + _wrap_hover_text(bottom_text, width=88) + "<br>"
                        )
                    if current_val is not None:
                        roc_value_line = f"<b>Value:</b> {_roc_signed(current_val * 100)}%"
                        if roc_price is not None:
                            roc_value_line += f" | <b>Price:</b> ${roc_price:.2f}"
                        if volume_value is not None:
                            roc_value_line += f" | <b>Vol:</b> {_roc_compact_volume(volume_value, volume_value)}"
                        roc_value_line += "<br>"
                    # Override generic opening with canonical price and
                    # full-history ROC predecessor; all fields use bold labels.
                    if prior_roc is not None and current_val is not None:
                        delta_pps = 100 * (current_val - prior_roc)
                        relative_roc = (
                            f" ({_roc_signed(100 * (current_val - prior_roc) / abs(prior_roc), 1)}%)"
                            if prior_roc != 0 and prior_roc * current_val > 0 else ""
                        )
                        delta_line = (
                            "<b>Δ vs prior day:</b> "
                            f"{_roc_signed(delta_pps)} pps{relative_roc}"
                        )
                        if roc_price is not None and prior_price is not None and prior_price > 0:
                            delta_line += (
                                f" | <b>Price:</b> {_roc_signed(roc_price - prior_price).replace('+', '+$', 1).replace('−', '−$', 1)} "
                                f"({_roc_signed(100 * (roc_price / prior_price - 1), 1)}%)"
                            )
                        if volume_delta is not None:
                            volpct = (
                                f" ({_roc_signed(volume_delta_pct, 1)}%)"
                                if volume_delta_pct is not None else ""
                            )
                            delta_line += (
                                f" | <b>Vol:</b> {_roc_compact_volume(volume_delta, volume_value, signed=True)}{volpct}"
                            )
                        delta_line += "<br>"
                    else:
                        delta_line = ""
                    roc_trend = infer_trend(v, prior_roc)
                    price_trend = infer_trend(roc_price, prior_price)
                    volume_trend = infer_trend(volume_value, volume_value - volume_delta) if (
                        volume_value is not None and volume_delta is not None
                    ) else None
                    trend_line = f"<b>Trend:</b> {roc_trend}" if roc_trend else ""
                    if trend_line and price_trend:
                        trend_line += f" | <b>Price:</b> {price_trend}"
                    if trend_line and volume_trend:
                        trend_line += f" | <b>Vol:</b> {volume_trend}"
                    if trend_line:
                        trend_line += "<br>"
                    # ROC Notes are rulebook-owned; adjust only their inline layout.
                    notes_block = notes_block.replace(
                        "<br><b>Notes:</b><br>", "<b>Notes:</b> ", 1
                    )
                    # ROC shares the authoritative INDICATOR_DEFS text; only
                    # the approved inline footer presentation differs.
                    definition_block = definition_block.replace(
                        "<br><b>Definition:</b><br>", "<b>Definition:</b> ", 1
                    )
                    how_to_read_block = how_to_read_block.replace(
                        "<br><b>How to Read:</b><br>", "<b>How to Read:</b> ", 1
                    )

            # MFI: use the same validated full-history evidence for every view.
            # All numeric and structural facts remain owned by technical.py.
            mfi_hover = {}
            if key.startswith("MFI_") and isinstance(extra_map, dict):
                mfi_hover = build_mfi_hover_presentation(
                    indicator_key=key, date=d_raw, value=v, score=s,
                    active_rules=all_state_rules, extras=extra_map,
                )
                if mfi_hover:
                    delta_line = mfi_hover["delta_line"]
                    trend_line = mfi_hover["trend_line"]
                    signal_line = signal_line.removeprefix("<br>")
                    rule_block = _compact_hover_rule(rule_block).removeprefix("<br>")
                    notes_block = notes_block.replace(
                        "<br><b>Notes:</b><br>", "<b>Notes:</b> ", 1
                    )
                    definition_block = definition_block.replace(
                        "<br><b>Definition:</b><br>", "<b>Definition:</b> ", 1
                    )
                    # Keep rulebook metadata authoritative. Condense only the
                    # MFI hover footer; detailed explanations belong in MFI.md.
                    notes_block = (
                        "<b>Notes:</b> Cross-check: SMA(200), OBV, RSI, "
                        "Bollinger Bands.<br>"
                    )
                    how_to_read_block = (
                        "<b>How to Read:</b> Blue/red value: bullish/bearish "
                        "divergence; black ▲/▼: bullish/bearish failure swing. "
                        "See 'Indicator Definitions'.<br>"
                    )

            # Preserve the existing VWMA-specific aliases for compatibility
            # with the already-verified VWMA hover implementation.
            vwma_volume_value = (
                volume_value
                if key.startswith("VWMA_")
                else None
            )
            vwma_volume_delta = (
                volume_delta
                if key.startswith("VWMA_")
                else None
            )
            vwma_volume_delta_pct = (
                volume_delta_pct
                if key.startswith("VWMA_")
                else None
            )

            # MVA: Custom hover content.
            #
            # VWMA consumes upstream-derived semantic context from technical.py.
            # Keep Price vs VWMA before Signal. The remaining VWMA context is
            # carried separately so the UI can place it immediately after Signal.
            # SMA / EMA / HMA retain the existing generic price-vs-MA display.
            if (
                key.startswith("VWMA_")
                and isinstance(extra_map, dict)
            ):
                current_price = price_by_date.get(d_raw)

                try:
                    current_price = (
                        float(current_price)
                        if not _is_missing(current_price)
                        else None
                    )
                except Exception:
                    current_price = None

                try:
                    ma_value = (
                        float(v)
                        if not _is_missing(v)
                        else None
                    )
                except Exception:
                    ma_value = None

                diff_abs = None
                diff_pct = None

                if (
                    current_price is not None
                    and ma_value not in (
                        None,
                        0,
                    )
                ):
                    try:
                        diff_abs = (
                            current_price
                            - ma_value
                        )
                    except Exception:
                        diff_abs = None

                    try:
                        diff_pct = (
                            (
                                current_price
                                / ma_value
                            )
                            - 1.0
                        ) * 100.0
                    except Exception:
                        diff_pct = None

                if diff_abs is not None:
                    pct_suffix = (
                        f" ({diff_pct:+.1f}%)"
                        if diff_pct is not None
                        else ""
                    )

                    ma_context_block = (
                        "Price vs. MA: "
                        f"{diff_abs:+.2f}"
                        f"{pct_suffix}"
                        "<br>"
                    )

                vwma_post_signal_lines = []

                spread_abs = extra_map.get(
                    "vwma_sma_spread_abs"
                )

                spread_pct = extra_map.get(
                    "vwma_sma_spread_pct"
                )

                spread_direction = extra_map.get(
                    "vwma_sma_spread_direction"
                )

                if not _is_missing(spread_pct):
                    try:
                        spread_line = (
                            "VWMA vs SMA: "
                        )

                        if not _is_missing(
                            spread_abs
                        ):
                            spread_line += (
                                f"{float(spread_abs):+.2f} "
                                f"({float(spread_pct):+.2f}%)"
                            )
                        else:
                            spread_line += (
                                f"{float(spread_pct):+.2f}%"
                            )

                        if spread_direction in {
                            "Rising",
                            "Falling",
                            "Unchanged",
                        }:
                            spread_line += (
                                f" | Spread {spread_direction}"
                            )

                        vwma_post_signal_lines.append(
                            spread_line
                        )
                    except (TypeError, ValueError):
                        pass

                vwma_direction = extra_map.get(
                    "vwma_direction"
                )

                sma_direction = extra_map.get(
                    "sma_direction"
                )

                if (
                    vwma_direction in {
                        "Rising",
                        "Falling",
                        "Unchanged",
                    }
                    and sma_direction in {
                        "Rising",
                        "Falling",
                        "Unchanged",
                    }
                ):
                    vwma_post_signal_lines.append(
                        "1D Direction: "
                        f"VWMA {vwma_direction} | "
                        f"SMA {sma_direction}"
                    )

                volume_ratio = extra_map.get(
                    "vwma_volume_ratio"
                )

                volume_percentile = extra_map.get(
                    "volume_percentile_120"
                )

                volume_avg_period = extra_map.get(
                    "vwma_volume_avg_period"
                )

                vwma_volume_extreme_event_value = extra_map.get(
                    "vwma_volume_extreme_event"
                )

                if vwma_volume_extreme_event_value not in {
                    "high_up",
                    "high_down",
                    "low_up",
                    "low_down",
                }:
                    vwma_volume_extreme_event_value = None

                if not _is_missing(volume_ratio):
                    try:
                        volume_line = (
                            "Volume Activity: "
                            f"{float(volume_ratio):.2f}×"
                        )

                        if not _is_missing(
                            volume_avg_period
                        ):
                            try:
                                volume_line += (
                                    f" {int(volume_avg_period)}D avg"
                                )
                            except (
                                TypeError,
                                ValueError,
                            ):
                                pass

                        if not _is_missing(
                            volume_percentile
                        ):
                            try:
                                percentile_int = int(
                                    round(
                                        float(
                                            volume_percentile
                                        )
                                    )
                                )

                                if (
                                    10
                                    <= percentile_int % 100
                                    <= 20
                                ):
                                    ordinal_suffix = "th"
                                else:
                                    ordinal_suffix = {
                                        1: "st",
                                        2: "nd",
                                        3: "rd",
                                    }.get(
                                        percentile_int % 10,
                                        "th",
                                    )

                                volume_line += (
                                    " | "
                                    f"{percentile_int}"
                                    f"{ordinal_suffix} pct"
                                )
                            except (
                                TypeError,
                                ValueError,
                            ):
                                pass

                        volume_event_display = {
                            "high_up": "High ▲ | Price Up",
                            "high_down": "High ▲ | Price Down",
                            "low_up": "Low ▼ | Price Up",
                            "low_down": "Low ▼ | Price Down",
                        }.get(
                            vwma_volume_extreme_event_value
                        )

                        if volume_event_display:
                            volume_line += (
                                f" | {volume_event_display}"
                            )

                        vwma_post_signal_lines.append(
                            volume_line
                        )
                    except (TypeError, ValueError):
                        pass

                # Explanation layer reads authoritative upstream score and
                # context values. It never recalculates VWMA classification.
                try:
                    vwma_period = int(key.split("_", 1)[1])
                except (ValueError, IndexError):
                    vwma_period = None
                vwma_state = score_to_rule_key(s)
                if vwma_period is not None and vwma_state:
                    curated = get_vwma_rule_explanation(
                        vwma_period,
                        vwma_state,
                        all_state_rules,
                        extra_map.get("vwma_sma_spread_atr"),
                        spread_direction,
                    )
                    if curated:
                        rule_text = curated
                        rule_block = _format_hover_block("Rule", curated, width=80)
                        interpretation = get_vwma_volume_context_interpretation(
                            vwma_state, vwma_volume_extreme_event_value
                        )
                        if interpretation:
                            vwma_context_interpretation_block = (
                                _format_hover_block(
                                    "Context Interpretation", interpretation, width=72
                                )
                            )

                if vwma_post_signal_lines:
                    vwma_post_signal_block = (
                        "<br>".join(
                            vwma_post_signal_lines
                        )
                        + "<br>"
                    )

            elif (
                key.startswith("HMA_")
                and isinstance(extra_map, dict)
            ):
                current_price = price_by_date.get(d_raw)

                try:
                    current_price = (
                        float(current_price)
                        if not _is_missing(current_price)
                        else None
                    )
                except Exception:
                    current_price = None

                try:
                    hma_value = (
                        float(v)
                        if not _is_missing(v)
                        else None
                    )
                except Exception:
                    hma_value = None

                diff_abs = None
                diff_pct = None

                if (
                    current_price is not None
                    and hma_value not in (
                        None,
                        0,
                    )
                ):
                    try:
                        diff_abs = (
                            current_price
                            - hma_value
                        )
                    except Exception:
                        diff_abs = None

                    try:
                        diff_pct = (
                            (
                                current_price
                                / hma_value
                            )
                            - 1.0
                        ) * 100.0
                    except Exception:
                        diff_pct = None

                hma_pre_signal_lines = []

                if diff_abs is not None:
                    if diff_abs > 0:
                        diff_abs_text = (
                            f"+${abs(diff_abs):.2f}"
                        )
                    elif diff_abs < 0:
                        diff_abs_text = (
                            f"-${abs(diff_abs):.2f}"
                        )
                    else:
                        diff_abs_text = "$0.00"

                    pct_suffix = (
                        f" ({diff_pct:+.2f}%)"
                        if diff_pct is not None
                        else ""
                    )

                    hma_pre_signal_lines.append(
                        "Price vs. HMA: "
                        f"{diff_abs_text}"
                        f"{pct_suffix}"
                    )

                hma_price_distance_atr = (
                    extra_map.get(
                        "hma_price_distance_atr"
                    )
                )

                if not _is_missing(
                    hma_price_distance_atr
                ):
                    try:
                        hma_pre_signal_lines.append(
                            "ATR Distance: "
                            f"{float(hma_price_distance_atr):+.2f} ATR"
                        )
                    except (TypeError, ValueError):
                        pass

                hma_slope_pct_per_bar = (
                    extra_map.get(
                        "hma_slope_pct_per_bar"
                    )
                )

                if not _is_missing(
                    hma_slope_pct_per_bar
                ):
                    try:
                        hma_pre_signal_lines.append(
                            "14-bar HMA Slope: "
                            f"{float(hma_slope_pct_per_bar):+.2f}%/bar"
                        )
                    except (TypeError, ValueError):
                        pass

                if hma_pre_signal_lines:
                    ma_context_block = (
                        "<br>".join(
                            hma_pre_signal_lines
                        )
                        + "<br>"
                    )

                hma_turn_value = extra_map.get(
                    "hma_turn"
                )

                hma_trend_context_value = (
                    extra_map.get(
                        "hma_trend_context"
                    )
                )

                hma_turn_context_value = (
                    extra_map.get(
                        "hma_turn_context"
                    )
                )

                # Turning context is defined only for the designated timing
                # HMAs. HMA9 / HMA50 / HMA200 retain the ordinary HMA
                # geometry + Signal presentation without invented pair context.
                hma_trend_reference_labels = {
                    "HMA_16": (
                        "HMA16 14-bar trend"
                    ),
                    "HMA_21": "HMA(55)",
                    "HMA_55": "HMA(200)",
                }

                if key in hma_trend_reference_labels:
                    hma_turn_display = "—"

                    if hma_turn_value == "Up":
                        hma_turn_display = (
                            "Turned Up ▲"
                        )
                    elif hma_turn_value == "Down":
                        hma_turn_display = (
                            "Turned Down ▼"
                        )
                    elif hma_turn_value == "None":
                        hma_turn_display = "None"

                    trend_reference_label = (
                        hma_trend_reference_labels[
                            key
                        ]
                    )

                    trend_context_display = (
                        str(
                            hma_trend_context_value
                        )
                        if not _is_missing(
                            hma_trend_context_value
                        )
                        else "—"
                    )

                    turn_context_display = (
                        str(
                            hma_turn_context_value
                        )
                        if not _is_missing(
                            hma_turn_context_value
                        )
                        else "—"
                    )

                    hma_post_signal_block = (
                        f"HMA Direction: "
                        f"{hma_turn_display}<br>"
                        f"Trend Context: "
                        f"{trend_reference_label} "
                        f"{trend_context_display}<br>"
                        f"Turn Context: "
                        f"{turn_context_display}<br>"
                    )

                    if hma_curated_rule_valid:
                        hma_context_text = get_hma_context_interpretation(
                            hma_period,
                            hma_rule_key,
                            hma_turn_value,
                            hma_trend_context_value,
                            hma_turn_context_value,
                        )
                        hma_context_interpretation_block = _format_hover_block(
                            "Context Interpretation", hma_context_text, width=80
                        )

            elif (
                not _is_crossover_key(key)
                and (
                    key.startswith("SMA_")
                    or key.startswith("EMA_")
                )
            ):
                current_price = price_by_date.get(d_raw)

                try:
                    current_price = (
                        float(current_price)
                        if not _is_missing(current_price)
                        else None
                    )
                except Exception:
                    current_price = None

                try:
                    ma_value = (
                        float(v)
                        if not _is_missing(v)
                        else None
                    )
                except Exception:
                    ma_value = None

                diff_abs = None
                diff_pct = None

                if (
                    current_price is not None
                    and ma_value not in (
                        None,
                        0,
                    )
                ):
                    try:
                        diff_abs = (
                            current_price
                            - ma_value
                        )
                    except Exception:
                        diff_abs = None

                    try:
                        diff_pct = (
                            (
                                current_price
                                / ma_value
                            )
                            - 1.0
                        ) * 100.0
                    except Exception:
                        diff_pct = None

                if diff_abs is not None:
                    pct_suffix = (
                        f" ({diff_pct:+.1f}%)"
                        if diff_pct is not None
                        else ""
                    )

                    ma_context_block = (
                        "<br>"
                        "Price vs. MA: "
                        f"{diff_abs:+.2f}"
                        f"{pct_suffix}"
                        "<br>"
                    )

            # z must be numeric; use NaN for missing.
            # For crossover event rows, keep z score-driven but show spread
            # as the cell text because the event code is lower information-value
            # and remains available in hover as Event value.
            z_row.append(
                float(s)
                if s is not None
                else float("nan")
            )

            cell_text = (
                crossover_cell_text
                if _is_crossover_key(key) and crossover_cell_text
                else format_cell_value(key, v)
            )

            if key.startswith("BullBearPower_") and cell_text:
                if elder_ray_setup_value == "Bullish":
                    cell_text = f"{cell_text} ▲"
                elif elder_ray_setup_value == "Bearish":
                    cell_text = f"{cell_text} ▼"

            text_row.append(cell_text)

            cd_row.append(
                {
                    "indicator_key": key,
                    "display_name": display_name,
                    "date": d_raw,
                    "raw_value": v,
                    "formatted_value": formatted_value,
                    "score": s,
                    "score_label": score_label,
                    "delta_abs": delta_abs,
                    "delta_pct": delta_pct,
                    "trend": trend,
                    "rule_expr": rule_expr,
                    "rule_notes": rule_notes,
                    "rule_text": rule_text,
                    "definition": definition,
                    "how_to_read": how_to_read,

                    # preformatted hover fields (Indicator customdata)
                    "delta_abs_fmt": delta_abs_fmt,
                    "delta_pct_suffix": delta_pct_suffix,
                    "delta_line": delta_line,
                    "trend_line": trend_line,
                    "bb_bw_context_block": bb_bw_context_block,
                    "bb_pct_b_post_rule_block": bb_pct_b_post_rule_block,
                    # Display-only Bollinger flags. The upstream numeric
                    # layer owns the historical State and Compression Exit.
                    # The canonical BB_BW score remains Neutral / 0.
                    "bb_pct_b_companion_visual_score": (
                        bb_companion_score if key.startswith("BB_BW")
                        else None
                    ),
                    # No new percentile/event qualification occurs here.
                    "bb_visual_very_narrow": (
                        key in {"BB_PCT_B_ST", "BB_PCT_B", "BB_PCT_B_LT",
                                "BB_BW_ST", "BB_BW", "BB_BW_LT"}
                        and isinstance(extra_map, dict)
                        and extra_map.get("volatility_state") == "Very Compressed"
                        and not _is_missing(v)
                        and s in (-2, -1, 0, 1, 2)
                    ),
                    "bb_visual_compression_exit": (
                        key in {"BB_PCT_B_ST", "BB_PCT_B", "BB_PCT_B_LT",
                                "BB_BW_ST", "BB_BW", "BB_BW_LT"}
                        and isinstance(extra_map, dict)
                        and extra_map.get("bandwidth_compression_exit") is True
                        and not _is_missing(v)
                        and s in (-2, -1, 0, 1, 2)
                    ),
                    "alignment_line": alignment_line,
                    "roc_rvol_block": roc_rvol_block,
                    "roc_event_block": roc_event_block,
                    "roc_visual_crossover": roc_visual_crossover,
                    "roc_visual_divergence": roc_visual_divergence,
                    "roc_standing_block": roc_standing_block,
                    "roc_interpretation_block": roc_interpretation_block,
                    "roc_value_line": roc_value_line,
                    "mfi_value_line": mfi_hover.get("mfi_value_line", ""),
                    "mfi_event_block": mfi_hover.get("mfi_event_block", ""),
                    "mfi_standing_block": mfi_hover.get("mfi_standing_block", ""),
                    "mfi_volume_activity_block": mfi_hover.get("mfi_volume_activity_block", ""),
                    "mfi_interpretation_block": mfi_hover.get("mfi_interpretation_block", ""),
                    "mfi_visual_divergence": mfi_hover.get("mfi_visual_divergence", ""),
                    "mfi_visual_failure_swing": mfi_hover.get("mfi_visual_failure_swing", ""),
                    **(
                        {"willr_evidence": dict(extra_map["willr_evidence"])}
                        if key in {"WILLR_5", "WILLR_14", "WILLR_20"}
                        and isinstance(extra_map, dict)
                        and isinstance(extra_map.get("willr_evidence"), dict)
                        else {}
                    ),
                    "signal_line": signal_line,
                    "rule_block": rule_block,
                    "notes_block": notes_block,
                    "definition_block": definition_block,
                    "how_to_read_block": how_to_read_block,
                    "volume_block": volume_block,
                    "volume_vs_avg_block": volume_vs_avg_block,
                    "band_context_block": band_context_block,
                    "ma_context_block": ma_context_block,
                    "vwma_post_signal_block": vwma_post_signal_block,
                    "vwma_context_interpretation_block": vwma_context_interpretation_block,

                    "hma_post_signal_block": (
                        hma_post_signal_block
                    ),
                    "hma_context_interpretation_block": (
                        hma_context_interpretation_block
                    ),
                    "hma_turn": (
                        hma_turn_value
                        if key.startswith("HMA_")
                        else None
                    ),
                    "hma_trend_context": (
                        hma_trend_context_value
                        if key.startswith("HMA_")
                        else None
                    ),
                    "hma_turn_context": (
                        hma_turn_context_value
                        if key.startswith("HMA_")
                        else None
                    ),

                    "vwma_volume_extreme_event": (
                        vwma_volume_extreme_event_value
                        if key.startswith("VWMA_")
                        else None
                    ),
                    "vwma_volume_value": (
                        vwma_volume_value
                        if key.startswith("VWMA_")
                        else None
                    ),
                    "vwma_volume_delta": (
                        vwma_volume_delta
                        if key.startswith("VWMA_")
                        else None
                    ),
                    "vwma_volume_delta_pct": (
                        vwma_volume_delta_pct
                        if key.startswith("VWMA_")
                        else None
                    ),
                    "volume_value": (
                        volume_value
                        if not _is_crossover_key(key)
                        else None
                    ),
                    "volume_delta": (
                        volume_delta
                        if not _is_crossover_key(key)
                        else None
                    ),
                    "volume_delta_pct": (
                        volume_delta_pct
                        if not _is_crossover_key(key)
                        else None
                    ),
                    "crossover_context_block": crossover_context_block,
                    "crossover_summary_block": crossover_summary_block,
                    "crossover_spread": crossover_spread,
                    "macd_context_block": macd_context_block,
                    "macd_interpretation_block": macd_interpretation_block,
                    "macd_signal_crossover": macd_signal_crossover,
                    "adx_context_block": adx_context_block,
                    "adx_di_crossover": adx_di_crossover,
                    "adx_crossover_block": adx_crossover_block,
                    "adx_visual_divergence": adx_visual_divergence,
                    "adx_visual_spread_style": adx_visual_spread_style,
                    "adx_visual_divergence_block": adx_visual_divergence_block,
                    "adx_visual_spread_block": adx_visual_spread_block,
                    "adx_interpretation_block": adx_interpretation_block,
                    "stoch_context_block": stoch_context_block,
                    "stoch_divergence": stoch_divergence_value,
                    "stoch_divergence_evidence": stoch_divergence_evidence,
                    "stoch_kd_crossover": stoch_kd_crossover_value,
                    "cmf_context_block": cmf_context_block,
                    "cmf_interpretation_block": cmf_interpretation_block,
                    "cmf_easing_marker": cmf_easing_marker,
                    "dpo_context_block": dpo_context_block,

                    "cci_context_block": cci_context_block,
                    "cci_interpretation_block": cci_interpretation_block,
                    "cci_divergence": cci_divergence_value,
                    "cci_zero_line_crossover": (
                        cci_zero_line_crossover_value
                    ),

                    "uo_context_block": uo_context_block,
                    "uo_semantic_state": (
                        uo_semantic_state_value
                        if key.startswith("UO_")
                        else None
                    ),
                    "uo_divergence_direction": (
                        uo_divergence_direction_value
                        if key.startswith("UO_")
                        else None
                    ),
                    "uo_centerline_crossover": (
                        uo_centerline_crossover_value
                        if key.startswith("UO_")
                        else None
                    ),

                    "elder_ray_setup": elder_ray_setup_value,
                    "elder_ray_divergence": elder_ray_divergence_value,
                    "bullbear_context_block": bullbear_context_block,
                    "bbp_context_interpretation_block": bbp_context_interpretation_block,
                    "bbp_exhaustion_context_block": (
                        bbp_exhaustion_context_block
                    ),
                    "bbp_3bar_turn_marker": (
                        extra_map.get("bbp_3bar_turn_marker")
                        if key.startswith("BBP_DOWNSIDE_EXHAUSTION_")
                        and isinstance(extra_map, dict) else None
                    ),
                    "meta": rolling_payload.get("meta", {}),
                }
            )
            if key in {"WILLR_5", "WILLR_14", "WILLR_20"}:
                cd_row[-1].update(build_willr_hover_presentation(
                    indicator_key=key, date=d_raw, value=v, score=s,
                    active_rules=all_state_rules, extras=extra_map,
                ))

        z.append(z_row)
        text.append(text_row)
        customdata.append(cd_row)

    return PlotlyHeatmapInputs(z=z, text=text, customdata=customdata, x=x, y=y, row_keys=row_keys)


def apply_bollinger_pct_b_visual_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """Show Bollinger compression, exit, and BW's companion %B color.

    All modifications affect the Plotly figure only. BW's upstream
    score and adapter-owned customdata remain directional-neutral.

    Persistent Very Narrow State: visibly purple numeric text on light
    cells; contrast-preserving purple/lavender on darker score cells.
    One-day Compression Exit: an unboxed black diamond positioned a single
    visual space after the numeric value.
    The two flags are supplied by the adapter from upstream evidence;
    this function performs no indicator, threshold, or event calculations.
    """
    if not fig.data:
        return

    base_text = [list(row) for row in fig.data[0].text]
    vivid_points: Dict[str, List[Any]] = {"x": [], "y": [], "text": []}
    sell_points: Dict[str, List[Any]] = {"x": [], "y": [], "text": []}
    light_points: Dict[str, List[Any]] = {"x": [], "y": [], "text": []}
    allowed_keys = {
        "BB_PCT_B_ST", "BB_PCT_B", "BB_PCT_B_LT",
        "BB_BW_ST", "BB_BW", "BB_BW_LT",
    }
    display_z = np.array(fig.data[0].z, dtype=float, copy=True)
    z_changed = False

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(base_text) or row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(base_text[row_idx]) or col_idx >= len(x):
                continue
            if not isinstance(cell, dict):
                continue
            indicator = cell.get("indicator_key")
            if indicator not in allowed_keys:
                continue

            companion_score = cell.get("bb_pct_b_companion_visual_score")
            if indicator.startswith("BB_BW") and (
                isinstance(companion_score, int)
                and not isinstance(companion_score, bool)
                and companion_score in (-2, -1, 0, 1, 2)
                and row_idx < display_z.shape[0]
                and col_idx < display_z.shape[1]
            ):
                display_z[row_idx, col_idx] = companion_score
                z_changed = True

            value_text = base_text[row_idx][col_idx]
            if not isinstance(value_text, str) or value_text in ("", "—"):
                continue

            very_narrow = cell.get("bb_visual_very_narrow") is True
            compression_exit = cell.get("bb_visual_compression_exit") is True
            # A true exit cannot simultaneously be in Very Narrow State.
            if very_narrow and compression_exit:
                continue
            if very_narrow:
                # Plotly heatmap owns the value normally. Suppress only
                # this glyph and overlay it in a readable purple.
                base_text[row_idx][col_idx] = ""
                score = (
                    companion_score if indicator.startswith("BB_BW")
                    and isinstance(companion_score, int) else cell.get("score")
                )
                if score in (-2, 2):
                    group = light_points
                elif score == -1:
                    # Sell-cell red needs the darker shade for contrast.
                    group = sell_points
                else:
                    group = vivid_points
                group["x"].append(x[col_idx])
                group["y"].append(y[row_idx])
                group["text"].append(value_text)
            elif compression_exit:
                # Numeric glyph widths vary with value length. This places
                # the diamond just beyond the right edge of the centered
                # number, with roughly one text-space of separation.
                diamond_offset = round(9 + 3.5 * len(value_text))
                fig.add_annotation(
                    x=x[col_idx], y=y[row_idx], xref="x", yref="y",
                    text="◆", showarrow=False, xshift=diamond_offset, yshift=0,
                    xanchor="center", yanchor="middle",
                    font=dict(size=12, color="black"),
                    captureevents=False,
                )

    if z_changed:
        fig.data[0].z = display_z
    fig.data[0].text = base_text
    for points, color in (
        (vivid_points, "#6A0DAD"),
        (sell_points, "#27043B"),
        (light_points, "#F4E7FF"),
    ):
        if points["x"]:
            fig.add_trace(go.Scatter(
                x=points["x"], y=points["y"],
                mode="text", text=points["text"],
                textfont=dict(size=12, color=color),
                hoverinfo="skip", showlegend=False,
            ))


def build_cmf_easing_heatmap_text(
    text: List[List[str]],
    customdata: List[List[dict]],
) -> List[List[str]]:
    """Add sparse CMF glyphs to Plotly text only; never mutate source text.

    The adapter has already qualified each marker against live rulebook,
    authoritative Signal and full-precision history. SCD tables, exports,
    numeric payloads, and hover Value continue to use unmodified text.
    """
    displayed = [list(row) for row in text]
    for row_idx, row in enumerate(displayed):
        metadata_row = customdata[row_idx] if row_idx < len(customdata) else []
        for col_idx, value in enumerate(row):
            cell = metadata_row[col_idx] if col_idx < len(metadata_row) else None
            if not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith("CMF_"):
                continue
            suffix = cell.get("cmf_easing_marker")
            if suffix in ("↗", "↘") and isinstance(value, str) and value:
                row[col_idx] = value + suffix
    return displayed


def apply_bbp_exhaustion_turn_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """Display first-reversal arrows for the 3-bar BBP move without changing scores."""
    styles = {
        "BlueUp": ("▲", "blue"),
        "RedDown": ("▼", "red"),
        "BlackUp": ("▲", "black"),
        "BlackDown": ("▼", "black"),
    }
    if not fig.data:
        return
    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(x) or not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith(
                "BBP_DOWNSIDE_EXHAUSTION_"
            ):
                continue
            style = styles.get(cell.get("bbp_3bar_turn_marker"))
            if style is None:
                continue
            symbol, color = style
            fig.add_annotation(
                x=x[col_idx], y=y[row_idx], xref="x", yref="y",
                text=symbol, showarrow=False, xshift=28,
                font=dict(size=12, color=color),
                captureevents=False,
            )


def apply_bbp_divergence_text_overlay(
    fig: go.Figure,
    *,
    text: List[List[str]],
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """
    Replace displayed BBP cell text at confirmed Elder-Ray divergence
    coordinates with sparse Plotly text overlays.

    Bullish divergence:
        blue displayed value

    Bearish divergence:
        red displayed value

    The underlying Heatmap cell retains its z value, background color,
    customdata, and hover behavior. Only the visible cell text is replaced.
    """
    if not fig.data:
        return

    base_text = [
        list(row)
        for row in text
    ]

    bullish_x: List[Any] = []
    bullish_y: List[Any] = []
    bullish_text: List[str] = []

    bearish_x: List[Any] = []
    bearish_y: List[Any] = []
    bearish_text: List[str] = []

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(base_text) or row_idx >= len(y):
            continue

        for col_idx, cell in enumerate(row):
            if col_idx >= len(base_text[row_idx]) or col_idx >= len(x):
                continue

            if not isinstance(cell, dict):
                continue

            indicator_key = str(
                cell.get("indicator_key", "")
            )

            if not indicator_key.startswith("BullBearPower_"):
                continue

            divergence = cell.get(
                "elder_ray_divergence"
            )

            if divergence not in {
                "Bullish",
                "Bearish",
            }:
                continue

            value_text = base_text[row_idx][col_idx]

            if value_text in {
                None,
                "",
            }:
                continue

            # Suppress the Heatmap's own text at this coordinate.
            # The sparse Scatter trace below becomes the sole visible value.
            base_text[row_idx][col_idx] = ""

            if divergence == "Bullish":
                bullish_x.append(x[col_idx])
                bullish_y.append(y[row_idx])
                bullish_text.append(str(value_text))
            else:
                bearish_x.append(x[col_idx])
                bearish_y.append(y[row_idx])
                bearish_text.append(str(value_text))

    fig.data[0].text = base_text

    if bullish_text:
        fig.add_trace(
            go.Scatter(
                x=bullish_x,
                y=bullish_y,
                mode="text",
                text=bullish_text,
                textfont=dict(
                    size=12,
                    color="blue",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    if bearish_text:
        fig.add_trace(
            go.Scatter(
                x=bearish_x,
                y=bearish_y,
                mode="text",
                text=bearish_text,
                textfont=dict(
                    size=12,
                    color="red",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )


def apply_mfi_value_event_overlays(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """MFI event-only value styling; never change the Signal or heatmap fill.

    Blue/red numeric value = confirmed bullish/bearish divergence.
    Black ▲/▼ to the value's right = completed bullish/bearish failure swing.
    Both visual channels remain independent on concurrent event dates.
    Flags are emitted only by the guarded, event-date-validated MFI formatter.
    """
    if not fig.data:
        return

    original = [list(row) for row in fig.data[0].text]
    shown = [list(row) for row in original]
    colored: Dict[str, Tuple[List[Any], List[Any], List[str]]] = {
        "Bullish": ([], [], []),
        "Bearish": ([], [], []),
    }
    arrows: List[Tuple[Any, Any, str]] = []

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(original) or row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(original[row_idx]) or col_idx >= len(x):
                continue
            if not isinstance(cell, dict) or cell.get("indicator_key") not in (
                "MFI_10", "MFI_14", "MFI_30"
            ):
                continue
            value_text = original[row_idx][col_idx]
            if value_text is None or str(value_text).strip() == "":
                continue

            divergence = cell.get("mfi_visual_divergence")
            failure_swing = cell.get("mfi_visual_failure_swing")
            if divergence in colored:
                # Replace ONLY the numeric text, keeping z and customdata.
                shown[row_idx][col_idx] = ""
                xs, ys, labels = colored[divergence]
                xs.append(x[col_idx])
                ys.append(y[row_idx])
                labels.append(str(value_text))
            if failure_swing in ("Bullish", "Bearish"):
                arrows.append((
                    x[col_idx], y[row_idx],
                    "▲" if failure_swing == "Bullish" else "▼"
                ))

    fig.data[0].text = shown
    for direction, color in (("Bullish", "blue"), ("Bearish", "red")):
        xs, ys, labels = colored[direction]
        if labels:
            fig.add_trace(go.Scatter(
                x=xs, y=ys, mode="text", text=labels,
                textfont=dict(size=12, color=color),
                hoverinfo="skip", showlegend=False,
            ))

    for arrow_x, arrow_y, symbol in arrows:
        fig.add_annotation(
            x=arrow_x, y=arrow_y, xref="x", yref="y",
            text=symbol, showarrow=False, xshift=29, yshift=0,
            xanchor="center", yanchor="middle",
            font=dict(size=12, color="black"), captureevents=False,
        )


def apply_roc_divergence_text_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """Color the ROC numeric reading only at a validated divergence event.

    Operates on the Heatmap's current text (after other overlays). Scores,
    background fills, hover/customdata, and crossover symbols are unchanged.
    """
    if not fig.data:
        return

    base_text = [list(row) for row in fig.data[0].text]
    bullish_x: List[Any] = []
    bullish_y: List[Any] = []
    bullish_text: List[str] = []
    bearish_x: List[Any] = []
    bearish_y: List[Any] = []
    bearish_text: List[str] = []

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(base_text) or row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(base_text[row_idx]) or col_idx >= len(x):
                continue
            if not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith("ROC_"):
                continue
            direction = cell.get("roc_visual_divergence")
            if direction not in ("Bullish", "Bearish"):
                continue
            value_text = base_text[row_idx][col_idx]
            if value_text in (None, ""):
                continue

            # A sparse Scatter trace replaces the Heatmap numeric text.
            # No duplicate numeric label and no change to the score color.
            base_text[row_idx][col_idx] = ""
            if direction == "Bullish":
                bullish_x.append(x[col_idx])
                bullish_y.append(y[row_idx])
                bullish_text.append(str(value_text))
            else:
                bearish_x.append(x[col_idx])
                bearish_y.append(y[row_idx])
                bearish_text.append(str(value_text))

    fig.data[0].text = base_text
    for xs, ys, labels, color in (
        (bullish_x, bullish_y, bullish_text, "blue"),
        (bearish_x, bearish_y, bearish_text, "red"),
    ):
        if labels:
            fig.add_trace(go.Scatter(
                x=xs, y=ys, mode="text", text=labels,
                textfont=dict(size=12, color=color),
                hoverinfo="skip", showlegend=False,
            ))


def apply_roc_zero_line_arrow_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """Show a black ▲/▼ only on confirmed ROC zero-line crossover dates.

    The glyph is independent of the divergence-colored numeric reading.
    """
    if not fig.data:
        return

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(x) or not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith("ROC_"):
                continue
            event = cell.get("roc_visual_crossover")
            symbol = "▲" if event == "Positive" else "▼" if event == "Negative" else None
            if symbol is None:
                continue
            fig.add_annotation(
                x=x[col_idx], y=y[row_idx], xref="x", yref="y",
                text=symbol, showarrow=False, xshift=29, yshift=0,
                xanchor="center", yanchor="middle",
                font=dict(size=12, color="black"), captureevents=False,
            )


def apply_cci_divergence_text_overlay(
    fig: go.Figure,
    *,
    text: List[List[str]],
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """
    Replace displayed CCI cell text at confirmed divergence
    coordinates with sparse Plotly text overlays.

    Bullish divergence:
        blue displayed value

    Bearish divergence:
        red displayed value

    Divergence truth is supplied through adapter customdata.
    This helper performs no CCI or price-series calculation.

    The underlying Heatmap cell retains its score, background
    color, customdata, hover behavior, and any zero-line
    crossover glyph already appended to the cell text.
    """
    if not fig.data:
        return

    # Start from the Heatmap's CURRENT text, rather than the
    # original input text. This preserves any text suppression
    # already performed by an earlier overlay such as BBP.
    base_text = [
        list(row)
        for row in fig.data[0].text
    ]

    bullish_x: List[Any] = []
    bullish_y: List[Any] = []
    bullish_text: List[str] = []

    bearish_x: List[Any] = []
    bearish_y: List[Any] = []
    bearish_text: List[str] = []

    for row_idx, row in enumerate(customdata):
        if (
            row_idx >= len(base_text)
            or row_idx >= len(y)
        ):
            continue

        for col_idx, cell in enumerate(row):
            if (
                col_idx >= len(base_text[row_idx])
                or col_idx >= len(x)
            ):
                continue

            if not isinstance(cell, dict):
                continue

            indicator_key = str(
                cell.get("indicator_key", "")
            )

            if not indicator_key.startswith("CCI_"):
                continue

            divergence = cell.get(
                "cci_divergence"
            )

            if divergence not in {
                "Bullish",
                "Bearish",
            }:
                continue

            value_text = base_text[row_idx][col_idx]

            if value_text in {
                None,
                "",
            }:
                continue

            # Suppress the Heatmap's own text at this coordinate.
            # The sparse Scatter trace becomes the sole visible
            # value while preserving the underlying heatmap cell.
            base_text[row_idx][col_idx] = ""

            if divergence == "Bullish":
                bullish_x.append(x[col_idx])
                bullish_y.append(y[row_idx])
                bullish_text.append(str(value_text))
            else:
                bearish_x.append(x[col_idx])
                bearish_y.append(y[row_idx])
                bearish_text.append(str(value_text))

    fig.data[0].text = base_text

    if bullish_text:
        fig.add_trace(
            go.Scatter(
                x=bullish_x,
                y=bullish_y,
                mode="text",
                text=bullish_text,
                textfont=dict(
                    size=12,
                    color="blue",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    if bearish_text:
        fig.add_trace(
            go.Scatter(
                x=bearish_x,
                y=bearish_y,
                mode="text",
                text=bearish_text,
                textfont=dict(
                    size=12,
                    color="red",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

def apply_cci_zero_line_arrow_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """Render black event-only CCI zero-line arrows independently of the number.

    The divergence text overlay colors only the numeric value. This annotation
    does not modify heatmap scores, text, customdata or hover behavior.
    """
    if not fig.data:
        return

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(x) or not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith("CCI_"):
                continue
            event = cell.get("cci_zero_line_crossover")
            if event == "Uptrend Bias":
                symbol = "▲"
            elif event == "Downtrend Bias":
                symbol = "▼"
            else:
                continue

            fig.add_annotation(
                x=x[col_idx], y=y[row_idx], xref="x", yref="y",
                text=symbol, showarrow=False, xshift=29, yshift=0,
                xanchor="center", yanchor="middle",
                font=dict(size=12, color="black"),
                captureevents=False,
            )


def apply_stoch_divergence_text_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """Color ONLY the STOCH number at an upstream emerging-divergence event.

    Keep the score-colored heatmap, hover and independent crossover arrow.
    Empty/invalid metadata does not produce a colored event.
    """
    if not fig.data:
        return
    base_text = [list(row) for row in fig.data[0].text]
    groups = {"Bullish": ([], [], []), "Bearish": ([], [], [])}
    required = (
        "stoch_divergence_reference_date", "stoch_divergence_reference_known_date",
        "stoch_divergence_reference_price", "stoch_divergence_current_price",
        "stoch_divergence_reference_k", "stoch_divergence_current_k",
    )
    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y) or row_idx >= len(base_text):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(x) or col_idx >= len(base_text[row_idx]):
                continue
            if not isinstance(cell, dict) or not str(cell.get("indicator_key", "")).startswith("STOCH_"):
                continue
            direction = cell.get("stoch_divergence")
            evidence = cell.get("stoch_divergence_evidence")
            if direction not in groups or not isinstance(evidence, dict):
                continue
            if not all(evidence.get(field) is not None for field in required):
                continue
            value = base_text[row_idx][col_idx]
            if not value:
                continue
            base_text[row_idx][col_idx] = ""
            xs, ys, values = groups[direction]
            xs.append(x[col_idx]); ys.append(y[row_idx]); values.append(str(value))
    fig.data[0].text = base_text
    for direction, color in (("Bullish", "blue"), ("Bearish", "red")):
        xs, ys, values = groups[direction]
        if values:
            fig.add_trace(go.Scatter(
                x=xs, y=ys, mode="text", text=values,
                textfont=dict(size=12, color=color),
                hoverinfo="skip", showlegend=False,
            ))


def apply_stoch_kd_crossover_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """Draw independently colored, event-only K/D arrows, never change scores.

    Yellow means counter to the zone's usual contrarian direction:
    bullish while overbought or bearish while oversold. Numeric divergence
    coloring remains independently blue/red, including same-cell events.
    """
    if not fig.data:
        return
    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(x) or not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith("STOCH_"):
                continue
            event = cell.get("stoch_kd_crossover")
            if event not in ("Bullish", "Bearish"):
                continue
            try:
                k = float(cell.get("raw_value"))
            except (ValueError, TypeError, OverflowError):
                continue
            if not np.isfinite(k):
                continue
            conflict = (event == "Bullish" and k > 80) or (event == "Bearish" and k < 20)
            fig.add_annotation(
                x=x[col_idx], y=y[row_idx], xref="x", yref="y",
                text="▲" if event == "Bullish" else "▼",
                showarrow=False, xshift=27, yshift=0,
                xanchor="center", yanchor="middle",
                font=dict(size=12, color="#FFD700" if conflict else "black"),
                captureevents=False,
            )


def apply_adx_visual_value_overlays(
    fig: go.Figure, *, customdata: List[List[dict]], x: List[Any], y: List[Any],
) -> None:
    """Display-only blue/red ADX values and directional diamonds.

    Score heatmap/customdata remain untouched. A colored value replaces its
    uncolored heatmap text exactly once. Diamond remains a separate annotation,
    compatible with the existing black DI crossover arrow on the opposite side.
    Must execute after other text overlays have completed.
    """
    if not fig.data:
        return
    heatmap = fig.data[0]
    old_text = [list(row) for row in heatmap.text]
    colors = {"Widening": ([], [], []), "Narrowing": ([], [], [])}
    diamond_coordinates = []
    for i, row in enumerate(customdata):
        if i >= len(y) or i >= len(old_text):
            continue
        for j, cell in enumerate(row):
            if j >= len(x) or j >= len(old_text[i]) or not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith("ADX_"):
                continue
            style = cell.get("adx_visual_spread_style")
            if style in colors and old_text[i][j] not in (None, ""):
                colors[style][0].append(x[j])
                colors[style][1].append(y[i])
                colors[style][2].append(str(old_text[i][j]))
                old_text[i][j] = ""
            direction = cell.get("adx_visual_divergence")
            if direction in ("Bullish", "Bearish"):
                diamond_coordinates.append((x[j], y[i], direction))
    heatmap.text = old_text
    for style, color in (("Widening", "blue"), ("Narrowing", "red")):
        xs, ys, ts = colors[style]
        if ts:
            fig.add_trace(go.Scatter(
                x=xs, y=ys, mode="text", text=ts,
                textfont=dict(size=12, color=color),
                hoverinfo="skip", showlegend=False,
            ))
    for cx, cy, direction in diamond_coordinates:
        fig.add_annotation(
            x=cx, y=cy, xref="x", yref="y", text="◆", showarrow=False,
            xshift=-25, yshift=0, xanchor="center", yanchor="middle",
            font=dict(size=12, color="blue" if direction == "Bullish" else "red"),
            captureevents=False,
        )


def apply_adx_di_crossover_overlay(
    fig: go.Figure, *, customdata: List[List[dict]],
    x: List[Any], y: List[Any],
) -> None:
    """Render only independently verified ADX DI leadership changes.

    The black arrow identifies DI crossover direction, not the Signal or
    current ADX movement. Preserve numerical text, score and hover metadata.
    """
    if not fig.data:
        return
    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y):
            continue
        for col_idx, cell in enumerate(row):
            if col_idx >= len(x) or not isinstance(cell, dict):
                continue
            if not str(cell.get("indicator_key", "")).startswith("ADX_"):
                continue
            event = cell.get("adx_di_crossover")
            if event not in ("Bullish", "Bearish"):
                continue
            fig.add_annotation(
                x=x[col_idx], y=y[row_idx], xref="x", yref="y",
                text="▲" if event == "Bullish" else "▼",
                showarrow=False, xshift=22, yshift=0,
                xanchor="center", yanchor="middle",
                font=dict(size=12, color="black"), captureevents=False,
            )


def apply_macd_signal_crossover_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """
    Display black event-only MACD/Signal crossover arrows.

    Bullish: black ▲
    Bearish: black ▼

    The event is supplied by adapter customdata. This function only
    draws annotations and leaves numeric text, cell scores, background
    colors, and hover data unchanged.
    """
    if not fig.data:
        return

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y):
            continue

        for col_idx, cell in enumerate(row):
            if col_idx >= len(x):
                continue

            if not isinstance(cell, dict):
                continue

            indicator_key = str(cell.get("indicator_key", ""))
            if not indicator_key.startswith("MACD_"):
                continue

            event = cell.get("macd_signal_crossover")
            if event == "Bullish":
                symbol = "\u25B2"
            elif event == "Bearish":
                symbol = "\u25BC"
            else:
                continue

            fig.add_annotation(
                x=x[col_idx],
                y=y[row_idx],
                xref="x",
                yref="y",
                text=symbol,
                showarrow=False,
                xshift=22,
                yshift=0,
                xanchor="center",
                yanchor="middle",
                font=dict(size=12, color="black"),
                captureevents=False,
            )


def apply_uo_divergence_symbol_overlay(
    fig: go.Figure,
    *,
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """
    Render UO divergence and 50-line crossover symbols as annotations.

    50-line crossover:
        Uptrend Bias = blue ▲
        Downtrend Bias = red ▼

    Divergence:
        Bullish Divergence = blue ◆
        Bearish Divergence = red ◆

    Layout:
        crossover symbol | centered UO value | divergence symbol

    The underlying Heatmap text remains untouched. Annotation pixel
    offsets position the symbols on the same horizontal line as the
    numeric value without changing heatmap category/column widths.

    Semantic/event truth is supplied through adapter customdata.
    This helper performs no UO, pivot, divergence, confirmation,
    crossover, or score calculation.
    """
    if not fig.data:
        return

    for row_idx, row in enumerate(customdata):
        if row_idx >= len(y):
            continue

        for col_idx, cell in enumerate(row):
            if col_idx >= len(x):
                continue

            if not isinstance(cell, dict):
                continue

            indicator_key = str(
                cell.get("indicator_key", "")
            )

            if not indicator_key.startswith("UO_"):
                continue

            semantic_state = cell.get(
                "uo_semantic_state"
            )
            divergence_direction = cell.get(
                "uo_divergence_direction"
            )
            centerline_crossover = cell.get(
                "uo_centerline_crossover"
            )

            bullish_divergence = (
                semantic_state == "Bullish Divergence"
                and divergence_direction == "Bullish"
            )
            bearish_divergence = (
                semantic_state == "Bearish Divergence"
                and divergence_direction == "Bearish"
            )

            up_cross = (
                centerline_crossover == "Uptrend Bias"
            )
            down_cross = (
                centerline_crossover == "Downtrend Bias"
            )

            has_divergence = (
                bullish_divergence
                or bearish_divergence
            )
            has_crossover = (
                up_cross
                or down_cross
            )

            if not has_divergence and not has_crossover:
                continue

            x_value = x[col_idx]
            y_value = y[row_idx]

            # 50-line crossover sits to the LEFT of the centered value.
            if has_crossover:
                crossover_symbol = (
                    "\u25B2"
                    if up_cross
                    else "\u25BC"
                )
                crossover_color = (
                    "blue"
                    if up_cross
                    else "red"
                )

                fig.add_annotation(
                    x=x_value,
                    y=y_value,
                    xref="x",
                    yref="y",
                    text=crossover_symbol,
                    showarrow=False,
                    xshift=-18,
                    yshift=0,
                    xanchor="center",
                    yanchor="middle",
                    font=dict(
                        size=13,
                        color=crossover_color,
                    ),
                    captureevents=False,
                )

            # Active divergence sits to the RIGHT of the centered value.
            if has_divergence:
                divergence_color = (
                    "blue"
                    if bullish_divergence
                    else "red"
                )

                fig.add_annotation(
                    x=x_value,
                    y=y_value,
                    xref="x",
                    yref="y",
                    text="\u25C6",
                    showarrow=False,
                    xshift=18,
                    yshift=0,
                    xanchor="center",
                    yanchor="middle",
                    font=dict(
                        size=13,
                        color=divergence_color,
                    ),
                    captureevents=False,
                )


def apply_hma_turn_text_overlay(
    fig: go.Figure,
    *,
    text: List[List[str]],
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """
    Render designated HMA turning-point events as sparse text overlays.

    Arrow meaning:
        Up arrow = designated timing HMA turned up
        Down arrow = designated timing HMA turned down

    Font color meaning on turn dates only:
        blue = broader HMA Trend Context is Rising
        red  = broader HMA Trend Context is Falling

    Combined interpretation:
        Up arrow + blue = Bullish Trend-Aligned
        Up arrow + red  = Bullish Counter-Trend
        Down arrow + red  = Bearish Trend-Aligned
        Down arrow + blue = Bearish Counter-Trend

    HMA turn/trend truth is supplied through adapter customdata.
    This helper performs no HMA, slope, trend, or score calculation and
    does not alter the underlying score/background semantics.
    """
    if not fig.data:
        return

    # Compose safely with any sparse overlays applied before this helper.
    base_text = [
        list(row)
        for row in fig.data[0].text
    ]

    blue_x: List[Any] = []
    blue_y: List[Any] = []
    blue_text: List[str] = []

    red_x: List[Any] = []
    red_y: List[Any] = []
    red_text: List[str] = []

    for row_idx, row in enumerate(customdata):
        if (
            row_idx >= len(base_text)
            or row_idx >= len(y)
        ):
            continue

        for col_idx, cell in enumerate(row):
            if (
                col_idx >= len(base_text[row_idx])
                or col_idx >= len(x)
            ):
                continue

            if not isinstance(cell, dict):
                continue

            indicator_key = str(
                cell.get("indicator_key", "")
            )

            # Formal turning-context model exists only on these timing rows.
            if indicator_key not in {
                "HMA_16",
                "HMA_21",
                "HMA_55",
            }:
                continue

            turn = cell.get("hma_turn")
            trend_context = cell.get(
                "hma_trend_context"
            )

            if turn not in {
                "Up",
                "Down",
            }:
                continue

            # Flat/unavailable broader context has no blue/red visual
            # contract, so leave ordinary heatmap text untouched.
            if trend_context not in {
                "Rising",
                "Falling",
            }:
                continue

            value_text = base_text[row_idx][col_idx]

            if value_text in {
                None,
                "",
            }:
                continue

            arrow = (
                "\u25B2"
                if turn == "Up"
                else "\u25BC"
            )

            overlay_text = (
                f"{value_text} {arrow}"
            )

            # The sparse Scatter trace becomes the sole displayed value at
            # this coordinate. Score/background/customdata remain unchanged.
            base_text[row_idx][col_idx] = ""

            if trend_context == "Rising":
                blue_x.append(x[col_idx])
                blue_y.append(y[row_idx])
                blue_text.append(
                    overlay_text
                )
            else:
                red_x.append(x[col_idx])
                red_y.append(y[row_idx])
                red_text.append(
                    overlay_text
                )

    fig.data[0].text = base_text

    if blue_text:
        fig.add_trace(
            go.Scatter(
                x=blue_x,
                y=blue_y,
                mode="text",
                text=blue_text,
                textfont=dict(
                    size=12,
                    color="blue",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    if red_text:
        fig.add_trace(
            go.Scatter(
                x=red_x,
                y=red_y,
                mode="text",
                text=red_text,
                textfont=dict(
                    size=12,
                    color="red",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )


def apply_vwma_volume_extreme_text_overlay(
    fig: go.Figure,
    *,
    text: List[List[str]],
    customdata: List[List[dict]],
    x: List[Any],
    y: List[Any],
) -> None:
    """
    Render VWMA volume-extreme context as a sparse text overlay.

    Arrow meaning:
        ▲ = volume percentile >= 95
        ▼ = volume percentile <= 5

    Font color meaning:
        blue = price closed above the prior Close
        red  = price closed below the prior Close

    Event truth is supplied through adapter customdata.
    This helper performs no price, volume, percentile, or signal
    calculation and does not alter score/background semantics.
    """
    if not fig.data:
        return

    # Start from the Heatmap's CURRENT text so this helper composes safely
    # with any previously applied sparse text overlays.
    base_text = [
        list(row)
        for row in fig.data[0].text
    ]

    blue_x: List[Any] = []
    blue_y: List[Any] = []
    blue_text: List[str] = []

    red_x: List[Any] = []
    red_y: List[Any] = []
    red_text: List[str] = []

    for row_idx, row in enumerate(customdata):
        if (
            row_idx >= len(base_text)
            or row_idx >= len(y)
        ):
            continue

        for col_idx, cell in enumerate(row):
            if (
                col_idx >= len(base_text[row_idx])
                or col_idx >= len(x)
            ):
                continue

            if not isinstance(cell, dict):
                continue

            indicator_key = str(
                cell.get("indicator_key", "")
            )

            if not indicator_key.startswith("VWMA_"):
                continue

            event = cell.get(
                "vwma_volume_extreme_event"
            )

            if event not in {
                "high_up",
                "high_down",
                "low_up",
                "low_down",
            }:
                continue

            value_text = base_text[row_idx][col_idx]

            if value_text in {
                None,
                "",
            }:
                continue

            arrow = (
                "▲"
                if event.startswith("high_")
                else "▼"
            )

            # High-volume events retain the existing colored value+arrow.
            # Low-volume events retain colored VALUE but use a separate
            # neutral arrow annotation, matching the UO symbol technique.
            overlay_text = (
                f"{value_text} {arrow}"
                if event.startswith("high_")
                else str(value_text)
            )
            if event.startswith("low_"):
                fig.add_annotation(
                    x=x[col_idx], y=y[row_idx], xref="x", yref="y",
                    text="▼", showarrow=False, xshift=28, yshift=0,
                    xanchor="center", yanchor="middle",
                    font=dict(size=12, color="black"),
                    captureevents=False,
                )

            # Suppress the Heatmap's own text at this coordinate.
            # The sparse Scatter trace becomes the sole visible text while
            # the underlying cell retains score, background and hover.
            base_text[row_idx][col_idx] = ""

            if event.endswith("_up"):
                blue_x.append(x[col_idx])
                blue_y.append(y[row_idx])
                blue_text.append(overlay_text)
            else:
                red_x.append(x[col_idx])
                red_y.append(y[row_idx])
                red_text.append(overlay_text)

    fig.data[0].text = base_text

    if blue_text:
        fig.add_trace(
            go.Scatter(
                x=blue_x,
                y=blue_y,
                mode="text",
                text=blue_text,
                textfont=dict(
                    size=12,
                    color="blue",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    if red_text:
        fig.add_trace(
            go.Scatter(
                x=red_x,
                y=red_y,
                mode="text",
                text=red_text,
                textfont=dict(
                    size=12,
                    color="red",
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )


# ----------------------------
# Plotly figure (pure)
# ----------------------------
def apply_willr_value_event_overlays(
    fig: go.Figure, *, customdata: List[List[dict]], x: List[Any], y: List[Any],
) -> None:
    """Render verified WILLR flags after other overlays; preserve z and hover.

    Magenta/turquoise applies to the number only. Midpoint triangle sits
    on its left; confirmed Momentum Failure diamond sits on its right.
    No recalculation of events, Signal, or evidence takes place here.
    """
    if not fig.data or fig.data[0].type != "heatmap" or fig.data[0].text is None:
        return
    hm = fig.data[0]
    shown = [list(row) for row in hm.text]
    colored = {}
    # Numeric alignment colors are fixed; only marker contrast adapts.
    palettes = {
        -2: ("#FFFFFF", "#BBDDFF", "#FFC0C0"),
        -1: ("#000000", "#000060", "#500000"),
         0: ("#000000", "#0000FF", "#A00000"),
         1: ("#000000", "#0000FF", "#A00000"),
         2: ("#FFFFFF", "#BBDDFF", "#FFC0C0"),
    }
    supported = {"WILLR_5", "WILLR_14", "WILLR_20"}
    for i, row in enumerate(customdata):
        if i >= len(shown) or i >= len(y):
            continue
        for j, cell in enumerate(row):
            if j >= len(shown[i]) or j >= len(x) or not isinstance(cell, dict):
                continue
            if cell.get("indicator_key") not in supported:
                continue
            style = cell.get("willr_visual_alignment")
            midpoint = cell.get("willr_visual_midpoint")
            failure = cell.get("willr_visual_momentum_failure")
            if style not in ("Magenta", "Turquoise") and midpoint not in ("Bullish", "Bearish") and failure not in ("Bullish", "Bearish"):
                continue
            # Flags originate only from the guarded WILLR presentation. Do not
            # annotate missing/malformed values or contradictory event flags.
            try:
                value_text = str(shown[i][j])
                displayed = float(value_text.replace("−", "-"))
                score = float(hm.z[i][j])
            except (TypeError, ValueError, IndexError, OverflowError):
                continue
            if not -100 <= displayed <= 0 or score not in palettes:
                continue
            if midpoint in ("Bullish", "Bearish") and failure in ("Bullish", "Bearish") and midpoint != failure:
                midpoint = failure = ""
            arrow_color, blue, red = palettes[score]
            if style in ("Magenta", "Turquoise"):
                color = _WILLR_MAGENTA if style == "Magenta" else _WILLR_TURQUOISE
                xs, ys, labels = colored.setdefault(color, ([], [], []))
                xs.append(x[j]); ys.append(y[i]); labels.append(value_text)
                shown[i][j] = ""
            # Estimate the half-width of the actual number at 12px, then
            # anchor symbols at its edges with a small 2px clearance. This
            # avoids UO's fixed offset overlapping a longer negative value.
            half_width = sum(3.5 if c == "." else 7.0 for c in value_text) / 2
            offset = int(np.ceil(half_width + 2))
            for event, symbol, color, shift, anchor in (
                (midpoint, "▲" if midpoint == "Bullish" else "▼", arrow_color, -offset, "right"),
                (failure, "◆", blue if failure == "Bullish" else red, offset, "left"),
            ):
                if event not in ("Bullish", "Bearish"):
                    continue
                fig.add_annotation(
                    x=x[j], y=y[i], xref="x", yref="y", text=symbol,
                    showarrow=False, xshift=shift, yshift=0,
                    xanchor=anchor, yanchor="middle", borderpad=0,
                    font=dict(size=12, color=color), captureevents=False,
                )
    if colored:
        hm.text = shown
        for color, (xs, ys, labels) in colored.items():
            fig.add_trace(go.Scatter(
                x=xs, y=ys, mode="text", text=labels, textposition="middle center",
                textfont=dict(size=12, color=color), hoverinfo="skip", showlegend=False,
            ))


def make_rolling_heatmap_figure(
    hm: PlotlyHeatmapInputs,
    *,
    title: str = "Rolling Signal Heatmap",
) -> go.Figure:
    """
    Build the Plotly figure using:
    - z = score-based color levels
    - text = raw indicator values shown in-cell
    - customdata = hover payload
    """
    # 5-level discrete mapping around scores -2..+2.
    # We keep this simple; you can swap colors later without changing schema.
    colorscale = [
        [0.0, "#8B0000"],   # strong sell
        [0.25, "#CD5C5C"],  # sell
        [0.5, "#D3D3D3"],   # neutral
        [0.75, "#90EE90"],  # buy
        [1.0, "#006400"],   # strong buy
    ]

    # RSH presentation copy only. Keep hm.customdata unchanged because
    # existing overlays and downstream consumers depend on adapter-owned
    # metadata remaining stable.
    hover_customdata = [
        [
            dict(cell)
            if isinstance(cell, dict)
            else cell
            for cell in row
        ]
        for row in hm.customdata
    ]

    try:
        price_row_idx = hm.row_keys.index(
            "__PRICE__"
        )
    except ValueError:
        price_row_idx = None

    price_hover_row = (
        hover_customdata[price_row_idx]
        if (
            price_row_idx is not None
            and price_row_idx
            < len(hover_customdata)
        )
        else []
    )

    for row_idx, row_key in enumerate(
        hm.row_keys
    ):
        if not str(row_key).startswith(
            "VWMA_"
        ):
            continue

        if row_idx >= len(
            hover_customdata
        ):
            continue

        for col_idx, cell in enumerate(
            hover_customdata[row_idx]
        ):
            if not isinstance(cell, dict):
                continue

            price_cell = (
                price_hover_row[col_idx]
                if (
                    col_idx
                    < len(price_hover_row)
                    and isinstance(
                        price_hover_row[col_idx],
                        dict,
                    )
                )
                else {}
            )

            cell.update(
                build_vwma_hover_opening(
                    cell,
                    price_cell,
                )
            )

    # Presentation-only overrides on a copy; the upstream SCD payload and
    # classification metadata remain unchanged.
    for row_idx, row_key in enumerate(hm.row_keys):
        if row_idx >= len(hover_customdata):
            continue
        if not str(row_key).startswith(("STOCH_", "MACD_", "CCI_")):
            continue
        for cell in hover_customdata[row_idx]:
            if not isinstance(cell, dict):
                continue
            cell["scd_value_line"] = (
                f"Value: {cell.get('formatted_value', '')}<br>"
            )
            if str(row_key).startswith("CCI_"):
                cell.update(format_stoch_hover_presentation(cell))
            elif str(row_key).startswith("MACD_"):
                presented = format_macd_hover_presentation(cell)
                cell.update(presented)
                cell["macd_context_block"] = ""
                cell["macd_interpretation_block"] = (
                    cell.get("scd_macd_context_block", "")
                )
            else:
                cell.update(format_stoch_hover_presentation(cell))
            cell["rolling_value_line"] = cell["scd_value_line"]

    for row in hover_customdata:
        for cell in row:
            if isinstance(cell, dict):
                cell.setdefault(
                    "rolling_value_line",
                    cell.get("mfi_value_line") or
                    cell.get("roc_value_line") or
                    f"Value: {cell.get('formatted_value', '')}<br>",
                )
                if str(cell.get("indicator_key", "")).startswith(("CMF_", "BB_PCT_B", "BB_BW", "ADX_")):
                    cell["rolling_value_line"] = _bold_hover_prefix(
                        cell["rolling_value_line"], "Value"
                    )
                    if str(cell.get("indicator_key", "")).startswith("ADX_"):
                        cell["rolling_value_line"] = cell["rolling_value_line"].replace(
                            " | Price:", " | <b>Price:</b>"
                        ).replace(" | Vol:", " | <b>Vol:</b>")

    # WILLR owns its complete assembled hover. Other rows supply an empty
    # block so the common Plotly template has no unresolved placeholder.
    for row in hover_customdata:
        for cell in row:
            if isinstance(cell, dict):
                prepare_willr_heatmap_hover(cell, opening_key="rolling_value_line")

    hovertemplate = (
        "<b>%{customdata.display_name}</b><br>"
        "Date: %{customdata.date}<br>"
        "<br>"
        "%{customdata.willr_heatmap_hover_block}"
        "%{customdata.rolling_value_line}"
        "%{customdata.crossover_summary_block}"
        "%{customdata.crossover_context_block}"
        "%{customdata.delta_line}"
        "%{customdata.trend_line}"
        "%{customdata.bb_bw_context_block}"
        "%{customdata.alignment_line}"
        "%{customdata.roc_rvol_block}"
        "%{customdata.ma_context_block}"
        "%{customdata.adx_context_block}"
        "%{customdata.uo_context_block}"
        "%{customdata.signal_line}"
        "%{customdata.roc_event_block}"
        "%{customdata.mfi_event_block}"
        "%{customdata.adx_crossover_block}"
        "%{customdata.adx_visual_divergence_block}"
        "%{customdata.adx_visual_spread_block}"
        "%{customdata.hma_post_signal_block}"
        "%{customdata.vwma_post_signal_block}"
        "%{customdata.cci_context_block}"
        "%{customdata.bbp_exhaustion_context_block}"
        "%{customdata.cmf_context_block}"
        "%{customdata.dpo_context_block}"
        "%{customdata.bullbear_context_block}"
        "%{customdata.rule_block}"
        "%{customdata.roc_standing_block}"
        "%{customdata.roc_interpretation_block}"
        "%{customdata.mfi_standing_block}"
        "%{customdata.mfi_volume_activity_block}"
        "%{customdata.mfi_interpretation_block}"
        "%{customdata.adx_interpretation_block}"
        "%{customdata.bb_pct_b_post_rule_block}"
        "%{customdata.cmf_interpretation_block}"
        "%{customdata.cci_interpretation_block}"
        "%{customdata.stoch_context_block}"
        "%{customdata.macd_context_block}"
        "%{customdata.macd_interpretation_block}"
        "%{customdata.bbp_context_interpretation_block}"
        "%{customdata.vwma_context_interpretation_block}"
        "%{customdata.hma_context_interpretation_block}"
        "%{customdata.notes_block}"
        "%{customdata.definition_block}"
        "%{customdata.how_to_read_block}"
        "%{customdata.band_context_block}"
        "%{customdata.volume_block}"
        "%{customdata.volume_vs_avg_block}"
        "<extra></extra>"
    )

    fig = go.Figure(
        data=go.Heatmap(
            z=hm.z,
            x=hm.x,
            y=hm.y,
            text=hm.text,
            texttemplate="%{text}",
            customdata=hover_customdata,
            colorscale=colorscale,
            zmin=-2,
            zmax=2,
            hovertemplate=hovertemplate,
            colorbar=dict(title="Score"),
        )
    )

    apply_bbp_divergence_text_overlay(
        fig,
        text=hm.text,
        customdata=hm.customdata,
        x=hm.x,
        y=hm.y,
    )

    apply_bbp_exhaustion_turn_overlay(
        fig,
        customdata=hm.customdata,
        x=hm.x,
        y=hm.y,
    )

    apply_cci_divergence_text_overlay(
        fig,
        text=hm.text,
        customdata=hm.customdata,
        x=hm.x,
        y=hm.y,
    )

    apply_cci_zero_line_arrow_overlay(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )

    apply_roc_divergence_text_overlay(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )
    apply_roc_zero_line_arrow_overlay(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )

    apply_mfi_value_event_overlays(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )

    apply_uo_divergence_symbol_overlay(
        fig,
        customdata=hm.customdata,
        x=hm.x,
        y=hm.y,
    )

    apply_macd_signal_crossover_overlay(
        fig,
        customdata=hm.customdata,
        x=hm.x,
        y=hm.y,
    )

    apply_adx_di_crossover_overlay(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )

    apply_stoch_divergence_text_overlay(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )
    apply_stoch_kd_crossover_overlay(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )

    apply_hma_turn_text_overlay(
        fig,
        text=hm.text,
        customdata=hm.customdata,
        x=hm.x,
        y=hm.y,
    )

    apply_vwma_volume_extreme_text_overlay(
        fig,
        text=hm.text,
        customdata=hm.customdata,
        x=hm.x,
        y=hm.y,
    )

    # Append CMF suffix after all other indicator overlays have finished.
    fig.data[0].text = build_cmf_easing_heatmap_text(
        fig.data[0].text, hm.customdata,
    )

    apply_bollinger_pct_b_visual_overlay(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )

    apply_adx_visual_value_overlays(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )
    apply_willr_value_event_overlays(
        fig, customdata=hm.customdata, x=hm.x, y=hm.y,
    )

    # Display all row labels on ''rolling signals heatmap'
    row_count = max(len(hm.y), 1)
    dynamic_height = max(450, 28 * row_count + 140)

    fig.update_layout(
        title=title,
        margin=dict(l=150, r=20, t=80, b=20),   # larger left margin for row labels
        height=dynamic_height,
        hoverlabel=dict(align="left"),
    )

    fig.update_xaxes(side="top", type="category")    # Move date to top of heatmap
    fig.update_yaxes(
        autorange="reversed",
        automargin=True,
        tickfont=dict(size=11),
        showgrid=False,
    )

    return fig