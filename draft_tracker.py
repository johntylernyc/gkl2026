import json
import csv
import re
import os
import pandas as pd
from flask import Flask, render_template, jsonify, request

app = Flask(__name__, template_folder='templates', static_folder='static')

POSITIONS = {'C','1B','2B','3B','SS','LF','CF','RF','SP','RP','P','UTIL','DH'}
IDMAP_PATH = '/Users/johntyler/Downloads/SFBB Player ID Map - PLAYERIDMAP.csv'
KEEPERS_PATH = '/Users/johntyler/Downloads/GKL Keepers - 2026 GKL Keepers.csv'


def parse_keeper_string(s):
    """Parse keeper string like 'Zach Neto SS, LAA ($21)' into (name, price)."""
    m = re.search(r'\(\$(\d+)\)', s)
    price = int(m.group(1)) if m else 0
    rest = s[:m.start()].strip() if m else s.strip()
    parts = [p.strip() for p in rest.split(',')]
    first_part_tokens = parts[0].split()
    name_tokens = []
    found_pos = False
    for token in first_part_tokens:
        if token.upper() in POSITIONS and not found_pos:
            found_pos = True
        elif found_pos:
            pass
        else:
            name_tokens.append(token)
    return ' '.join(name_tokens) if name_tokens else parts[0], price


def load_id_map():
    """Load SFBB player ID map for keeper resolution."""
    return pd.read_csv(IDMAP_PATH, low_memory=False)


def resolve_keeper_fgid(name, idmap):
    """Resolve a keeper name to FanGraphs ID using the SFBB ID map."""
    clean = name.lower().strip()
    match = idmap[idmap['PLAYERNAME'].str.lower().str.strip() == clean]
    if match.empty:
        parts = clean.split()
        if len(parts) >= 2:
            match = idmap[
                (idmap['FIRSTNAME'].str.lower().str.strip() == parts[0]) &
                (idmap['LASTNAME'].str.lower().str.strip() == ' '.join(parts[1:]))
            ]
    if match.empty:
        # Fuzzy: try contains on last name
        parts = clean.split()
        if len(parts) >= 2:
            lastname = parts[-1]
            match = idmap[
                (idmap['LASTNAME'].str.lower().str.strip().str.startswith(lastname)) &
                (idmap['FIRSTNAME'].str.lower().str.strip() == parts[0])
            ]
    if not match.empty:
        return str(match.iloc[0]['IDFANGRAPHS'])
    return None


def load_league_info():
    with open('league_settings.json') as f:
        settings = json.load(f)
    with open('league_teams.json') as f:
        teams_raw = json.load(f)

    league_data = settings['fantasy_content']['league']
    s = league_data[1]['settings'][0]

    stat_categories = {'batting': [], 'pitching': []}
    for cat in s['stat_categories']['stats']:
        stat = cat['stat']
        entry = {
            'name': stat['display_name'],
            'sort_order': stat.get('sort_order', '1'),
            'position_type': stat.get('position_type', ''),
        }
        if stat.get('position_type') == 'B':
            stat_categories['batting'].append(entry)
        elif stat.get('position_type') == 'P':
            stat_categories['pitching'].append(entry)

    roster_positions = []
    for pos in s['roster_positions']:
        rp = pos['roster_position']
        roster_positions.append({'position': rp['position'], 'count': int(rp['count'])})

    teams = []
    teams_data = teams_raw['fantasy_content']['league'][1]['teams']
    for key, val in teams_data.items():
        if key == 'count':
            continue
        if not val.get('team'):
            continue
        t = val['team'][0]
        name = [x for x in t if isinstance(x, dict) and 'name' in x][0]['name']
        managers = [x for x in t if isinstance(x, dict) and 'managers' in x]
        mgr = managers[0]['managers'][0]['manager']['nickname'] if managers else 'unknown'
        teams.append({'name': name, 'manager': mgr})

    return {
        'league_name': league_data[0]['name'],
        'num_teams': int(league_data[0]['num_teams']),
        'stat_categories': stat_categories,
        'roster_positions': roster_positions,
        'teams': sorted(teams, key=lambda t: t['name']),
    }


