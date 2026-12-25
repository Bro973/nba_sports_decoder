import os
from datetime import date
from typing import Any

import pandas as pd
import requests
import streamlit as st

from sports_decoder import analyze_player, analyze_prop, american_to_decimal, parlay_probability

st.set_page_config(page_title="NBA Sports Decoder", page_icon="🏀", layout="wide")

BDL_BASE = "https://api.balldontlie.io"
ODDS_BASE = "https://api.the-odds-api.com/v4"

st.title("🏀 NBA Sports Decoder")
st.caption("Player props • game odds • live scores • historical trends • parlay research")

with st.sidebar:
    st.header("Data connections")
    bdl_key = st.text_input(
        "BALLDONTLIE API key",
        value=st.secrets.get("BALLDONTLIE_API_KEY", os.getenv("BALLDONTLIE_API_KEY", "")),
        type="password",
        help="Used for NBA games, player stats, live box scores and supported odds endpoints.",
    )
    odds_key = st.text_input(
        "The Odds API key (optional)",
        value=st.secrets.get("THE_ODDS_API_KEY", os.getenv("THE_ODDS_API_KEY", "")),
        type="password",
        help="Optional backup/current odds source. Player-prop market access depends on your plan.",
    )
    st.divider()
    st.subheader("Historical data")
    uploaded = st.file_uploader("Upload player game-log CSV", type=["csv"])
    st.caption("CSV columns: player, date, minutes, points, rebounds, assists, threes. Other stat columns are optional.")

def bdl_get(path: str, params: Any = None):
    if not bdl_key:
        raise RuntimeError("Enter your BALLDONTLIE API key in the sidebar.")
    response = requests.get(
        f"{BDL_BASE}{path}",
        headers={"Authorization": bdl_key},
        params=params,
        timeout=25,
    )
    if response.status_code in (401, 403):
        raise RuntimeError(
            "The API rejected this endpoint. Check your key and account plan; some player-stat, injury and odds endpoints require a paid tier."
        )
    response.raise_for_status()
    return response.json()

@st.cache_data(ttl=60, show_spinner=False)
def fetch_live_box_scores(_key: str):
    response = requests.get(
        f"{BDL_BASE}/v1/box_scores/live",
        headers={"Authorization": _key},
        timeout=25,
    )
    response.raise_for_status()
    return response.json()

@st.cache_data(ttl=300, show_spinner=False)
def fetch_games(_key: str, game_date: str):
    response = requests.get(
        f"{BDL_BASE}/v1/games",
        headers={"Authorization": _key},
        params=[("dates[]", game_date), ("per_page", 100)],
        timeout=25,
    )
    response.raise_for_status()
    return response.json()

@st.cache_data(ttl=900, show_spinner=False)
def fetch_player_search(_key: str, name: str):
    response = requests.get(
        f"{BDL_BASE}/v1/players",
        headers={"Authorization": _key},
        params={"search": name, "per_page": 25},
        timeout=25,
    )
    response.raise_for_status()
    return response.json()

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_player_stats(_key: str, player_id: int, season_year: int):
    response = requests.get(
        f"{BDL_BASE}/v1/stats",
        headers={"Authorization": _key},
        params=[("player_ids[]", player_id), ("seasons[]", season_year), ("per_page", 100)],
        timeout=25,
    )
    response.raise_for_status()
    return response.json()

def records_to_frame(records):
    rows = []
    for item in records or []:
        player = item.get("player") or {}
        game = item.get("game") or {}
        rows.append({
            "player": player.get("full_name") or player.get("first_name", "") + " " + player.get("last_name", ""),
            "date": (game.get("date") or "")[:10],
            "minutes": item.get("min"),
            "points": item.get("pts"),
            "rebounds": item.get("reb"),
            "assists": item.get("ast"),
            "threes": item.get("fg3m"),
            "steals": item.get("stl"),
            "blocks": item.get("blk"),
            "turnovers": item.get("turnover") if "turnover" in item else item.get("tov"),
        })
    frame = pd.DataFrame(rows)
    if not frame.empty:
        for col in ["minutes", "points", "rebounds", "assists", "threes", "steals", "blocks", "turnovers"]:
            if col in frame:
                frame[col] = pd.to_numeric(frame[col], errors="coerce")
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
        frame = frame.sort_values("date", ascending=False)
    return frame

