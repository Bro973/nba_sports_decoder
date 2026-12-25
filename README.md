# NBA Sports Decoder 2.0

## Chromebook setup

1. Open ChromeOS Settings > About ChromeOS > Developers > Linux development environment and turn Linux on.
2. Open the Linux Terminal.
3. Run:

```bash
mkdir -p ~/sports-decoder
cd ~/sports-decoder
```

4. Download and extract this ZIP into `~/sports-decoder`, or copy `app.py`, `sports_decoder.py`, and `requirements.txt` there.
5. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

6. Install packages:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

7. Start the dashboard:

```bash
streamlit run app.py
```

8. Open the local URL Streamlit prints, usually `http://localhost:8501`, in Chrome.

## API keys

- BALLDONTLIE: create an account and get a key at https://app.balldontlie.io/
- The Odds API (optional): get a key at https://the-odds-api.com/

Enter keys in the app sidebar. Do not paste keys into public code or share screenshots that reveal them.

API plans and endpoint access vary. The BALLDONTLIE free tier currently includes basic teams, players and games; player game stats, injuries, odds and props may require a paid tier. The Odds API's free access includes current featured markets; additional player props and historical odds may require a paid plan.

## Historical CSV format

Required columns: `player`, `date`.
Recommended stat columns: `minutes`, `points`, `rebounds`, `assists`, `threes`, `steals`, `blocks`, `turnovers`.

Example:

```csv
player,date,minutes,points,rebounds,assists,threes
Stephen Curry,2026-12-20,34,28,4,6,5
Stephen Curry,2026-12-18,32,22,3,8,4
```

Upload the CSV in the sidebar, then use Player Props.

## Important notes

- This first version is a working foundation, not a fully validated betting model.
- Historical hit rates are descriptive and are not calibrated probabilities.
- API fields and plan permissions can change. If an endpoint returns 401/403, verify your key and subscription.
- The local tracker is session-based. Download the CSV before closing the app.
- Back up your existing `sports_decoder.py` before replacing it. The included file retains the original `analyze_player(name, sport, stat_name, games, betting_line)` function interface.