def load_yearly_stats():
    """Load per-season raw stats."""
    batter_yearly = {}
    with open('all_batting_stats_2023_2025.csv') as f:
        for row in csv.DictReader(f):
            idfg = row.get('IDfg', '')
            if idfg not in batter_yearly:
                batter_yearly[idfg] = []
            batter_yearly[idfg].append({
                'season': row.get('Season', ''), 'Team': row.get('Team', ''),
                'Age': row.get('Age', ''),
                'G': row.get('G', ''), 'AB': row.get('AB', ''), 'PA': row.get('PA', ''),
                'H': row.get('H', ''), 'R': row.get('R', ''), 'HR': row.get('HR', ''),
                'RBI': row.get('RBI', ''), 'SB': row.get('SB', ''), '3B': row.get('3B', ''),
                '2B': row.get('2B', ''), 'BB': row.get('BB', ''), 'SO': row.get('SO', ''),
                'HBP': row.get('HBP', ''),
                'AVG': row.get('AVG', ''), 'OBP': row.get('OBP', ''), 'SLG': row.get('SLG', ''),
            })

    pitcher_yearly = {}
    with open('all_pitching_stats_2023_2025.csv') as f:
        for row in csv.DictReader(f):
            idfg = row.get('IDfg', '')
            if idfg not in pitcher_yearly:
                pitcher_yearly[idfg] = []
            pitcher_yearly[idfg].append({
                'season': row.get('Season', ''), 'Team': row.get('Team', ''),
                'Age': row.get('Age', ''),
                'G': row.get('G', ''), 'GS': row.get('GS', ''),
                'IP': row.get('IP', ''), 'W': row.get('W', ''), 'L': row.get('L', ''),
                'SV': row.get('SV', ''), 'HLD': row.get('HLD', ''),
                'K': row.get('SO', ''), 'BB': row.get('BB', ''),
                'H': row.get('H', ''), 'ER': row.get('ER', ''),
                'ERA': row.get('ERA', ''), 'WHIP': row.get('WHIP', ''),
                'K/BB': row.get('K/BB', ''),
            })

    return batter_yearly, pitcher_yearly


def load_players():
    batters = []
    with open('player_values_final.csv') as f:
        for row in csv.DictReader(f):
            row['player_type'] = 'batter'
            batters.append(row)
    pitchers = []
    with open('pitcher_values_final.csv') as f:
        for row in csv.DictReader(f):
            row['player_type'] = 'pitcher'
            pitchers.append(row)
    return batters + pitchers


def parse_keeper_positions(raw_string):
    """Extract positions from a keeper CSV string like 'Shohei Ohtani UTIL, LAD ($50)'."""
    m = re.search(r'\(\$\d+\)', raw_string)
    rest = raw_string[:m.start()].strip() if m else raw_string.strip()
    parts = [p.strip() for p in rest.split(',')]
    found = []
    for part in parts:
        for token in part.split():
            if token.upper() in POSITIONS:
                found.append(token.upper())
    return found


def load_keepers(idmap, player_db):
    """Load keepers, resolve to player_db IDs via SFBB ID map."""
    keepers = []
    with open(KEEPERS_PATH) as f:
        for row in csv.DictReader(f):
            team = row['Team'].strip()
            for col in ['Player 1', 'Player 2', 'Player 3']:
                val = row.get(col, '').strip()
                if not val:
                    continue
                name, price = parse_keeper_string(val)
                fgid = resolve_keeper_fgid(name, idmap)
                keeper_positions = parse_keeper_positions(val)

                # Find player in our database by FanGraphs ID
                player_id = None
                if fgid:
                    for pid, p in player_db.items():
                        if p['idfg'] == fgid:
                            player_id = pid
                            break

                keepers.append({
                    'team': team,
                    'player_name': name,
                    'price': price,
                    'fgid': fgid,
                    'player_id': player_id,
                    'positions': keeper_positions,
                })
    return keepers


