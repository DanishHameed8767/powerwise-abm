"""Manual source estimates and an explicit, local-time outage calendar.

Solar is a user-scaled daylight curve, not a weather forecast. All source watts
are usable output at the common household supply limit. Storage is tracked in
AC-equivalent energy using fixed inverter efficiency. Separate charging losses
and charger power limits during an outage are not modelled.
"""

import math


def calendar(case):
    if case.outages:
        return [dict(start=w.start, hours=w.hours, minute=w.minute, day=w.day) for w in case.outages]
    hour, minute = map(int, case.start.split(":"))
    start = hour * 60 + minute
    gap = case.grid_hours * 60
    return [
        dict(start=f"{int((start + i * (case.hours * 60 + gap)) // 60) % 24:02d}:{int(start + i * (case.hours * 60 + gap)) % 60:02d}",
             hours=case.hours, minute=start + i * (case.hours * 60 + gap),
             day=int((start + i * (case.hours * 60 + gap)) // 1440))
        for i in range(case.steps)
    ]


def sources(case, window):
    solar, generator = [], []
    for t in range(int(window["hours"] * 4)):
        hour = ((window["minute"] + t * 15 + 7.5) % 1440) / 60
        sun = 0
        if case.supply in ("solar", "hybrid") and case.solar_start < hour < case.solar_end:
            progress = (hour - case.solar_start) / (case.solar_end - case.solar_start)
            sun = round(case.solar_watts * math.sin(math.pi * progress))
        gen = (
            case.generator_watts
            if case.supply in ("generator", "hybrid")
            and case.generator_start <= t * 15 < case.generator_start + case.generator_minutes
            else 0
        )
        solar.append(sun)
        generator.append(gen)
    return solar, generator


def has_battery(case):
    return case.supply in ("ups", "solar", "hybrid") and case.battery_wh > 0


def supply_notice(case, window, solar, generator):
    """Explain a valid but easily misunderstood solar-only outage setup."""
    if case.supply not in ("solar", "hybrid") or has_battery(case):
        return None
    external = [s + g for s, g in zip(solar, generator)]
    if all(external):
        return None
    end = int(window["minute"] + window["hours"] * 60) % 1440
    times = f"{window['start']}–{end // 60:02d}:{end % 60:02d}"
    daylight = f"{case.solar_start:02d}:00–{case.solar_end:02d}:00"
    if any(external):
        return dict(
            code="solar_without_storage_partial_daylight",
            title="Solar does not cover the whole outage",
            detail=f"For {times}, power is unavailable during part of the outage. Solar hours are {daylight}. Without a battery, appliances can only run while a source is generating power.",
            action="Check the requested running times. Appliances needed throughout the outage require a source available throughout it.",
        )
    if case.solar_watts == 0:
        return dict(
            code="solar_output_not_configured",
            title="Solar output is set to 0 W",
            detail=f"No solar output is configured for {times}, and there is no battery or active generator to supply power.",
            action="Enter the expected usable solar output and check the outage time.",
        )
    return dict(
        code="solar_without_storage_at_night",
        title="No solar power during this outage",
        detail=f"Solar is estimated at 0 W throughout {times}. Your configured solar hours are {daylight}. With no battery or active generator, no backup power is available.",
        action="Check the actual outage time. An evening outage needs stored energy or another backup source.",
    )
