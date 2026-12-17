"""One plain-language sentence per FAIL/REVIEW rule result, built from the
records behind it (e.g. "Planted 2025-06-19, but the Wet Crop 2025 planting
window is 2025-05-02 to 2025-08-30."). Presentation only: the outcome itself
is decided by the rule engine; this just explains it with the actual values.

`case` is the decision-table case that matched (observations["case"]).
Anything not covered here falls back to the rule's own reason text."""

from __future__ import annotations

from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from catalog.loader import load_category_mappings


def _d(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _fmt(value) -> str:
    d = _d(value)
    return d.isoformat() if d else "?"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _verb(n: int) -> str:
    return "shows" if n == 1 else "show"


def _dates(values, limit: int = 3) -> str:
    ds = sorted({d for d in (_d(v) for v in values) if d})
    shown = ", ".join(d.isoformat() for d in ds[:limit])
    return shown + (f" and {len(ds) - limit} more" if len(ds) > limit else "")


def summarize(
    rule_id: str,
    case: str | None,
    *,
    diary: dict | None,
    photos: list[dict],
    fertilizer: list[dict],
    season: dict | None,
    season_label: str,
    fallback: str,
) -> str:
    maps = load_category_mappings()
    rice_cats = set(maps.get("rice_photo_categories", []))
    mon_cats = set(maps.get("monitoring_photo_categories", []))
    diary = diary or {}
    crop = (diary.get("crop") or "").strip()
    planted = _d(diary.get("planting_date"))
    straw = _d(diary.get("straw_management_date"))

    if rule_id == "C1":
        non_rice = [p for p in photos if p.get("category") == "Non-rice"]
        rice = [p for p in photos if p.get("category") in rice_cats]
        if case == "diary_rice__photo_non_rice":
            return f"Field diary says rice, but {_plural(len(non_rice), 'photo')} {'is' if len(non_rice) == 1 else 'are'} Non-rice."
        if case == "diary_non_rice__photo_rice":
            cats = ", ".join(sorted({p['category'] for p in rice}))
            return f"Field diary says {crop or 'non-rice'}, but {_plural(len(rice), 'photo')} {_verb(len(rice))} rice stages ({cats})."
        if case == "no_diary__photo_rice":
            return f"No field diary, but {_plural(len(rice), 'photo')} {_verb(len(rice))} rice stages."

    if rule_id == "C2":
        mon = [p for p in photos if p.get("category") in mon_cats and _d(p.get("capture_date"))]
        if case == "monitoring_photo_outside_window" and planted:
            end = planted + timedelta(days=120)
            out = [p for p in mon if not planted <= _d(p["capture_date"]) <= end]
            early = [p for p in out if _d(p["capture_date"]) < planted]
            late = [p for p in out if _d(p["capture_date"]) > end]
            parts = []
            if early:
                parts.append(f"{_plural(len(early), 'monitoring photo')} before planting ({_dates([p['capture_date'] for p in early])})")
            if late:
                parts.append(f"{_plural(len(late), 'monitoring photo')} after day 120 ({_dates([p['capture_date'] for p in late])})")
            return "; ".join(parts) + f". Window: {planted} to {end}."
        if case == "no_planting_date__has_monitoring_photos":
            return f"{_plural(len(mon), 'dated monitoring photo')}, but no planting date in the field diary."

    if rule_id == "C3":
        if case == "planting_outside_window" and planted and season:
            start = _d(season.get("start_date")) + relativedelta(months=-1)
            end = _d(season.get("end_date")) + relativedelta(months=-3)
            return f"Planted {planted}, but the {season_label} planting window is {start} to {end}."
        if case == "no_planting_date":
            return "No planting date in the field diary."
        if case == "no_season_dates":
            return f"Season dates are not configured for {season_label}."

    if rule_id == "C4":
        if case == "straw_not_before_planting" and straw and planted:
            when = "on the same day as" if straw == planted else f"{(straw - planted).days} days after"
            return f"Straw management {straw} is {when} planting ({planted}); it must be before."
        if case == "no_planting_date__has_straw_date":
            return f"Straw management on {_fmt(straw)}, but no planting date in the field diary."

    if rule_id == "C5":
        dated = sorted(
            (f for f in fertilizer if _d(f.get("applied_date")) and f.get("application_id") is not None),
            key=lambda f: f["application_id"],
        )
        if case == "applied_on_or_before_planting" and planted:
            bad = [f for f in dated if _d(f["applied_date"]) <= planted]
            return (
                f"Fertilizer applied on {_dates([f['applied_date'] for f in bad])}, "
                f"on or before planting ({planted}); it must be after."
            )
        if case == "applications_out_of_sequence":
            for prev, cur in zip(dated, dated[1:]):
                if _d(cur["applied_date"]) < _d(prev["applied_date"]):
                    return (
                        f"A later-recorded application is dated {_fmt(cur['applied_date'])}, "
                        f"before the previous one ({_fmt(prev['applied_date'])})."
                    )
        if case == "no_planting_date__has_fertilizer":
            return f"{_plural(len({_fmt(f['applied_date']) for f in dated}), 'dated fertilizer application')}, but no planting date in the field diary."

    return fallback