def build_player_database():
    players = load_players()
    batter_yearly, pitcher_yearly = load_yearly_stats()
    player_db = {}

    batter_stat_keys = [
        'avg_ab', 'avg_r', 'avg_h', 'avg_3b', 'avg_hr', 'avg_rbi', 'avg_sb',
        'avg_avg', 'avg_obp', 'avg_slg', 'total_value', 'adjusted_total_value',
        'player_draft_value', 'overall_consistency', 'overall_consistency_cat',
        'SeasonsPlayed', 'LatestAge', 'eligible_positions',
    ]
    pitcher_stat_keys = [
        'avg_ip', 'avg_app', 'avg_w', 'avg_sv', 'avg_k', 'avg_hld', 'avg_qs',
        'avg_era', 'avg_whip', 'avg_k_bb',
        'total_value', 'adjusted_total_value',
        'player_draft_value', 'overall_consistency', 'overall_consistency_cat',
        'SeasonsPlayed', 'LatestAge', 'eligible_positions',
    ]

    float_keys = {'avg_avg', 'avg_obp', 'avg_slg', 'avg_era', 'avg_whip', 'avg_k_bb',
                  'overall_consistency', 'total_value', 'adjusted_total_value', 'player_draft_value'}

    for p in players:
        idfg = p.get('IDfg', '')
        name = p.get('Name', '')
        ptype = p['player_type']
        sk = batter_stat_keys if ptype == 'batter' else pitcher_stat_keys

        stats = {}
        for k in sk:
            val = p.get(k, '')
            try:
                val = float(val)
                if k not in float_keys and val == int(val):
                    val = int(val)
            except (ValueError, TypeError):
                pass
            stats[k] = val

        positions = [pos.strip() for pos in str(p.get('eligible_positions', '')).split(',') if pos.strip()]

        yearly = []
        if ptype == 'batter' and idfg in batter_yearly:
            yearly = sorted(batter_yearly[idfg], key=lambda x: x['season'])
        elif ptype == 'pitcher' and idfg in pitcher_yearly:
            yearly = sorted(pitcher_yearly[idfg], key=lambda x: x['season'])

        key = f"{name}_{idfg}"
        player_db[key] = {
            'id': key,
            'idfg': idfg,
            'name': name,
            'player_type': ptype,
            'positions': positions,
            'stats': stats,
            'yearly': yearly,
        }

    return player_db, batter_yearly, pitcher_yearly


def load_player_positions(idmap_df):
    """Load positions from batters/pitchers with IDs CSVs, keeper CSV, and SFBB ID map."""
    pos_map = {}
    # From batters/pitchers CSVs
    for fname in ['batters_with_ids_2026.csv', 'pitchers_with_ids_2026.csv']:
        try:
            with open(fname) as f:
                for row in csv.DictReader(f):
                    idfg = str(row.get('IDfg', ''))
                    pos = row.get('eligible_positions', '')
                    if idfg and idfg != '-1' and pos:
                        pos_map[idfg] = pos
        except FileNotFoundError:
            pass

    # Parse positions from keeper CSV strings for keepers not already mapped
    keeper_positions = {}  # fgid -> positions string
    with open(KEEPERS_PATH) as f:
        for row in csv.DictReader(f):
            for col in ['Player 1', 'Player 2', 'Player 3']:
                val = row.get(col, '').strip()
                if not val:
                    continue
                name, _ = parse_keeper_string(val)
                fgid = resolve_keeper_fgid(name, idmap_df)
                if not fgid or fgid in pos_map:
                    continue
                # Extract positions from the raw string
                # Format: "Name POS1, POS2, TEAM ($PRICE)" or "Name, POS1, TEAM ($PRICE)"
                m = re.search(r'\(\$\d+\)', val)
                rest = val[:m.start()].strip() if m else val.strip()
                parts = [p.strip() for p in rest.split(',')]
                # Positions are tokens that match known positions
                found_pos = []
                for part in parts:
                    for token in part.split():
                        if token.upper() in POSITIONS:
                            found_pos.append(token.upper())
                if found_pos:
                    keeper_positions[fgid] = ','.join(found_pos)

    # Merge keeper positions
    for fgid, pos in keeper_positions.items():
        if fgid not in pos_map:
            pos_map[fgid] = pos

    # Fallback to SFBB ID map for anything still missing
    for _, row in idmap_df.iterrows():
        fgid = str(row.get('IDFANGRAPHS', ''))
        if fgid and fgid not in pos_map:
            allpos = str(row.get('ALLPOS', ''))
            if allpos and allpos != 'nan':
                # Convert generic 'P' to 'SP' for starters
                pos_map[fgid] = allpos
    return pos_map


