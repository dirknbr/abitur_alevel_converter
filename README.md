# German Abitur ↔ UK A-Level Percentile Converter

Bidirectional equipercentile converter between German Abitur marks (`1.0`–`4.0`, national and all 16 Bundesländer) and UK A-level grades (best-3 UCAS Tariff combinations `A*A*A*`–`EEE` and single-subject entries). This is based on public data.

**Note this is not an official source and any UK university can use its own conversion**

## Contents

- `converter.py` — Zero-dependency Python 3 library and CLI.
- `data/kmk_2025_clean.json`, `data/dfe_gc_raw.json`, `data/dfe_entries_raw.json` — Raw/parsed source snapshots.

## Quick Start

### Python CLI
```bash
python3 converter.py --abitur 1.6
python3 converter.py --abitur 1.8 --region BY
python3 converter.py --alevels A*,A,B
python3 converter.py --alevels A,A,A --region TH --cohort all
python3 converter.py --single-alevel A*
```

### Example output 

```bash
python3 converter.py --abitur 1.3
{
  "input_abitur": "1.3",
  "region": "DE",
  "cohort": "passing",
  "uk_mode": "3alevel",
  "uk_year": "2024/25",
  "top_share_mid": 0.07919794703253909,
  "top_share_range": [
    0.06749430669202862,
    0.09090158737304956
  ],
  "percentile": 92.08020529674609,
  "equivalent_uk": "A*AA",
  "interpolated_ucas": 155.13728462443055,
  "overlapping_uk_range": [
    "A*A*A",
    "A*AA"
  ],
  "de_cohort_n": 266541,
  "uk_cohort_n": 252164
}
``` 
