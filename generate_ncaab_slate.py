#!/usr/bin/env python3
"""
Auto-generate multi-day NCAAB slate entries for College-Basketball-Scout/today_slate.json
across a rolling window (default: 7 days starting today in America/Chicago).
"""

import argparse
import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

ESPN_SCOREBOARD_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/scoreboard"
)
HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

CONFERENCE_MAP = {
    "acc": "ACC",
    "atlantic coast": "ACC",
    "big ten": "Big Ten",
    "big 10": "Big Ten",
    "american": "American",
    "aac": "American",
    "big 12": "Big 12",
    "big east": "Big East",
    "big west": "Big West",
    "caa": "Coastal (CAA)",
    "coastal": "Coastal (CAA)",
    "conference usa": "Conference USA",
    "cusa": "Conference USA",
    "meac": "MEAC",
    "maac": "Metro (MAAC)",
    "metro": "Metro (MAAC)",
    "mac": "Mid-American (MAC)",
    "mid-american": "Mid-American (MAC)",
    "mvc": "Missouri Valley (MVC)",
    "missouri valley": "Missouri Valley (MVC)",
    "mountain west": "Mountain West",
    "mwc": "Mountain West",
    "nec": "Northeast (NEC)",
    "northeast": "Northeast (NEC)",
    "pac-12": "Pac-12",
    "sec": "SEC",
    "swac": "SWAC",
    "southland": "Southland",
    "sun belt": "Sun Belt",
    "wcc": "West Coast (WCC)",
    "west coast": "West Coast (WCC)",
}


def normalize_conference(raw_name: str) -> str:
    if not raw_name:
        return "Big Ten"
    key = re.sub(r"\s+", " ", raw_name.strip().lower())
    if key in CONFERENCE_MAP:
        return CONFERENCE_MAP[key]
    for k, v in CONFERENCE_MAP.items():
        if k in key:
            return v
    return raw_name.strip()