def add_keeper_players(player_db, batter_yearly, pitcher_yearly, idmap, pos_map):
    """Add keeper players that are missing from the value CSVs."""
    keepers = []
    with open(KEEPERS_PATH) as f:
        for row in csv.DictReader(f):
            for col in ['Player 1', 'Player 2', 'Player 3']:
                val = row.get(col, '').strip()
                if not val:
                    continue
                name, _ = parse_keeper_string(val)
                fgid = resolve_keeper_fgid(name, idmap)
                if fgid:
                    keepers.append((name, fgid))

    for name, fgid in keepers:
        # Skip if already in player_db
        if any(p['idfg'] == fgid for p in player_db.values()):
            continue

        # Determine player type and build from yearly stats
        positions = pos_map.get(fgid, '')
        pos_list = [p.strip() for p in positions.split(',') if p.strip()]

        if fgid in batter_yearly:
            yearly = sorted(batter_yearly[fgid], key=lambda x: x['season'])
            n = len(yearly)
            stats = {
                'avg_ab': sum(float(y.get('AB', 0) or 0) for y in yearly) / max(n, 1),
                'avg_r': sum(float(y.get('R', 0) or 0) for y in yearly) / max(n, 1),
                'avg_h': sum(float(y.get('H', 0) or 0) for y in yearly) / max(n, 1),
                'avg_3b': sum(float(y.get('3B', 0) or 0) for y in yearly) / max(n, 1),
                'avg_hr': sum(float(y.get('HR', 0) or 0) for y in yearly) / max(n, 1),
                'avg_rbi': sum(float(y.get('RBI', 0) or 0) for y in yearly) / max(n, 1),
                'avg_sb': sum(float(y.get('SB', 0) or 0) for y in yearly) / max(n, 1),
                'SeasonsPlayed': n,
                'eligible_positions': positions,
                'player_draft_value': 0,
                'total_value': 0,
                'adjusted_total_value': 0,
                'overall_consistency': '',
                'overall_consistency_cat': 'Keeper',
            }
            total_ab = sum(float(y.get('AB', 0) or 0) for y in yearly)
            total_h = sum(float(y.get('H', 0) or 0) for y in yearly)
            total_bb = sum(float(y.get('BB', 0) or 0) for y in yearly)
            total_pa = sum(float(y.get('PA', 0) or 0) for y in yearly)
            total_2b = sum(float(y.get('2B', 0) or 0) for y in yearly)
            total_3b = sum(float(y.get('3B', 0) or 0) for y in yearly)
            total_hr = sum(float(y.get('HR', 0) or 0) for y in yearly)
            total_hbp = sum(float(y.get('HBP', 0) or 0) for y in yearly)
            stats['avg_avg'] = total_h / total_ab if total_ab else 0
            stats['avg_obp'] = (total_h + total_bb + total_hbp) / total_pa if total_pa else 0
            tb = (total_h - total_2b - total_3b - total_hr) + 2*total_2b + 3*total_3b + 4*total_hr
            stats['avg_slg'] = tb / total_ab if total_ab else 0
            # Get latest age from yearly data
            ages = [float(y.get('Age', 0) or 0) for y in yearly if y.get('Age')]
            stats['LatestAge'] = int(max(ages)) if ages else ''

            key = f"{name}_{fgid}"
            player_db[key] = {
                'id': key, 'idfg': fgid, 'name': name,
                'player_type': 'batter', 'positions': pos_list,
                'stats': stats, 'yearly': yearly,
            }

        elif fgid in pitcher_yearly:
            yearly = sorted(pitcher_yearly[fgid], key=lambda x: x['season'])
            n = len(yearly)
            total_ip = sum(float(y.get('IP', 0) or 0) for y in yearly)
            total_er = sum(float(y.get('ER', 0) or 0) for y in yearly)
            total_bb = sum(float(y.get('BB', 0) or 0) for y in yearly)
            total_h = sum(float(y.get('H', 0) or 0) for y in yearly)
            total_k = sum(float(y.get('K', y.get('SO', 0)) or 0) for y in yearly)
            # Estimate QS using same formula as pitcher_stats_agg.sql
            qs_vals = []
            for y in yearly:
                ip = float(y.get('IP', 0) or 0)
                era = float(y.get('ERA', 0) or 0)
                gs = float(y.get('GS', 0) or 0)
                if ip > 0 and gs > 0:
                    qs_vals.append(max(((ip / (32 * 6.15)) - (0.11 * era)) * gs, 0))
                else:
                    qs_vals.append(0)
            avg_qs = sum(qs_vals) / max(len(qs_vals), 1)

            stats = {
                'avg_ip': total_ip / max(n, 1),
                'avg_app': sum(float(y.get('G', 0) or 0) for y in yearly) / max(n, 1),
                'avg_w': sum(float(y.get('W', 0) or 0) for y in yearly) / max(n, 1),
                'avg_sv': sum(float(y.get('SV', 0) or 0) for y in yearly) / max(n, 1),
                'avg_k': total_k / max(n, 1),
                'avg_hld': sum(float(y.get('HLD', 0) or 0) for y in yearly) / max(n, 1),
                'avg_qs': avg_qs,
                'avg_era': (total_er * 9 / total_ip) if total_ip else 0,
                'avg_whip': (total_bb + total_h) / total_ip if total_ip else 0,
                'avg_k_bb': total_k / total_bb if total_bb else 0,
                'SeasonsPlayed': n,
                'eligible_positions': positions,
                'player_draft_value': 0,
                'total_value': 0,
                'adjusted_total_value': 0,
                'overall_consistency': '',
                'overall_consistency_cat': 'Keeper',
            }
            ages = [float(y.get('Age', 0) or 0) for y in yearly if y.get('Age')]
            stats['LatestAge'] = int(max(ages)) if ages else ''

            key = f"{name}_{fgid}"
            player_db[key] = {
                'id': key, 'idfg': fgid, 'name': name,
                'player_type': 'pitcher', 'positions': pos_list,
                'stats': stats, 'yearly': yearly,
            }
        else:
            # No stats at all (pure prospect) — still add a stub
            key = f"{name}_{fgid}"
            player_db[key] = {
                'id': key, 'idfg': fgid, 'name': name,
                'player_type': 'batter' if not any(p in ('SP','RP','P') for p in pos_list) else 'pitcher',
                'positions': pos_list if pos_list else ['?'],
                'stats': {'eligible_positions': positions, 'player_draft_value': 0,
                          'total_value': 0, 'adjusted_total_value': 0,
                          'overall_consistency_cat': 'Prospect', 'SeasonsPlayed': 0, 'LatestAge': ''},
                'yearly': [],
            }


