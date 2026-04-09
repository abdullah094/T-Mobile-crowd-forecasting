# CrowdCast: T-Mobile Crowd Forecasting Signal Validation

Phase 0 validation tool that checks whether [PredictHQ](https://www.predicthq.com/) event data correlates with known cell tower congestion areas. Scores upcoming events by crowd size, nearby tower capacity, and overlap risk, then outputs a spreadsheet for customer review.

The goal: determine if event data is a reliable signal for predicting tower overload **before** building the full forecasting system.

## Quick Start

```bash
# Clone the repo
git clone https://github.com/abdullah094/T-Mobile-crowd-forecasting.git
cd T-Mobile-crowd-forecasting

# Install dependencies
pip install -r scripts/requirements.txt

# Run with mock data (no API key needed)
python scripts/validate_signal.py --mock

# Run with live PredictHQ data
export PREDICTHQ_API_KEY="your-key-here"
python scripts/validate_signal.py
```

Output lands in `output/signal_validation.xlsx`.

## How It Works

1. **Load towers** from a CSV with tower ID, lat/lon, capacity, and metro area
2. **Fetch events** from PredictHQ (concerts, sports, festivals, conferences, etc.) within 50km of each metro, or use built-in mock data
3. **Match events to towers** within a 2km radius using haversine distance
4. **Score severity** for each event:
   - Estimates crowd size from venue capacity (or category median if unknown) with category-specific multipliers
   - Calculates tower load ratio: estimated crowd / available tower capacity (assuming 60% baseline utilization)
   - Assigns severity: **HIGH** (load ratio > 0.8 or crowd > 50k), **MEDIUM** (> 0.5 or crowd > 15k), **LOW** (everything else)
5. **Detect overlaps** where multiple events hit the same tower cluster on the same day
6. **Output** a sorted spreadsheet with an Events sheet and an Overlaps sheet

## Tower CSV Format

Provide your own tower data in CSV format. See `scripts/sample_towers.csv` for the schema:

| Column | Required | Description |
|--------|----------|-------------|
| `tower_id` | Yes | Unique tower identifier |
| `lat` | Yes | Latitude |
| `lon` | Yes | Longitude |
| `capacity` | No | Max concurrent connections (defaults to 2000) |
| `metro_area` | No | Metro grouping for event search regions |

## CLI Options

| Flag | Default | Description |
|------|---------|-------------|
| `--mock` | off | Use built-in mock events instead of calling PredictHQ |
| `--towers` | `scripts/sample_towers.csv` | Path to tower CSV file |
| `--output` | `output/signal_validation.xlsx` | Output spreadsheet path |

## Interpreting Results

The spreadsheet includes these columns per event:

- **Est. Crowd** -- estimated attendees based on venue capacity and event category
- **Affected Towers** -- number of towers within 2km of the event
- **Tower Load Ratio** -- crowd / available capacity (higher = worse). Above 0.8 means the event crowd alone could saturate remaining tower capacity
- **Severity** -- HIGH / MEDIUM / LOW
- **Confidence** -- "high" if venue capacity is known, "low" if estimated from category median

The Overlaps sheet flags days where multiple events affect the same towers simultaneously.

## Next Steps After Validation

1. Share the spreadsheet with the telecom customer
2. Ask: do these events match your known problem areas?
3. Ask: are there events that caused tower overload that are MISSING?
4. If coverage is good (>80% of known problems captured): proceed to full build
5. If coverage is poor: evaluate additional data sources before building

## Requirements

- Python 3.10+
- A PredictHQ API key for live data (or use `--mock` without one)