def slug_abbr(text: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", (text or "").upper())
    return cleaned[:6] if cleaned else fallback


def parse_tipoff_cst(iso_date_str: str, tz_name: str = "America/Chicago") -> str:
    if not iso_date_str:
        return "TBD CST"
    try:
        dt = datetime.fromisoformat(iso_date_str.replace("Z", "+00:00"))
        cst_dt = dt.astimezone(ZoneInfo(tz_name))
        return cst_dt.strftime("%-I:%M %p CST") if hasattr(cst_dt, "strftime") else "TBD CST"
    except Exception:
        return "TBD CST"


def format_tipoff_cst(iso_date_str: str, tz_name: str = "America/Chicago") -> str:
    if not iso_date_str:
        return "TBD CST"
    try:
        dt = datetime.fromisoformat(iso_date_str.replace("Z", "+00:00"))
        cst_dt = dt.astimezone(ZoneInfo(tz_name))
        hour_12 = cst_dt.strftime("%I").lstrip("0") or "12"
        return f"{hour_12}:{cst_dt.strftime('%M %p')} CST"
    except Exception:
        return "TBD CST"


def fetch_day_scoreboard(yyyymmdd: str) -> dict:
    params = {"dates": yyyymmdd, "limit": 200}
    resp = requests.get(ESPN_SCOREBOARD_URL, params=params, headers=HTTP_HEADERS, timeout=20)
    resp.raise_for_status()
    return resp.json()


def build_default_markets(pts_line: float = 14.5) -> dict:
    line = round(max(6.5, pts_line), 1)
    return {
        "PTS": {
            "line": line,
            "odds": "-110",
            "side": "OVER",
            "best_book": "DK",
            "line_source": "AUTO_SEED",
            "best_over_line": line,
            "best_over_odds": "-110",
            "best_over_book": "DK",
            "best_under_line": line,
            "best_under_odds": "-110",
            "best_under_book": "HRB",
            "books": {
                "DK": {"over_line": line, "over_odds": -110, "under_line": line, "under_odds": -110},
                "HRB": {"over_line": line, "over_odds": -110, "under_line": line, "under_odds": -110},
            },
            "l5": round(line + 1.0, 1),
            "l10": round(line + 0.5, 1),
            "l20": round(line + 0.4, 1),
            "h2h": line,
            "szn": round(line + 0.6, 1),
            "venue_avg": round(line + 0.8, 1),
            "wo_star": round(line + 0.8, 1),
            "l10_logs": [14, 16, 12, 18, 15, 13, 17, 15, 14, 16],
            "l10_labels": ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G10"],
            "score_over": 68,
            "verdict_over": "LEAN",
            "score_under": 45,
            "verdict_under": "PASS",
            "best_side": "OVER",
            "score_33": 68,
            "verdict_33": "LEAN",
        }
    }


def generate_slate(days: int = 7, tz_name: str = "America/Chicago") -> dict:
    tz = ZoneInfo(tz_name)
    today_cst = datetime.now(tz).date()

    games_out = []
    players_out = []
    seen_games = set()
    seen_players = set()

    for offset in range(days):
        day_dt = today_cst + timedelta(days=offset)
        iso_date = day_dt.strftime("%Y-%m-%d")
        yyyymmdd = day_dt.strftime("%Y%m%d")
        date_label = day_dt.strftime("%a, %b %-d") if False else day_dt.strftime("%a, %b %d").replace(" 0", " ")

        try:
            payload = fetch_day_scoreboard(yyyymmdd)
        except Exception as exc:
            print(f"[WARN] Scoreboard fetch failed for {iso_date}: {exc}")
            continue

        for ev in payload.get("events", []):
            competitions = ev.get("competitions") or []
            if not competitions:
                continue
            comp = competitions[0]
            competitors = comp.get("competitors") or []
            home_c = next((c for c in competitors if c.get("homeAway") == "home"), None)
            away_c = next((c for c in competitors if c.get("homeAway") == "away"), None)
            if not home_c or not away_c:
                continue

            home_team = home_c.get("team") or {}
            away_team = away_c.get("team") or {}

            away_abbr = slug_abbr(away_team.get("abbreviation"), "AWY")
            home_abbr = slug_abbr(home_team.get("abbreviation"), "HME")
            game_id = f"{away_abbr}_{home_abbr}_{iso_date}"
            if game_id in seen_games:
                continue
            seen_games.add(game_id)

            conf_raw = (
                (comp.get("groups") or {}).get("name")
                or (home_team.get("conferenceId"))
                or ""
            )
            conference = normalize_conference(str(conf_raw))

            odds_list = comp.get("odds") or []
            odds_obj = odds_list[0] if odds_list else {}
            spread_txt = odds_obj.get("details") or "TBD"
            total_val = odds_obj.get("overUnder")
            if total_val is None:
                total_val = 144.5

            venue_name = ((comp.get("venue") or {}).get("fullName")) or "Campus Arena"
            status_desc = ((comp.get("status") or {}).get("type") or {}).get("description") or "Scheduled"

            away_rec = ((away_c.get("records") or [{}])[0]).get("summary") or ""
            home_rec = ((home_c.get("records") or [{}])[0]).get("summary") or ""

            games_out.append({
                "game_id": game_id,
                "date": iso_date,
                "date_label": date_label,
                "status": status_desc,
                "matchup": f"{away_abbr} @ {home_abbr}",
                "sport": "NCAAB",
                "conference": conference,
                "foul_limit": 5,
                "away": {
                    "abbr": away_abbr,
                    "name": away_team.get("displayName") or away_abbr,
                    "record": away_rec,
                    "pace": 69.5,
                    "ortg": 112.0,
                    "drtg": 104.0,
                    "rest_days": 1,
                    "b2b": False,
                },
                "home": {
                    "abbr": home_abbr,
                    "name": home_team.get("displayName") or home_abbr,
                    "record": home_rec,
                    "pace": 69.8,
                    "ortg": 113.0,
                    "drtg": 103.5,
                    "rest_days": 1,
                    "b2b": False,
                },
                "tipoff_cst": format_tipoff_cst(ev.get("date"), tz_name),
                "venue": venue_name,
                "spread": spread_txt,
                "total": total_val,
                "halftime": {
                    "is_live": False,
                    "is_halftime": False,
                    "away_1h": 34,
                    "home_1h": 35,
                },
            })

            # Extract top leader / starter entry if present on competitor
            for side_key, team_c, team_abbr, opp_abbr, venue_lbl in [
                ("home", home_c, home_abbr, away_abbr, "Home"),
                ("away", away_c, away_abbr, home_abbr, "Away"),
            ]:
                leaders = team_c.get("leaders") or []
                pts_leader_block = next((l for l in leaders if l.get("name") == "points"), None)
                top_list = (pts_leader_block or {}).get("leaders") or []
                if not top_list:
                    continue
                ath = (top_list[0].get("athlete") or {})
                p_name = ath.get("displayName") or ath.get("shortName")
                if not p_name:
                    continue
                p_id = re.sub(r"[^a-z0-9]+", "_", f"{p_name}_{team_abbr}_{iso_date}".lower()).strip("_")
                if p_id in seen_players:
                    continue
                seen_players.add(p_id)

                val_num = float(top_list[0].get("value") or 15.0)
                line_val = round(max(8.5, val_num - 0.5), 1)
                players_out.append({
                    "id": p_id,
                    "name": p_name,
                    "headshot_url": ((ath.get("headshot") or {}).get("href")) or "",
                    "team": team_abbr,
                    "opp": opp_abbr,
                    "sport": "NCAAB",
                    "conference": conference,
                    "game_id": game_id,
                    "date": iso_date,
                    "date_label": date_label,
                    "pos": ((ath.get("position") or {}).get("abbreviation")) or "G",
                    "venue": venue_lbl,
                    "step0_trigger": "0A Starter + Auto-Synced Slate",
                    "mpg": 31.5,
                    "pf": 2.0,
                    "usg": 25.0,
                    "opp_drtg": 103.5,
                    "opp_drtg_rank": 15,
                    "proj_pace": 69.8,
                    "rest_diff": "+0d (1d vs 1d)",
                    "injury_note": f"{conference} • {venue_name}",
                    "opp_pos_ranks": {"PTS": 15, "REB": 15, "AST": 15, "3PM": 15, "PR": 15, "PA": 15, "PRA": 15, "RA": 15},
                    "shot_zones": "Auto-Synced NCAAB Profile",
                    "opp_fta_allowed": 18.0,
                    "opp_tov_pg": 13.0,
                    "opportunity": {"reb_chances": 5.5, "pot_ast": 4.2},
                    "ref_crew": "NCAAB 5-Foul Standard",
                    "without_star_label": f"{venue_lbl} Split",
                    "markets": build_default_markets(line_val),
                    "halftime_1h": {
                        "MIN": 15,
                        "PF": 1,
                        "PTS": 7,
                        "REB": 2,
                        "AST": 2,
                        "3PM": 1,
                        "live_lines": {"PTS": line_val},
                    },
                })

    end_dt = today_cst + timedelta(days=max(0, days - 1))
    slate_title = f"{today_cst.strftime('%b %-d').replace(' 0', ' ')} – {end_dt.strftime('%b %-d, %Y').replace(' 0', ' ')} (Auto NCAAB Slate)"
    return {
        "slate_date": slate_title,
        "generated_at": datetime.now(tz).isoformat(),
        "rules_version": "4.0",
        "sport": "NCAAB",
        "foul_limit": 5,
        "live_games_active": False,
        "games": games_out,
        "players": players_out,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate rolling NCAAB today_slate.json")
    parser.add_argument("--days", type=int, default=7, help="Number of days starting today (default: 7)")
    parser.add_argument("--out", type=str, default="today_slate.json", help="Output JSON file path")
    args = parser.parse_args()

    slate = generate_slate(days=args.days)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(slate, f, indent=2)
    print(f"[INFO] Wrote {len(slate['games'])} NCAAB games and {len(slate['players'])} players to {args.out}")


if __name__ == "__main__":
    main()