def add_extra_players(player_db, batter_yearly, pitcher_yearly, pos_map, extras):
    """Add specific players by (name, fgid) that are missing from value CSVs."""
    for name, fgid in extras:
        if any(p['idfg'] == fgid for p in player_db.values()):
            continue
        # Reuse the same logic as add_keeper_players
        positions = pos_map.get(fgid, '')
        pos_list = [p.strip() for p in positions.split(',') if p.strip()]

        if fgid in batter_yearly:
            yearly = sorted(batter_yearly[fgid], key=lambda x: x['season'])
            n = len(yearly)
            stats = {
                'avg_ab': sum(float(y.get('AB', 0) or 0) for y in yearly) / max(n, 1),
                'avg_r': sum(float(y.get('R', 0) or 0) for y in yearly) / max(n, 1),
                'avg_h': sum(float(y.get('H', 0) or 0) for y in yearly) / max(n, 1),
                'avg_3b': sum(float(y.get('3B', 0) or 0) for y in yearly) / max(n, 1),
                'avg_hr': sum(float(y.get('HR', 0) or 0) for y in yearly) / max(n, 1),
                'avg_rbi': sum(float(y.get('RBI', 0) or 0) for y in yearly) / max(n, 1),
                'avg_sb': sum(float(y.get('SB', 0) or 0) for y in yearly) / max(n, 1),
                'SeasonsPlayed': n,
                'eligible_positions': positions,
                'player_draft_value': 0,
                'total_value': 0,
                'adjusted_total_value': 0,
                'overall_consistency': '',
                'overall_consistency_cat': 'Unlisted',
            }
            total_ab = sum(float(y.get('AB', 0) or 0) for y in yearly)
            total_h = sum(float(y.get('H', 0) or 0) for y in yearly)
            total_bb = sum(float(y.get('BB', 0) or 0) for y in yearly)
            total_pa = sum(float(y.get('PA', 0) or 0) for y in yearly)
            total_2b = sum(float(y.get('2B', 0) or 0) for y in yearly)
            total_3b = sum(float(y.get('3B', 0) or 0) for y in yearly)
            total_hr = sum(float(y.get('HR', 0) or 0) for y in yearly)
            total_hbp = sum(float(y.get('HBP', 0) or 0) for y in yearly)
            stats['avg_avg'] = total_h / total_ab if total_ab else 0
            stats['avg_obp'] = (total_h + total_bb + total_hbp) / total_pa if total_pa else 0
            tb = (total_h - total_2b - total_3b - total_hr) + 2*total_2b + 3*total_3b + 4*total_hr
            stats['avg_slg'] = tb / total_ab if total_ab else 0
            ages = [float(y.get('Age', 0) or 0) for y in yearly if y.get('Age')]
            stats['LatestAge'] = int(max(ages)) if ages else ''
            key = f"{name}_{fgid}"
            player_db[key] = {
                'id': key, 'idfg': fgid, 'name': name,
                'player_type': 'batter', 'positions': pos_list if pos_list else ['UTIL'],
                'stats': stats, 'yearly': yearly,
            }

        elif fgid in pitcher_yearly:
            yearly = sorted(pitcher_yearly[fgid], key=lambda x: x['season'])
            n = len(yearly)
            total_ip = sum(float(y.get('IP', 0) or 0) for y in yearly)
            total_er = sum(float(y.get('ER', 0) or 0) for y in yearly)
            total_bb = sum(float(y.get('BB', 0) or 0) for y in yearly)
            total_h = sum(float(y.get('H', 0) or 0) for y in yearly)
            total_k = sum(float(y.get('K', y.get('SO', 0)) or 0) for y in yearly)
            qs_vals = []
            for y in yearly:
                ip = float(y.get('IP', 0) or 0)
                era = float(y.get('ERA', 0) or 0)
                gs = float(y.get('GS', 0) or 0)
                if ip > 0 and gs > 0:
                    qs_vals.append(max(((ip / (32 * 6.15)) - (0.11 * era)) * gs, 0))
                else:
                    qs_vals.append(0)
            avg_qs = sum(qs_vals) / max(len(qs_vals), 1)
            stats = {
                'avg_ip': total_ip / max(n, 1),
                'avg_app': sum(float(y.get('G', 0) or 0) for y in yearly) / max(n, 1),
                'avg_w': sum(float(y.get('W', 0) or 0) for y in yearly) / max(n, 1),
                'avg_sv': sum(float(y.get('SV', 0) or 0) for y in yearly) / max(n, 1),
                'avg_k': total_k / max(n, 1),
                'avg_hld': sum(float(y.get('HLD', 0) or 0) for y in yearly) / max(n, 1),
                'avg_qs': avg_qs,
                'avg_era': (total_er * 9 / total_ip) if total_ip else 0,
                'avg_whip': (total_bb + total_h) / total_ip if total_ip else 0,
                'avg_k_bb': total_k / total_bb if total_bb else 0,
                'SeasonsPlayed': n,
                'eligible_positions': positions,
                'player_draft_value': 0,
                'total_value': 0,
                'adjusted_total_value': 0,
                'overall_consistency': '',
                'overall_consistency_cat': 'Unlisted',
            }
            ages = [float(y.get('Age', 0) or 0) for y in yearly if y.get('Age')]
            stats['LatestAge'] = int(max(ages)) if ages else ''
            key = f"{name}_{fgid}"
            player_db[key] = {
                'id': key, 'idfg': fgid, 'name': name,
                'player_type': 'pitcher', 'positions': pos_list if pos_list else ['SP'],
                'stats': stats, 'yearly': yearly,
            }
        else:
            # No stats — add as stub
            is_pitcher = any(p in ('SP', 'RP', 'P') for p in pos_list)
            key = f"{name}_{fgid}"
            player_db[key] = {
                'id': key, 'idfg': fgid, 'name': name,
                'player_type': 'pitcher' if is_pitcher else 'batter',
                'positions': pos_list if pos_list else ['?'],
                'stats': {'eligible_positions': positions, 'player_draft_value': 0,
                          'total_value': 0, 'adjusted_total_value': 0,
                          'overall_consistency_cat': 'Prospect', 'SeasonsPlayed': 0, 'LatestAge': ''},
                'yearly': [],
            }


