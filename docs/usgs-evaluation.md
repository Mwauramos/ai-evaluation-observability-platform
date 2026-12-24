# USGS extraction evaluation

The pinned FDSN request spans 1 January 2024 through 1 January 2025, with minimum magnitude 6.3, ascending event time and a limit of 45. One event was excluded because its network, location source or magnitude source was outside the USGS `us` selection. The two original payload URLs, byte lengths and SHA-256 digests are in the [source lock](../benchmarks/usgs/sources.json). The 44 retained events are the verification sample.

The adapter reads the approved QuakeML bytes, resolves each event's preferred origin and magnitude identifiers, converts origin depth from metres to kilometres, and records the event-page link. The [reference builder](../evaluation/build_usgs.py) reads the independently serialized CSV representation of the same catalog, filters on `net`, `locationSource` and `magSource`, checks event ID uniqueness and emits the locked annotation records. Run `python -m evaluation.build_usgs --verify` after acquiring the pinned snapshots to compare the rebuilt reference files byte for byte.

| Field | CSV reference and comparison |
| --- | --- |
| `event_id` | Catalog event ID, exact match |
| `time_utc` | Catalog origin time, timezone-aware instant within 1 ms |
| `latitude`, `longitude` | Hypocentre coordinates, each within 0.0001 degrees |
| `depth_km` | Hypocentre depth, within 0.001 km |
| `magnitude` | Preferred magnitude, within 0.001 of the catalog value |
| `magnitude_type` | Catalog magnitude scale, case-insensitive match |
| `depth_unit`, `coordinate_unit` | Expected literal units `km` and `degree` |
| `source` | USGS event URL formed from the event ID, exact match |

Schema validity checks the ten expected keys, data types, coordinate and depth ranges, unit vocabulary and parseable time. Accuracy separately checks each reference field. Each real run matched 440/440 fields, including 176/176 numeric values, and produced 44/44 schema-valid records.

CSV and QuakeML originate from the same USGS catalog. This measures parser agreement on a bounded snapshot with no human-reviewed annotations. It does not establish physical measurement accuracy, performance on other catalogs or coverage of catalog revisions. Historical endpoints can return revised bytes. Source locks reject revisions instead of silently replacing the benchmark.

Data credit goes to the USGS Earthquake Hazards Program. The release includes source metadata and USGS-origin derived reference fields. [USGS FDSN catalog](https://earthquake.usgs.gov/fdsnws/event/1/) · [USGS copyright and credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)

