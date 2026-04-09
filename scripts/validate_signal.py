"""
CrowdCast Phase 0: Signal Validation Script

Validates that PredictHQ event data correlates with known tower problem areas.
Outputs a spreadsheet for customer review.

Usage:
    pip install -r requirements.txt
    export PREDICTHQ_API_KEY="your-key-here"
    python validate_signal.py

Or without a real API key, uses mock data for demonstration:
    python validate_signal.py --mock
"""

import argparse
import csv
import math
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

BASELINE_UTILIZATION = 0.6  # 60% of tower capacity assumed occupied by normal traffic
SEARCH_RADIUS_KM = 2.0

CATEGORY_MULTIPLIERS = {
    "concerts": 1.0,
    "performing-arts": 1.0,
    "sports": 0.95,
    "festivals": 0.8,
    "conferences": 0.7,
    "community": 1.2,
    "politics": 1.5,  # protests, rallies
    "outdoor-concert": 1.2,
}

CATEGORY_MEDIAN_CAPACITY = {
    "concerts": 15000,
    "performing-arts": 5000,
    "sports": 30000,
    "festivals": 25000,
    "conferences": 3000,
    "community": 5000,
    "politics": 10000,
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two lat/lon points in kilometers."""
    R = 6371.0
    lat1_r, lat2_r = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def load_towers(csv_path: str) -> pd.DataFrame:
    """Load tower data from CSV."""
    towers = pd.read_csv(csv_path)
    required_cols = {"tower_id", "lat", "lon"}
    if not required_cols.issubset(towers.columns):
        missing = required_cols - set(towers.columns)
        print(f"ERROR: Tower CSV missing columns: {missing}")
        sys.exit(1)
    if "capacity" not in towers.columns:
        towers["capacity"] = 2000  # fallback
        print("WARNING: No 'capacity' column in tower CSV. Using default 2000.")
    print(f"Loaded {len(towers)} towers from {csv_path}")
    return towers


def fetch_events_predicthq(api_key: str, metros: list[dict]) -> list[dict]:
    """Fetch upcoming events from PredictHQ API for given metro areas."""
    import requests

    events = []
    today = datetime.now(tz=None).strftime("%Y-%m-%d")
    end_date = (datetime.now(tz=None) + timedelta(days=14)).strftime("%Y-%m-%d")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }

    for metro in metros:
        params = {
            "within": f"{50}km@{metro['lat']},{metro['lon']}",
            "active.gte": today,
            "active.lte": end_date,
            "category": "concerts,performing-arts,sports,festivals,conferences,community",
            "sort": "rank",
            "limit": 50,
        }

        try:
            resp = requests.get(
                "https://api.predicthq.com/v1/events/",
                headers=headers,
                params=params,
                timeout=30,
            )
            if resp.status_code == 429:
                print(f"  Rate limited for {metro['name']}. Skipping.")
                continue
            resp.raise_for_status()
            data = resp.json()
            for event in data.get("results", []):
                location = event.get("location", [])
                lat = location[1] if len(location) >= 2 else None
                lon = location[0] if len(location) >= 2 else None

                # Skip events outside continental US bounding box
                if lat and lon:
                    if not (24.0 <= lat <= 50.0 and -125.0 <= lon <= -66.0):
                        continue

                venue_capacity = None
                entities = event.get("entities", [])
                for entity in entities:
                    if entity.get("type") == "venue":
                        venue_capacity = entity.get("formatted_address_capacity")
                        break

                events.append(
                    {
                        "id": event.get("id"),
                        "title": event.get("title", "Unknown"),
                        "category": event.get("category", "unknown"),
                        "start": event.get("start", ""),
                        "end": event.get("end", ""),
                        "lat": lat,
                        "lon": lon,
                        "venue_capacity": venue_capacity,
                        "rank": event.get("rank", 0),
                        "metro": metro["name"],
                        "status": event.get("state", "active"),
                    }
                )
            print(
                f"  {metro['name']}: {len(data.get('results', []))} events found"
            )
        except Exception as e:
            print(f"  ERROR fetching {metro['name']}: {e}")

    return events


def generate_mock_events() -> list[dict]:
    """Generate mock event data for testing without API key."""
    base_date = datetime.now(tz=None)
    return [
        {
            "id": "mock-1",
            "title": "Taylor Swift - The Eras Tour",
            "category": "concerts",
            "start": (base_date + timedelta(days=3)).isoformat(),
            "end": (base_date + timedelta(days=3, hours=4)).isoformat(),
            "lat": 33.9535,
            "lon": -118.3390,
            "venue_capacity": 70000,
            "rank": 95,
            "metro": "Los Angeles",
            "status": "active",
        },
        {
            "id": "mock-2",
            "title": "CMA Music Festival",
            "category": "festivals",
            "start": (base_date + timedelta(days=5)).isoformat(),
            "end": (base_date + timedelta(days=8)).isoformat(),
            "lat": 36.1627,
            "lon": -86.7816,
            "venue_capacity": 50000,
            "rank": 88,
            "metro": "Nashville",
            "status": "active",
        },
        {
            "id": "mock-3",
            "title": "NYC Marathon Expo",
            "category": "community",
            "start": (base_date + timedelta(days=6)).isoformat(),
            "end": (base_date + timedelta(days=6, hours=8)).isoformat(),
            "lat": 40.7580,
            "lon": -73.9855,
            "venue_capacity": 30000,
            "rank": 75,
            "metro": "New York",
            "status": "active",
        },
        {
            "id": "mock-4",
            "title": "Ultra Music After-Party",
            "category": "concerts",
            "start": (base_date + timedelta(days=7)).isoformat(),
            "end": (base_date + timedelta(days=7, hours=6)).isoformat(),
            "lat": 25.7617,
            "lon": -80.1918,
            "venue_capacity": 15000,
            "rank": 65,
            "metro": "Miami",
            "status": "active",
        },
        {
            "id": "mock-5",
            "title": "Food Truck Festival",
            "category": "community",
            "start": (base_date + timedelta(days=9)).isoformat(),
            "end": (base_date + timedelta(days=9, hours=10)).isoformat(),
            "lat": 30.2672,
            "lon": -97.7431,
            "venue_capacity": 8000,
            "rank": 50,
            "metro": "Austin",
            "status": "active",
        },
        {
            "id": "mock-6",
            "title": "Red Rocks Concert - Imagine Dragons",
            "category": "concerts",
            "start": (base_date + timedelta(days=10)).isoformat(),
            "end": (base_date + timedelta(days=10, hours=3)).isoformat(),
            "lat": 39.7564,
            "lon": -105.2091,
            "venue_capacity": 9525,
            "rank": 72,
            "metro": "Denver",
            "status": "active",
        },
        {
            "id": "mock-7",
            "title": "Cubs vs Cardinals",
            "category": "sports",
            "start": (base_date + timedelta(days=11)).isoformat(),
            "end": (base_date + timedelta(days=11, hours=3)).isoformat(),
            "lat": 41.8827,
            "lon": -87.6233,
            "venue_capacity": 41649,
            "rank": 68,
            "metro": "Chicago",
            "status": "active",
        },
        {
            "id": "mock-8",
            "title": "Local Jazz Festival",
            "category": "performing-arts",
            "start": (base_date + timedelta(days=4)).isoformat(),
            "end": (base_date + timedelta(days=4, hours=5)).isoformat(),
            "lat": 34.0141,
            "lon": -118.2879,
            "venue_capacity": 3000,
            "rank": 35,
            "metro": "Los Angeles",
            "status": "active",
        },
    ]


def find_affected_towers(
    event_lat: float, event_lon: float, towers: pd.DataFrame, radius_km: float
) -> pd.DataFrame:
    """Find towers within radius of an event."""
    distances = towers.apply(
        lambda row: haversine_km(event_lat, event_lon, row["lat"], row["lon"]),
        axis=1,
    )
    mask = distances <= radius_km
    result = towers[mask].copy()
    result["distance_km"] = distances[mask]
    return result


def score_severity(
    venue_capacity: int | None,
    category: str,
    affected_towers: pd.DataFrame,
) -> dict:
    """Score event severity using the heuristic formula."""
    if venue_capacity is None:
        venue_capacity = CATEGORY_MEDIAN_CAPACITY.get(category, 10000)
        confidence = "low"
    else:
        confidence = "high"

    multiplier = CATEGORY_MULTIPLIERS.get(category, 1.0)
    base_crowd = venue_capacity * multiplier

    if len(affected_towers) == 0:
        return {
            "severity": "LOW",
            "base_crowd": base_crowd,
            "tower_count": 0,
            "tower_load_ratio": 0.0,
            "available_capacity": 0,
            "confidence": confidence,
        }

    total_capacity = affected_towers["capacity"].sum()
    available_capacity = total_capacity * (1 - BASELINE_UTILIZATION)

    if available_capacity <= 0:
        tower_load_ratio = float("inf")
    else:
        tower_load_ratio = base_crowd / available_capacity

    if tower_load_ratio > 0.8 or base_crowd > 50000:
        severity = "HIGH"
    elif tower_load_ratio > 0.5 or base_crowd > 15000:
        severity = "MEDIUM"
    else:
        severity = "LOW"

    return {
        "severity": severity,
        "base_crowd": int(base_crowd),
        "tower_count": len(affected_towers),
        "tower_load_ratio": round(tower_load_ratio, 3),
        "available_capacity": int(available_capacity),
        "confidence": confidence,
    }


def detect_overlaps(scored_events: list[dict]) -> list[dict]:
    """Detect multi-event overlap on the same tower cluster + date."""
    from collections import defaultdict

    # Group events by date + affected tower IDs
    date_tower_groups = defaultdict(list)
    for event in scored_events:
        event_date = event["start"][:10] if event.get("start") else "unknown"
        tower_ids = event.get("affected_tower_ids", [])
        for tid in tower_ids:
            key = (event_date, tid)
            date_tower_groups[key].append(event)

    # Find towers with multiple events on the same day
    overlap_warnings = []
    seen_pairs = set()
    for (date, tower_id), events in date_tower_groups.items():
        if len(events) > 1:
            pair_key = (date, tuple(sorted(e["id"] for e in events)))
            if pair_key not in seen_pairs:
                seen_pairs.add(pair_key)
                total_crowd = sum(e.get("base_crowd", 0) for e in events)
                event_names = [e["title"] for e in events]
                overlap_warnings.append(
                    {
                        "date": date,
                        "tower_id": tower_id,
                        "events": event_names,
                        "combined_crowd": total_crowd,
                        "warning": f"OVERLAP: {len(events)} events on {date} near tower {tower_id}, combined crowd {total_crowd:,}",
                    }
                )

    return overlap_warnings


def main():
    parser = argparse.ArgumentParser(description="CrowdCast Signal Validation")
    parser.add_argument(
        "--mock", action="store_true", help="Use mock data instead of PredictHQ API"
    )
    parser.add_argument(
        "--towers",
        default="scripts/sample_towers.csv",
        help="Path to tower CSV file",
    )
    parser.add_argument(
        "--output",
        default="output/signal_validation.xlsx",
        help="Output spreadsheet path",
    )
    args = parser.parse_args()

    # Load towers
    towers = load_towers(args.towers)

    # Get unique metro areas from tower data
    metros = []
    if "metro_area" in towers.columns:
        for metro_name, group in towers.groupby("metro_area"):
            metros.append(
                {
                    "name": metro_name,
                    "lat": group["lat"].mean(),
                    "lon": group["lon"].mean(),
                }
            )
    else:
        metros = [{"name": "Default", "lat": towers["lat"].mean(), "lon": towers["lon"].mean()}]

    print(f"\nMetro areas: {[m['name'] for m in metros]}")

    # Fetch events
    if args.mock:
        print("\n--- Using MOCK event data ---")
        events = generate_mock_events()
    else:
        api_key = os.environ.get("PREDICTHQ_API_KEY")
        if not api_key:
            print(
                "ERROR: Set PREDICTHQ_API_KEY environment variable, or use --mock"
            )
            sys.exit(1)
        print(f"\nFetching events from PredictHQ for {len(metros)} metros...")
        events = fetch_events_predicthq(api_key, metros)

    if not events:
        print("No events found. Nothing to score.")
        sys.exit(0)

    print(f"\nTotal events: {len(events)}")

    # Score each event
    results = []
    for event in events:
        if event.get("lat") is None or event.get("lon") is None:
            continue

        if event.get("status") in ("cancelled", "postponed"):
            continue

        affected = find_affected_towers(
            event["lat"], event["lon"], towers, SEARCH_RADIUS_KM
        )

        score = score_severity(
            event.get("venue_capacity"), event.get("category", "unknown"), affected
        )

        lead_time_days = None
        if event.get("start"):
            try:
                event_dt = datetime.fromisoformat(
                    event["start"].replace("Z", "+00:00")
                )
                lead_time_days = (event_dt.replace(tzinfo=None) - datetime.now(tz=None)).days
            except (ValueError, TypeError):
                pass

        result = {
            "id": event["id"],
            "title": event["title"],
            "category": event.get("category", "unknown"),
            "metro": event.get("metro", ""),
            "start": event.get("start", "")[:16],
            "venue_capacity": event.get("venue_capacity"),
            "est_crowd": score["base_crowd"],
            "affected_towers": score["tower_count"],
            "tower_load_ratio": score["tower_load_ratio"],
            "available_capacity": score["available_capacity"],
            "severity": score["severity"],
            "confidence": score["confidence"],
            "lead_time_days": lead_time_days,
            "affected_tower_ids": affected["tower_id"].tolist()
            if len(affected) > 0
            else [],
            "base_crowd": score["base_crowd"],
        }
        results.append(result)

    # Sort by severity (HIGH first), then by lead time
    severity_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    results.sort(key=lambda x: (severity_order.get(x["severity"], 3), x.get("lead_time_days") or 999))

    # Detect overlaps
    overlaps = detect_overlaps(results)

    # Print summary
    print("\n" + "=" * 70)
    print("SIGNAL VALIDATION RESULTS")
    print("=" * 70)
    high = sum(1 for r in results if r["severity"] == "HIGH")
    med = sum(1 for r in results if r["severity"] == "MEDIUM")
    low = sum(1 for r in results if r["severity"] == "LOW")
    print(f"Events scored: {len(results)} (HIGH: {high}, MEDIUM: {med}, LOW: {low})")
    print()

    for r in results:
        sev_marker = {"HIGH": "!!!", "MEDIUM": " ! ", "LOW": "   "}.get(
            r["severity"], "   "
        )
        print(
            f"  {sev_marker} [{r['severity']:6s}] {r['title'][:40]:<40s} "
            f"| Crowd: {r['est_crowd']:>7,} | Towers: {r['affected_towers']:>2} "
            f"| Load: {r['tower_load_ratio']:>5.2f} | Lead: {r.get('lead_time_days', '?'):>3}d"
        )

    if overlaps:
        print(f"\nOVERLAP WARNINGS ({len(overlaps)}):")
        for ow in overlaps:
            print(f"  {ow['warning']}")

    # Write to Excel
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Clean up results for spreadsheet (remove internal fields)
    export_results = []
    for r in results:
        export_results.append(
            {
                "Event": r["title"],
                "Category": r["category"],
                "Metro": r["metro"],
                "Date": r["start"],
                "Venue Capacity": r["venue_capacity"] or "N/A (estimated)",
                "Est. Crowd": r["est_crowd"],
                "Affected Towers": r["affected_towers"],
                "Tower Load Ratio": r["tower_load_ratio"],
                "Available Capacity": r["available_capacity"],
                "Severity": r["severity"],
                "Confidence": r["confidence"],
                "Lead Time (days)": r.get("lead_time_days", ""),
            }
        )

    df = pd.DataFrame(export_results)

    with pd.ExcelWriter(str(output_path), engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Events", index=False)

        if overlaps:
            overlap_df = pd.DataFrame(
                [
                    {
                        "Date": o["date"],
                        "Tower": o["tower_id"],
                        "Events": ", ".join(o["events"]),
                        "Combined Crowd": o["combined_crowd"],
                    }
                    for o in overlaps
                ]
            )
            overlap_df.to_excel(writer, sheet_name="Overlaps", index=False)

    print(f"\nSpreadsheet written to: {output_path}")
    print("\nNEXT STEPS:")
    print("  1. Share this spreadsheet with the telecom customer")
    print("  2. Ask: Do these events match your known problem areas?")
    print("  3. Ask: Are there events you know caused tower overload that are MISSING?")
    print("  4. If coverage is good (>80% of known problems captured): GO for full build")
    print("  5. If coverage is poor: evaluate additional data sources before building")


if __name__ == "__main__":
    main()