# --- Initialize ---
league_info = load_league_info()
player_db, batter_yearly, pitcher_yearly = build_player_database()
idmap = load_id_map()
pos_map = load_player_positions(idmap)
add_keeper_players(player_db, batter_yearly, pitcher_yearly, idmap, pos_map)
keepers_raw = load_keepers(idmap, player_db)

# Players missing from value CSVs but active in the draft
# (name, fgid, positions_override)
EXTRA_PLAYERS = [
    ('Jose Ramirez', '13510', '3B'),
    ('Yoshinobu Yamamoto', '33825', 'SP'),
    ('James Wood', '29518', 'LF'),
    ('Ben Rice', '29576', '1B,C'),
    ('Jakob Marsee', '31370', 'LF,CF,RF'),
    ('Will Smith', '19197', 'C'),
    ('Jac Caglianone', '35041', '1B,DH'),
    ('Luis Castillo', '15689', 'SP'),
    ('Shota Imanaga', '33829', 'SP'),
    ('Chase Burns', '35333', 'SP'),
    ('Luke Keaschall', '33321', '2B,SS'),
    ('Andy Pages', '24816', 'CF,RF'),
    ('Sal Stewart', '31505', '3B'),
    ('Dylan Crews', '33541', 'CF,RF'),
    ('Chandler Simpson', '31912', 'CF,LF'),
    ('Jacob Wilson', '33266', 'SS'),
    ('Michael King', '19853', 'SP'),
    ('Trey Yesavage', '35456', 'SP'),
    ('Drake Baldwin', '31539', 'C'),
    ('Caleb Durbin', '29646', '2B,SS'),
    ('Agustin Ramirez', '26546', 'C'),
    ('Colson Montgomery', '29712', 'SS'),
    ('Roki Sasaki', '35323', 'SP'),
    ('Tatsuya Imai', 'imai01', 'SP'),
    ('Kevin McGonigle', 'mcgonigle01', 'SS'),
    ('Luis Garcia Jr.', '20391', '2B,SS'),
    ('Munetaka Murakami', 'murakami01', '3B,1B'),
    ('Addison Barger', '24598', '3B,SS,LF'),
    ('Spencer Schwellenbach', '31846', 'SP'),
    ('Noah Cameron', '30184', 'SP'),
    ('Kyle Teel', '33549', 'C'),
    ('Seth Hernandez', 'hernandez01', 'SP'),
    ('Jordan Beck', '31431', 'CF,RF'),
]
# Inject position overrides into pos_map before adding
for name, fgid, pos_override in EXTRA_PLAYERS:
    if fgid not in pos_map:
        pos_map[fgid] = pos_override
