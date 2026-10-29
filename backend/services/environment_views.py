"""Compose dated evidence and deterministic findings independently of retrieval/cache."""
from copy import deepcopy
from datetime import datetime, timedelta

from sqlalchemy import select

from backend.models.environment import PlaceAssociation, SourceCheck
from backend.repositories.water import current_conditions, freshness, iso
from backend.services.environment_contracts import API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, PRODUCTS, POLICIES, digest


def load_overview(session, region_id, now, details=False):
    view = current_conditions(session, region_id, now, details)
    from backend.repositories.weather_expansion import region_temperature, scalar_payload
    view["temperature"] = region_temperature(session, region_id, now)
    view["discharge"] = scalar_payload(session, "discharge", f"pegelonline:{view['water']['station']['id']}" if view['water']['station'] else None, now)
    view["associations"] = [dict(id=row.id, entityId=row.entity_id, topic=row.topic,
        method=row.method, scope=row.scope, distanceKm=row.distance_km, state=row.state,
        candidates=row.candidates, reason=row.reason, version=row.version)
        for row in session.scalars(select(PlaceAssociation).where(
            PlaceAssociation.place_id == region_id, PlaceAssociation.valid_to.is_(None)))]
    view["sourceChecks"] = {row.product: dict(lastAttempt=iso(row.last_attempt),
        lastSuccess=iso(row.last_success) if row.last_success else None,
        lastFailure=iso(row.last_failure) if row.last_failure else None, status=row.status)
        for row in session.scalars(select(SourceCheck).where(SourceCheck.place_id == region_id))}
    return view


def evaluate_overview(payload, now, cache):
    view = deepcopy(payload)
    findings, notices = [], []
    for family, stamp_key in (("water", "observedAt"), ("rainfall", "windowEnd"), ("temperature", "observedAt")):
        data = view[family]
        stamp = data.get(stamp_key)
        data.update(freshness(datetime.fromisoformat(stamp) if stamp else None, now, POLICIES[family]["freshnessHours"]))
        association = next((row for row in view["associations"] if row["topic"] == family), None)
        if data["status"] != "current":
            notices.append({"code": "evidence.missing" if data["status"] == "unavailable" else "evidence.stale",
                            "params": {"topic": family, "observedAt": stamp}})
        check = view["sourceChecks"].get(PRODUCTS[family])
        if check and check["status"] != "succeeded":
            notices.append({"code": "source.update_failed", "params": {"topic": family, "lastSuccess": check["lastSuccess"]}})
        if association is None or association["state"] != "verified":
            notices.append({"code": "place.ambiguous" if association and association["state"] == "ambiguous" else "place.unavailable",
                            "params": {"topic": family, "candidates": association["candidates"] if association else []}})
            continue
        evidence = data.get("evidence")
        if data["status"] != "current" or not evidence:
            continue
        source = "pegelonline" if family == "water" else "dwd"
        if association["entityId"] != f"{source}:{data['station']['id']}":
            notices.append({"code": "place.unavailable", "params": {"topic": family, "candidates": []}})
            continue
        params = {"levelCm": data["levelCm"], "observedAt": stamp} if family == "water" else {
            "temperatureC": data["value"], "observedAt": stamp, "statistic": "hourly_value", "heightM": 2
        } if family == "temperature" else {"totalMm": data["totalMm"], "from": data["windowStart"], "to": stamp, "hoursCovered": 24}
        code = {"water": "gauge.reading", "temperature": "weather.temperature", "rainfall": "weather.precipitation_window"}[family]
        findings.append(dict(findingId=digest([code, evidence["revisionId"], association["id"], INTERPRETATION_VERSION]),
            code=code, params=params, evidenceRefs=[evidence], associationRefs=[association["id"]],
            placeId=view["discoveryRegion"]["id"], viewVersion=VIEW_VERSION, evaluatedAt=iso(now),
            validUntil=iso(datetime.fromisoformat(stamp) + timedelta(hours=POLICIES[family]["freshnessHours"])),
            interpretationVersion=INTERPRETATION_VERSION, eligibility="current", quality=evidence["quality"]))
        if family == "water":
            mean = data.get("meanComparison")
            references = data.get('referenceComparisons', [])
            selected_reference = next((r for r in references if (r['code'] == 'MNW' and r['differenceCm'] < 0)
                                      or (r['code'] == 'MHW' and r['differenceCm'] > 0)), None)
            if selected_reference:
                mean = selected_reference
            if mean and not data.get("tidal"):
                code = "gauge.reference_comparison"
                findings.append({**findings[-1], "findingId": digest([code, evidence["revisionId"], association["id"], INTERPRETATION_VERSION]),
                    "code": code, "params": {**params, "referenceCode": mean.get('code', 'MW'), "referenceCm": mean["meanCm"],
                        "differenceCm": mean["differenceCm"], "periodStart": mean["periodStart"], "periodEnd": mean["periodEnd"]}})
            change = view.get("change24h")
            if change and all(change.get("evidenceRefs", [])) and len(change.get("evidenceRefs", [])) == 2:
                code = "gauge.change"
                refs = change["evidenceRefs"]
                findings.append({**findings[-1], "findingId": digest([code, [r["revisionId"] for r in refs], association["id"], INTERPRETATION_VERSION]),
                    "code": code, "evidenceRefs": refs,
                    "params": {key: change[key] for key in ("deltaCm", "from", "to", "elapsedHours")},
                    "quality": "provisional" if any(r["quality"] == "provisional" for r in refs)
                        else "validated" if all(r["quality"] == "validated" for r in refs) else "unknown"})
    if view["water"]["status"] != "current":
        view["change24h"] = None
    discharge = view['discharge']
    discharge.update(freshness(datetime.fromisoformat(discharge['observedAt']) if discharge['observedAt'] else None, now, 2))
    # One water finding, then precipitation and temperature: maximum three overview slots.
    water_findings = [f for f in findings if f['code'].startswith('gauge.')]
    preferred = next((f for f in water_findings if f['code'] == 'gauge.reference_comparison'),
        next((f for f in water_findings if f['code'] == 'gauge.change'), water_findings[0] if water_findings else None))
    view['overviewFindings'] = ([preferred] if preferred else []) + [f for f in findings if f['code'].startswith('weather.')]
    view.update(findings=findings, notices=notices, meta={"apiVersion": API_VERSION, "viewVersion": VIEW_VERSION,
        "interpretationVersion": INTERPRETATION_VERSION, "evaluatedAt": iso(now), "cache": cache})
    return view
