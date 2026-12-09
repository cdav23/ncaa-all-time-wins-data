# ncaa-all-time-wins-data

Nightly feed for the GDN app **NCAA All-Time Wins**: the winningest programs in NCAA Division I men's and women's basketball.

- `model/baseline.json` - official NCAA all-time wins and losses through the season in `through` (NCAA Division I Basketball Records books, which adjust for vacated and forfeited games), plus each school's ESPN id and display colors.
- `model/build.py` - adds this season's wins from ESPN results, ranks the schools, compares with the previous morning's ranks, and writes `feed/latest.json`. When a season ends it folds that season's final records into the baseline.
- `feed` branch - `latest.json`, the file the app reads.

Runs every morning at 4:00 AM Eastern (outside trigger), with a GitHub schedule as backup.