add_extra_players(player_db, batter_yearly, pitcher_yearly, pos_map,
                  [(name, fgid) for name, fgid, _ in EXTRA_PLAYERS])

# Players to exclude from the pool
EXCLUDE_PLAYERS = ['Emmanuel Clase_21032']
for key in EXCLUDE_PLAYERS:
    player_db.pop(key, None)

BUDGET_PER_TEAM = 260
ACTIVE_SLOTS = [rp for rp in league_info['roster_positions'] if rp['position'] not in ('BN', 'IL', 'NA')]
TOTAL_ACTIVE_SLOTS = sum(rp['count'] for rp in ACTIVE_SLOTS)


def compute_quartiles():
    """Compute quartiles for each scoring category from 3 years of roto standings."""
    standings_files = [
        '/Users/johntyler/Downloads/roto_standings_The_Golden_Knight_Lounge_2023.csv',
        '/Users/johntyler/Downloads/roto_standings_The_Golden_Knight_Lounge_2024.csv',
        '/Users/johntyler/Downloads/roto_standings_The_Golden_Knight_Lounge_2025.csv',
    ]
    bat_cats = ['R', 'H', '3B', 'HR', 'RBI', 'SB', 'AVG', 'OBP', 'SLG']
    pit_cats = ['APP', 'W', 'SV', 'K', 'HLD', 'ERA', 'WHIP', 'K/BB', 'QS']
    all_cats = bat_cats + pit_cats
    lower_is_better = {'ERA', 'WHIP'}

    cat_vals = {c: [] for c in all_cats}
    for f in standings_files:
        with open(f) as fh:
            for row in csv.DictReader(fh):
                for c in all_cats:
                    v = row.get(c + ' Value', '')
                    try:
                        cat_vals[c].append(float(v))
                    except ValueError:
                        pass

    quartiles = {}
    for c in all_cats:
        vals = sorted(cat_vals[c])
        n = len(vals)
        if n == 0:
            continue
        if c in lower_is_better:
            # Lower is better: Q1 = best (lowest), Q4 = worst (highest)
            q1 = vals[n // 4]
            q2 = vals[n // 2]
            q3 = vals[3 * n // 4]
            q4 = vals[-1]
        else:
            # Higher is better: Q1 = best (highest), Q4 = worst (lowest)
            vals_desc = sorted(vals, reverse=True)
            q1 = vals_desc[n // 4]
            q2 = vals_desc[n // 2]
            q3 = vals_desc[3 * n // 4]
            q4 = vals_desc[-1]

        quartiles[c] = {
            'q1': round(q1, 3),
            'q2': round(q2, 3),
            'q3': round(q3, 3),
            'q4': round(q4, 3),
            'type': 'batting' if c in bat_cats else 'pitching',
            'lower_is_better': c in lower_is_better,
        }

    return quartiles


quartile_data = compute_quartiles()


@app.route('/')
def index():
    return render_template('draft.html')


@app.route('/api/init')
def api_init():
    return jsonify({
        'league': league_info,
        'players': list(player_db.values()),
        'keepers': keepers_raw,
        'budget_per_team': BUDGET_PER_TEAM,
        'active_slots': ACTIVE_SLOTS,
        'total_active_slots': TOTAL_ACTIVE_SLOTS,
        'quartiles': quartile_data,
    })


DRAFT_FILE = os.path.join(os.path.dirname(__file__), 'drafted.json')


@app.route('/api/draft', methods=['POST'])
def api_save_draft():
    data = request.get_json()
    with open(DRAFT_FILE, 'w') as f:
        json.dump(data, f, indent=2)
    return jsonify({'ok': True})


@app.route('/api/draft', methods=['GET'])
def api_load_draft():
    if os.path.exists(DRAFT_FILE):
        with open(DRAFT_FILE) as f:
            return jsonify(json.load(f))
    return jsonify({'log': [], 'prio': [], 'deprio': []})


if __name__ == '__main__':
    app.run(debug=True, port=5050)