def normalize_csv(df):
    df = df.copy()
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    aliases = {"pts":"points", "reb":"rebounds", "ast":"assists", "fg3m":"threes", "min":"minutes", "player_name":"player"}
    df = df.rename(columns={k:v for k,v in aliases.items() if k in df.columns and v not in df.columns})
    needed = ["player", "date"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise ValueError("CSV is missing required columns: " + ", ".join(missing))
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in ["minutes", "points", "rebounds", "assists", "threes", "steals", "blocks", "turnovers"]:
        if col not in df:
            df[col] = 0
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.dropna(subset=["date"])

if uploaded is not None:
    try:
        historical_df = normalize_csv(pd.read_csv(uploaded))
        st.sidebar.success(f"Loaded {len(historical_df)} historical rows.")
    except Exception as exc:
        historical_df = pd.DataFrame()
        st.sidebar.error(str(exc))
else:
    historical_df = pd.DataFrame()

tabs = st.tabs(["Dashboard", "Player Props", "Odds & Games", "Parlay Lab", "Bet Tracker"])

with tabs[0]:
    st.subheader("Today's NBA overview")
    c1, c2, c3 = st.columns(3)
    c1.metric("Historical rows loaded", f"{len(historical_df):,}")
    c2.metric("Data source", "CSV + API" if bdl_key and not historical_df.empty else ("API" if bdl_key else "CSV / demo"))
    c3.metric("Analysis mode", "Research only")
    if bdl_key:
        if st.button("Refresh live box scores"):
            try:
                live = fetch_live_box_scores(bdl_key).get("data", [])
                st.session_state["live_box_scores"] = live
            except Exception as exc:
                st.error(f"Live data unavailable: {exc}")
        live = st.session_state.get("live_box_scores", [])
        if live:
            st.write("Live box-score feed")
            st.json(live[:3])
        else:
            st.info("Press **Refresh live box scores** to check for games in progress.")
    else:
        st.info("Add an API key in the sidebar to connect live NBA data. Historical CSV analysis works without an API key.")
    if not historical_df.empty:
        st.write("Uploaded historical data preview")
        st.dataframe(historical_df.head(20), use_container_width=True)

with tabs[1]:
    st.subheader("Player prop analyzer")
    left, right = st.columns([1, 1])
    with left:
        player_name = st.text_input("Player name", placeholder="e.g. Stephen Curry")
        stat_label = st.selectbox("Prop market", ["Points", "Rebounds", "Assists", "PRA", "3-pointers", "Steals", "Blocks"])
        line = st.number_input("Sportsbook line", min_value=0.0, value=25.5, step=0.5)
        side = st.selectbox("Side to evaluate", ["Over", "Under"])
        season_year = st.number_input("Season start year", min_value=2015, max_value=date.today().year, value=date.today().year if date.today().month >= 7 else date.today().year - 1)
    stat_columns = {
        "Points": ["points"],
        "Rebounds": ["rebounds"],
        "Assists": ["assists"],
        "PRA": ["points", "rebounds", "assists"],
        "3-pointers": ["threes"],
        "Steals": ["steals"],
        "Blocks": ["blocks"],
    }
    stat_cols = stat_columns[stat_label]
    player_df = pd.DataFrame()
    source_label = ""
    if not historical_df.empty and player_name:
        player_df = historical_df[historical_df["player"].astype(str).str.contains(player_name, case=False, na=False)].copy()
        if not player_df.empty:
            source_label = "Uploaded CSV"
    if player_name and bdl_key and st.button("Find player & load API game logs"):
        try:
            found = fetch_player_search(bdl_key, player_name).get("data", [])
            if not found:
                st.warning("No player matched that search.")
            else:
                selected = st.selectbox(
                    "Select matching player",
                    found,
                    format_func=lambda p: f"{p.get('full_name', p.get('first_name','') + ' ' + p.get('last_name',''))} (ID {p.get('id')})",
                    key="api_player_choice",
                )
                stats_data = fetch_player_stats(bdl_key, int(selected["id"]), int(season_year))
                api_df = records_to_frame(stats_data.get("data", []))
                if not api_df.empty:
                    player_df = api_df
                    source_label = "BALLDONTLIE API"
                    st.session_state["loaded_player_df"] = api_df
                    st.session_state["loaded_player_name"] = selected.get("full_name", player_name)
                    st.success(f"Loaded {len(api_df)} game records.")
        except Exception as exc:
            st.error(f"Could not load player stats: {exc}")
    if player_name and "loaded_player_df" in st.session_state and st.session_state.get("loaded_player_name","").lower().find(player_name.lower()) >= 0:
        player_df = st.session_state["loaded_player_df"]
        source_label = "BALLDONTLIE API"
    if not player_df.empty:
        for col in stat_cols:
            if col not in player_df:
                player_df[col] = 0
        player_df["prop_value"] = player_df[stat_cols].fillna(0).sum(axis=1)
        values = player_df["prop_value"].dropna().astype(float).tolist()
        if values:
            result = analyze_prop(values, float(line))
            st.caption(f"Data source: {source_label} • {len(values)} games")
            a,b,c,d = st.columns(4)
            a.metric("Average", f"{result['average']:.1f}")
            b.metric("Last 5 avg", f"{result['last5_average']:.1f}")
            c.metric("Last 10 avg", f"{result['last10_average']:.1f}")
            d.metric("Hit rate", f"{result['over_rate'] if side == 'Over' else result['under_rate']:.0f}%")
            st.write(f"**AI-style statistical lean:** {side if result['over_rate'] > 50 else ('Under' if result['under_rate'] > 50 else 'No clear lean')} (historical hit rate only)")
            st.progress(min(100, int(result["over_rate"] if side == "Over" else result["under_rate"])) / 100)
            st.dataframe(player_df[["date"] + stat_cols + ["prop_value"]].head(20), use_container_width=True)
            st.warning("This is a descriptive historical hit rate, not a calibrated win probability. Check minutes, injuries, matchup and current odds before making any decision.")
        else:
            st.info("No usable game values found.")
    elif player_name:
        st.info("Upload a historical game-log CSV or connect an API and load the player logs to run the analysis.")
    else:
        st.info("Enter a player name and a prop line to begin.")

with tabs[2]:
    st.subheader("NBA games and sportsbook odds")
    game_day = st.date_input("Game date", value=date.today())
    if bdl_key and st.button("Load games for selected date"):
        try:
            games = fetch_games(bdl_key, game_day.isoformat()).get("data", [])
            st.session_state["games_for_day"] = games
        except Exception as exc:
            st.error(f"Could not load games: {exc}")
    games = st.session_state.get("games_for_day", [])
    if games:
        game_rows = []
        for g in games:
            home = g.get("home_team") or {}
            away = g.get("visitor_team") or {}
            game_rows.append({
                "Matchup": f"{away.get('full_name','Away')} @ {home.get('full_name','Home')}",
                "Status": g.get("status", ""),
                "Game ID": g.get("id"),
            })
        st.dataframe(pd.DataFrame(game_rows), use_container_width=True)
        game_ids = [g.get("id") for g in games if g.get("id")]
        if game_ids and st.button("Load available odds for these games"):
            try:
                odds = bdl_get("/v2/odds", params=[("game_ids[]", gid) for gid in game_ids[:10]] + [("per_page", 100)])
                st.session_state["game_odds"] = odds.get("data", [])
            except Exception as exc:
                st.error(f"Odds endpoint unavailable: {exc}")
        if st.session_state.get("game_odds"):
            st.dataframe(pd.json_normalize(st.session_state["game_odds"]), use_container_width=True)
    else:
        st.info("Connect BALLDONTLIE and load games. Odds coverage depends on the API plan and sportsbook availability.")
    if odds_key and st.button("Check The Odds API current NBA events"):
        try:
            r = requests.get(
                f"{ODDS_BASE}/sports/basketball_nba/odds",
                params={"apiKey": odds_key, "regions": "us", "markets": "h2h,spreads,totals", "oddsFormat": "american"},
                timeout=25,
            )
            r.raise_for_status()
            st.session_state["external_odds"] = r.json()
            st.caption(f"Remaining requests: {r.headers.get('x-requests-remaining', 'not reported')}")
        except Exception as exc:
            st.error(f"The Odds API request failed: {exc}")
    if st.session_state.get("external_odds"):
        st.dataframe(pd.json_normalize(st.session_state["external_odds"]), use_container_width=True)

with tabs[3]:
    st.subheader("2–3 leg parlay probability calculator")
    st.caption("Enter your own estimated probabilities. The calculator assumes independent legs, which can overstate probability when legs are correlated.")
    leg_count = st.number_input("Number of legs", min_value=2, max_value=3, value=2, step=1)
    probabilities = []
    for i in range(int(leg_count)):
        probabilities.append(st.number_input(f"Leg {i+1} estimated win probability (%)", min_value=1.0, max_value=99.0, value=55.0, step=1.0, key=f"legprob{i}") / 100)
    if st.button("Calculate parlay estimate"):
        combined = parlay_probability(probabilities)
        st.metric("Estimated combined probability (independence assumption)", f"{combined*100:.1f}%")
        st.warning("This is a math estimate, not a prediction. Same-game legs may be correlated; use joint probabilities or avoid multiplying independent estimates.")

with tabs[4]:
    st.subheader("Betting tracker")
    st.caption("Local session tracker for learning. Export it before closing the session.")
    if "bets" not in st.session_state:
        st.session_state["bets"] = []
    with st.form("bet_entry"):
        col1, col2, col3 = st.columns(3)
        bet_name = col1.text_input("Player / selection")
        bet_market = col2.text_input("Market", placeholder="e.g. Points over 24.5")
        bet_result = col3.selectbox("Result", ["Pending", "Win", "Loss", "Push"])
        submitted = st.form_submit_button("Add to tracker")
        if submitted and bet_name.strip():
            st.session_state["bets"].append({"Selection": bet_name, "Market": bet_market, "Result": bet_result})
    if st.session_state["bets"]:
        tracker_df = pd.DataFrame(st.session_state["bets"])
        st.dataframe(tracker_df, use_container_width=True)
        st.download_button("Download tracker CSV", tracker_df.to_csv(index=False), "nba_betting_tracker.csv", "text/csv")
    else:
        st.info("No selections tracked yet.")

st.divider()
st.caption("For research and education only. No bet is guaranteed. Verify injuries, starting lineups, minutes, sportsbook rules and odds before acting.")
