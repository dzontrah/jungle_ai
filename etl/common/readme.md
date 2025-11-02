# Weather Data Pipeline

ETL pipeline for Open-Meteo API weather data ingestion and transformation.

---

## Setup and Running

### Installation

```bash
pip install pandas requests pyarrow
```

### Usage

```bash
# Run complete pipeline
python bin/cli.py pipeline

# Or run individual stages
python bin/cli.py parametrize
python bin/cli.py scrape
python bin/cli.py transform
```

### Running Tests

```bash
python tests/run_tests.py
```

All 26 unit tests covering parametrization, scraping, and transformation logic.

---

## Project Structure

```
├── bin/cli.py                     # CLI entry point
├── config/workload.json           # Pipeline configuration
├── output/tasks.json              # Generated task list
├── src/
│   ├── parametrize.py            # Stage 1: Task generation
│   ├── scraper/openmeteo.py      # Stage 2: API fetching
│   └── transform/openmeteo.py    # Stage 3: Data transformation
├── tests/                         # Unit tests (26 tests)
└── data/
    ├── raw/                       # LONG format (daily)
    └── structured/                # WIDE format (monthly)
```

---

## Design Decisions & Assumptions

### Key Design Decisions

**1. Refactored folder structure**
- Separated `bin/`, `config/`, `output/` directories for better organization
- Original task had flat structure, but this improves maintainability

**2. LONG format for raw data**
- Easier to append new data incrementally
- More flexible for adding new sensors without schema changes
- Trade-off: Requires transformation step

**3. WIDE format for structured data**
- Optimized for analytics and time-series queries
- Better performance for downstream consumers
- Trade-off: Less flexible for schema evolution

**4. Merge strategy: new data overrides old**
- Implementation: `keep='last'` when dropping duplicates
- Assumption: Newer measurements are more accurate (e.g., corrected values)
- Maintains single source of truth for each timestamp

**5. Monthly aggregation for structured files**
- Balances file size and query performance
- Reduces number of files for easier management
- Alternative considered: daily files (rejected due to file proliferation)

**6. Error handling: log and continue**
- One failed task doesn't stop the entire pipeline
- Critical for production resilience with partial failures
- All errors are logged for debugging

**7. UTC timezone enforcement**
- All timestamps stored in UTC for consistency
- Avoids timezone confusion and DST issues
- Standard practice for distributed data systems


## Implementation Notes

### ISO 8601 Duration Parsing
Custom implementation using regex to parse `+P1DT00H00M00S` format. Standard library doesn't support ISO 8601 durations directly.

### Path Template Processing
Supports both custom placeholders (`{location_name}`) and Python strftime patterns (`%Y%m%d`). Processed in order: custom first, then strftime.

### Duplicate Handling
Duplicates identified by `(timestamp, location)` composite key. During merge, latest data wins using pandas `drop_duplicates(keep='last')`.

### Error Recovery
Each task in scrape/transform stages wrapped in try-except. Failures logged but don't stop pipeline execution. Final summary reports success/failure counts.

---

## Configuration

Edit `config/workload.json` to modify:
- Date range and increment
- Locations and sensors
- Output paths

Example time increments:
- `+P1DT00H00M00S` = 1 day
- `+P7DT00H00M00S` = 1 week
- `+P0DT01H00M00S` = 1 hour

Available sensors: https://open-meteo.com/en/docs/historical-weather-api

---

## API Details

**Endpoint:** `https://archive-api.open-meteo.com/v1/archive`  
**Authentication:** None (free tier)  
**Rate Limits:** Reasonable for development/testing  

**Coordinates used:**
- Amsterdam: 52.37°N, 4.89°E
- London: 51.51°N, -0.13°W

---

## Testing Strategy

Tests organized by module:
- `test_parametrize.py`: ISO 8601 parsing, date range generation, task creation
- `test_scraper.py`: API conversion, path processing, file saving
- `test_transform.py`: LONG↔WIDE conversion, merging logic, data quality

All tests use temporary directories and mock data to avoid external dependencies.