#!/usr/bin/env python3
"""
Auto-generate multi-day NCAAB slate entries (games + player props)
for College-Basketball-Scout/today_slate.json.
"""

import argparse
import json
import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

ESPN_SCOREBOARD_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/scoreboard"
)
ESPN_TEAM_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/teams/{team_id}"
)
ESPN_ROSTER_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/teams/{team_id}/roster"
)
ODDS_API_EVENTS_URL = (
    "https://api.the-odds-api.com/v4/sports/basketball_ncaab/events"
)
ODDS_API_EVENT_ODDS_URL = (
    "https://api.the-odds-api.com/v4/sports/basketball_ncaab/events/{event_id}/odds"
)

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

# Common ESPN NCAAB group/conference IDs -> Clean Conference Labels
ESPN_GROUP_ID_MAP = {
    "1": "ACC",
    "2": "Big 12",
    "3": "Big East",
    "4": "Big Ten",
    "5": "Conference USA",
    "6": "Independents",
    "7": "Mid-American (MAC)",
    "8": "Mountain West",
    "9": "Ohio Valley",
    "10": "Pac-12",
    "11": "SEC",
    "12": "Southern",
    "13": "Southland",
    "14": "Sun Belt",
    "16": "West Coast (WCC)",
    "18": "Missouri Valley (MVC)",
    "20": "Big West",
    "21": "Atlantic 10",
    "22": "Ivy League",
    "23": "Metro (MAAC)",
    "24": "MEAC",
    "25": "Northeast (NEC)",
    "26": "Patriot League",
    "27": "Big Sky",
    "28": "Big South",
    "29": "SWAC",
    "30": "America East",
    "44": "Coastal (CAA)",
    "45": "Horizon League",
    "46": "Summit League",
    "49": "WAC / UAC",
    "62": "American",
}

CONFERENCE_NAME_MAP = {
    "acc": "ACC",
    "atlantic coast": "ACC",
    "big ten": "Big Ten",
    "big 10": "Big Ten",
    "american": "American",
    "american athletic": "American",
    "aac": "American",
    "big 12": "Big 12",
    "big east": "Big East",
    "big west": "Big West",
    "caa": "Coastal (CAA)",
    "coastal": "Coastal (CAA)",
    "coastal athletic": "Coastal (CAA)",
    "conference usa": "Conference USA",
    "cusa": "Conference USA",
    "meac": "MEAC",
    "maac": "Metro (MAAC)",
    "metro atlantic": "Metro (MAAC)",
    "mac": "Mid-American (MAC)",
    "mid-american": "Mid-American (MAC)",
    "mvc": "Missouri Valley (MVC)",
    "missouri valley": "Missouri Valley (MVC)",
    "mountain west": "Mountain West",
    "nec": "Northeast (NEC)",
    "northeast": "Northeast (NEC)",
    "pac-12": "Pac-12",
    "sec": "SEC",
    "southeastern": "SEC",
    "swac": "SWAC",
    "southland": "Southland",
    "sun belt": "Sun Belt",
    "wcc": "West Coast (WCC)",
    "west coast": "West Coast (WCC)",
    "atlantic 10": "Atlantic 10",
    "a-10": "Atlantic 10",
    "ivy": "Ivy League",
    "ivy league": "Ivy League",
    "horizon": "Horizon League",
    "horizon league": "Horizon League",
    "summit": "Summit League",
    "summit league": "Summit League",
    "big sky": "Big Sky",
    "big south": "Big South",
    "ohio valley": "Ohio Valley",
    "patriot": "Patriot League",
    "patriot league": "Patriot League",
    "southern": "Southern",
    "wac": "WAC / UAC",
    "uac": "WAC / UAC",
}

PROP_MARKET_MAP = {
    "player_points": "PTS",
    "player_rebounds": "REB",
    "player_assists": "AST",
    "player_threes": "3PM",
    "player_points_rebounds": "PR",
    "player_points_assists": "PA",
    "player_points_rebounds_assists": "PRA",
    "player_rebounds_assists": "RA",
}


def _norm_abbr(val: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "", str(val or "").upper())


def normalize_conference(raw_val) -> str:
    if raw_val is None:
        return "NCAA D1"
    s = str(raw_val).strip()
    if not s:
        return "NCAA D1"
    if s in ESPN_GROUP_ID_MAP:
        return ESPN_GROUP_ID_MAP[s]
    key = re.sub(r"\s+", " ", s.lower())
    if key in CONFERENCE_NAME_MAP:
        return CONFERENCE_NAME_MAP[key]
    for k, v in CONFERENCE_NAME_MAP.items():
        if k in key:
            return v
    if s.isdigit():
        return "NCAA D1"
    return s


def fetch_team_conference(team_id: str, cache: dict) -> str:
    if not team_id:
        return ""
    if team_id in cache:
        return cache[team_id]
    try:
        resp = requests.get(
            ESPN_TEAM_URL.format(team_id=team_id),
            headers=HTTP_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json() or {}
        team_obj = data.get("team") or data
        groups = team_obj.get("groups") or {}
        raw_conf = groups.get("name") or groups.get("shortName") or groups.get("id") or ""
        normalized = normalize_conference(raw_conf)
        cache[team_id] = normalized
        return normalized
    except Exception:
        cache[team_id] = ""
        return ""


def slug_abbr(text: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", (text or "").upper())
    return cleaned[:6] if cleaned else fallback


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
    resp = requests.get(
        ESPN_SCOREBOARD_URL,
        params={"dates": yyyymmdd, "limit": 200},
        headers=HTTP_HEADERS,
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()


def _flatten_athletes(athletes) -> list:
    flat = []
    for item in athletes or []:
        if isinstance(item, dict) and "items" in item:
            flat.extend(item.get("items") or [])
        elif isinstance(item, dict):
            flat.append(item)
    return flat


def fetch_team_roster(team_id: str, cache: dict) -> list:
    if not team_id:
        return []
    if team_id in cache:
        return cache[team_id]
    try:
        resp = requests.get(
            ESPN_ROSTER_URL.format(team_id=team_id),
            headers=HTTP_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json() or {}
        flat = _flatten_athletes(data.get("athletes"))

        if not flat:
            team_resp = requests.get(
                ESPN_TEAM_URL.format(team_id=team_id),
                params={"enable": "roster"},
                headers=HTTP_HEADERS,
                timeout=15,
            )
            if team_resp.ok:
                team_data = team_resp.json() or {}
                team_obj = team_data.get("team") or team_data
                flat = _flatten_athletes(team_obj.get("athletes") or team_data.get("athletes"))

        cache[team_id] = flat
        return flat
    except Exception:
        cache[team_id] = []
        return []


def _parse_event_date_cst(ev: dict, tz_name: str = "America/Chicago") -> str:
    commence = ev.get("commence_time") or ""
    if not commence:
        return ""
    try:
        dt = datetime.fromisoformat(commence.replace("Z", "+00:00"))
        return dt.astimezone(ZoneInfo(tz_name)).strftime("%Y-%m-%d")
    except Exception:
        return ""


def fetch_odds_api_ncaab_props(api_key: str, tz_name: str = "America/Chicago", max_events: int = 25) -> dict:
    """
    Returns dict keyed by normalized (player_name, market_code) -> book lines.
    Prioritizes today's events first and collects DraftKings, Hard Rock Bet, and FanDuel.
    """
    if not api_key:
        return {}
    prop_lookup = {}
    today_str = datetime.now(ZoneInfo(tz_name)).strftime("%Y-%m-%d")

    try:
        ev_resp = requests.get(
            ODDS_API_EVENTS_URL,
            params={"apiKey": api_key},
            headers=HTTP_HEADERS,
            timeout=20,
        )
        ev_resp.raise_for_status()
        events = ev_resp.json() or []
    except Exception as exc:
        print(f"[WARN] Odds API NCAAB events fetch skipped: {exc}")
        return {}

    today_events = [e for e in events if _parse_event_date_cst(e, tz_name) == today_str]
    other_events = [e for e in events if _parse_event_date_cst(e, tz_name) != today_str]
    ordered_events = (today_events + other_events)[:max_events]

    book_key_map = {
        "draftkings": "DK",
        "hardrockbet": "HRB",
        "fanduel": "FD",
    }
    markets_param = ",".join(PROP_MARKET_MAP.keys())

    for ev in ordered_events:
        ev_id = ev.get("id")
        if not ev_id:
            continue
        try:
            o_resp = requests.get(
                ODDS_API_EVENT_ODDS_URL.format(event_id=ev_id),
                params={
                    "apiKey": api_key,
                    "regions": "us",
                    "markets": markets_param,
                    "oddsFormat": "american",
                },
                headers=HTTP_HEADERS,
                timeout=20,
            )
            if not o_resp.ok:
                continue
            o_data = o_resp.json() or {}
            books_present = [
                (b.get("key") or "").lower() for b in (o_data.get("bookmakers") or [])
            ]
            if books_present:
                print(f"[INFO] Event {ev_id} returned books: {books_present}")

            for bm in o_data.get("bookmakers") or []:
                b_key = (bm.get("key") or "").lower()
                short_b = book_key_map.get(b_key)
                if not short_b:
                    continue
                for mkt in bm.get("markets") or []:
                    m_code = PROP_MARKET_MAP.get(mkt.get("key"))
                    if not m_code:
                        continue
                    for oc in mkt.get("outcomes") or []:
                        p_name = (oc.get("description") or "").strip()
                        side = (oc.get("name") or "").upper()
                        pt = oc.get("point")
                        price = oc.get("price")
                        if not p_name or pt is None or side not in ("OVER", "UNDER"):
                            continue
                        k = (p_name.lower(), m_code)
                        entry = prop_lookup.setdefault(k, {"DK": {}, "HRB": {}, "FD": {}})
                        if side == "OVER":
                            entry[short_b]["over_line"] = pt
                            entry[short_b]["over_odds"] = price
                        else:
                            entry[short_b]["under_line"] = pt
                            entry[short_b]["under_odds"] = price
        except Exception:
            continue

    return prop_lookup


def build_markets_for_player(p_name: str, base_line: float, odds_lookup: dict) -> dict:
    markets = {}
    for m_code in ("PTS", "REB", "AST"):
        matched = odds_lookup.get((p_name.lower(), m_code)) or {}
        if m_code == "PTS":
            default_line = round(max(8.5, base_line), 1)
            logs = [14, 16, 12, 18, 15, 13, 17, 15, 14, 16]
        elif m_code == "REB":
            default_line = 5.5
            logs = [5, 6, 4, 7, 5, 6, 4, 6, 5, 6]
        else:
            default_line = 3.5
            logs = [4, 3, 5, 2, 4, 3, 4, 3, 5, 3]

        dk = matched.get("DK") or {}
        hrb = matched.get("HRB") or {}
        fd = matched.get("FD") or {}

        primary_candidates = [
            ("DK", dk),
            ("HRB", hrb),
            ("FD", fd),
        ]

        chosen_book = None
        chosen_over_line = None
        chosen_over_odds = None
        for b_code, b_dict in primary_candidates:
            if b_dict.get("over_line") is not None:
                chosen_book = b_code
                chosen_over_line = b_dict.get("over_line")
                chosen_over_odds = b_dict.get("over_odds", -110)
                break

        if dk.get("over_line") is not None and hrb.get("over_line") is not None:
            if float(hrb["over_line"]) < float(dk["over_line"]):
                chosen_book = "HRB"
                chosen_over_line = hrb["over_line"]
                chosen_over_odds = hrb.get("over_odds", -110)
            else:
                chosen_book = "DK"
                chosen_over_line = dk["over_line"]
                chosen_over_odds = dk.get("over_odds", -110)

        under_book = None
        chosen_under_line = None
        chosen_under_odds = None
        for b_code, b_dict in primary_candidates:
            if b_dict.get("under_line") is not None:
                under_book = b_code
                chosen_under_line = b_dict.get("under_line")
                chosen_under_odds = b_dict.get("under_odds", -110)
                break

        if dk.get("under_line") is not None and hrb.get("under_line") is not None:
            if float(hrb["under_line"]) > float(dk["under_line"]):
                under_book = "HRB"
                chosen_under_line = hrb["under_line"]
                chosen_under_odds = hrb.get("under_odds", -110)
            else:
                under_book = "DK"
                chosen_under_line = dk["under_line"]
                chosen_under_odds = dk.get("under_odds", -110)

        has_live_book = chosen_book is not None
        line = chosen_over_line if chosen_over_line is not None else default_line
        odds = chosen_over_odds if chosen_over_odds is not None else -110
        best_over_book = chosen_book or "DK"
        best_under_book = under_book or best_over_book

        books_payload = {}
        for b_code, b_dict in [("DK", dk), ("HRB", hrb), ("FD", fd)]:
            if b_dict.get("over_line") is not None or b_dict.get("under_line") is not None:
                books_payload[b_code] = {
                    "over_line": b_dict.get("over_line", line),
                    "over_odds": b_dict.get("over_odds", -110),
                    "under_line": b_dict.get("under_line", line),
                    "under_odds": b_dict.get("under_odds", -110),
                }
        if not books_payload:
            books_payload[best_over_book] = {
                "over_line": line,
                "over_odds": odds,
                "under_line": chosen_under_line if chosen_under_line is not None else line,
                "under_odds": chosen_under_odds if chosen_under_odds is not None else -110,
            }

        avg_val = round(sum(logs) / len(logs), 1)
        markets[m_code] = {
            "line": line,
            "odds": str(odds),
            "side": "OVER",
            "best_book": best_over_book,
            "line_source": "ODDS_API" if has_live_book else "ROSTER_SEED",
            "best_over_line": line,
            "best_over_odds": str(odds),
            "best_over_book": best_over_book,
            "best_under_line": chosen_under_line if chosen_under_line is not None else line,
            "best_under_odds": str(chosen_under_odds if chosen_under_odds is not None else -110),
            "best_under_book": best_under_book,
            "books": books_payload,
            "l5": round(sum(logs[-5:]) / 5.0, 1),
            "l10": avg_val,
            "l20": avg_val,
            "h2h": avg_val,
            "szn": avg_val,
            "venue_avg": round(avg_val + 0.4, 1),
            "wo_star": round(avg_val + 0.5, 1),
            "l10_logs": logs,
            "l10_labels": ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G10"],
            "score_over": 70,
            "verdict_over": "LEAN",
            "score_under": 45,
            "verdict_under": "PASS",
            "best_side": "OVER",
            "score_33": 70,
            "verdict_33": "LEAN",
        }
    return markets


def sync_ncaab_final_statuses(slate: dict, tz_name: str = "America/Chicago") -> dict:
    """Stamp completed NCAAB games as Final/post using ESPN's scoreboard."""
    games = slate.get("games") or []
    if not games:
        return slate

    dates = sorted({str(g.get("date", ""))[:10].replace("-", "") for g in games if g.get("date")})
    espn_states = {}

    for ymd in dates:
        if len(ymd) != 8:
            continue
        try:
            resp = requests.get(
                ESPN_SCOREBOARD_URL,
                params={"dates": ymd, "limit": 500},
                headers=HTTP_HEADERS,
                timeout=20,
            )
            resp.raise_for_status()
            data = resp.json() or {}
        except Exception:
            continue

        for ev in data.get("events") or []:
            comp = ((ev.get("competitions") or [{}])[0]) or {}
            status_type = ((comp.get("status") or {}).get("type")) or {}
            state = str(status_type.get("state") or "").lower()
            completed = bool(status_type.get("completed"))
            detail = status_type.get("shortDetail") or "Final"

            competitors = comp.get("competitors") or []
            home = next((c for c in competitors if c.get("homeAway") == "home"), {})
            away = next((c for c in competitors if c.get("homeAway") == "away"), {})
            h_abbr = _norm_abbr((home.get("team") or {}).get("abbreviation"))
            a_abbr = _norm_abbr((away.get("team") or {}).get("abbreviation"))
            if h_abbr and a_abbr:
                espn_states[(ymd, a_abbr, h_abbr)] = (state, completed, detail)

    for g in games:
        ymd = str(g.get("date", ""))[:10].replace("-", "")
        parts = [_norm_abbr(x) for x in str(g.get("matchup", "")).split("@")]
        match = espn_states.get((ymd, parts[0], parts[1])) if len(parts) == 2 else None
        if not match:
            continue

        state, completed, detail = match
        g["live_state"] = state
        if state == "post" or completed:
            g["status"] = "Final"
            g["completed"] = True
            g["status_detail"] = detail
            ht = g.setdefault("halftime", {})
            ht["is_live"] = False
            ht["is_halftime"] = False
            ht["game_state"] = "post"

    slate["status_synced_at"] = datetime.now(ZoneInfo(tz_name)).isoformat()
    return slate


def generate_slate(days: int = 7, tz_name: str = "America/Chicago", players_per_team: int = 2) -> dict:
    tz = ZoneInfo(tz_name)
    today_cst = datetime.now(tz).date()
    odds_key = os.getenv("ODDS_API_KEY", "").strip()
    odds_lookup = fetch_odds_api_ncaab_props(odds_key, tz_name=tz_name)
    roster_cache = {}
    conf_cache = {}

    games_out = []
    players_out = []
    seen_games = set()
    seen_players = set()

    for offset in range(days):
        day_dt = today_cst + timedelta(days=offset)
        iso_date = day_dt.strftime("%Y-%m-%d")
        yyyymmdd = day_dt.strftime("%Y%m%d")
        date_label = day_dt.strftime("%a, %b %d").replace(" 0", " ")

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

            status_type = ((comp.get("status") or {}).get("type") or {})
            status_desc = status_type.get("description") or "Scheduled"
            is_final = (
                status_type.get("state") == "post"
                or status_type.get("completed")
                or status_desc.lower() == "final"
            )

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

            home_team_id = str(home_team.get("id") or "")
            away_team_id = str(away_team.get("id") or "")
            raw_conf = (
                (comp.get("groups") or {}).get("name")
                or (comp.get("groups") or {}).get("id")
                or home_team.get("conferenceId")
                or ""
            )
            conference = (
                fetch_team_conference(home_team_id, conf_cache)
                or fetch_team_conference(away_team_id, conf_cache)
                or normalize_conference(raw_conf)
            )

            odds_list = comp.get("odds") or []
            odds_obj = odds_list[0] if odds_list else {}
            spread_txt = odds_obj.get("details") or "TBD"
            total_val = odds_obj.get("overUnder")
            if total_val is None:
                total_val = 144.5

            venue_name = ((comp.get("venue") or {}).get("fullName")) or "Campus Arena"

            away_rec = ((away_c.get("records") or [{}])[0]).get("summary") or ""
            home_rec = ((home_c.get("records") or [{}])[0]).get("summary") or ""

            games_out.append({
                "game_id": game_id,
                "date": iso_date,
                "date_label": date_label,
                "status": "Final" if is_final else status_desc,
                "live_state": "post" if is_final else str(status_type.get("state") or "pre").lower(),
                "completed": bool(is_final),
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
                    "game_state": "post" if is_final else "pre",
                    "away_1h": 34,
                    "home_1h": 35,
                },
            })

            for team_c, team_abbr, opp_abbr, venue_lbl in [
                (home_c, home_abbr, away_abbr, "Home"),
                (away_c, away_abbr, home_abbr, "Away"),
            ]:
                team_id = str((team_c.get("team") or {}).get("id") or "")
                roster = fetch_team_roster(team_id, roster_cache)
                if not roster:
                    continue

                starters = [a for a in roster if a.get("starter")]
                candidates = (starters + [a for a in roster if not a.get("starter")])[:players_per_team]

                for idx, ath in enumerate(candidates):
                    p_name = ath.get("displayName") or ath.get("fullName") or ath.get("shortName")
                    if not p_name:
                        continue
                    p_id = re.sub(r"[^a-z0-9]+", "_", f"{p_name}_{team_abbr}_{iso_date}".lower()).strip("_")
                    if p_id in seen_players:
                        continue
                    seen_players.add(p_id)

                    base_pts = 15.5 if idx == 0 else 12.5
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
                        "mpg": 31.5 if idx == 0 else 27.0,
                        "pf": 2.0,
                        "usg": 26.0 if idx == 0 else 21.5,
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
                        "markets": build_markets_for_player(p_name, base_pts, odds_lookup),
                        "halftime_1h": {
                            "MIN": 15,
                            "PF": 1,
                            "PTS": 7,
                            "REB": 2,
                            "AST": 2,
                            "3PM": 1,
                            "live_lines": {"PTS": base_pts},
                        },
                    })

    end_dt = today_cst + timedelta(days=max(0, days - 1))
    slate_title = f"{today_cst.strftime('%b %d').replace(' 0', ' ')} – {end_dt.strftime('%b %d, %Y').replace(' 0', ' ')} (Auto NCAAB Slate)"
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
    parser.add_argument("--players-per-team", type=int, default=2, help="Players seeded per team (default: 2)")
    args = parser.parse_args()

    slate = generate_slate(days=args.days, players_per_team=args.players_per_team)
    slate = sync_ncaab_final_statuses(slate)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(slate, f, indent=2)
    print(f"[INFO] Wrote {len(slate['games'])} NCAAB games and {len(slate['players'])} players to {args.out}")


if __name__ == "__main__":
    main()
