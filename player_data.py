import yahoo_fantasy_api as yfa 
from yahoo_oauth import OAuth2
import json
from yahoo_api_keys import CLIENT_ID, CLIENT_SECRET, LEAGUE_ID

# Authentication setup
CLIENT_ID = CLIENT_ID
CLIENT_SECRET = CLIENT_SECRET
LEAGUE_ID = LEAGUE_ID

oauth = OAuth2(None, None, from_file='oauth2.json')

if not oauth.token_is_valid():
    oauth.refresh_access_token()

# Create game and league objects
game = yfa.Game(oauth, 'mlb')
league = game.to_league(LEAGUE_ID)

# Get all players in batches
all_players = []
start = 0
count = 25  # Yahoo's default count per page
total_players = 1500  # Approximate number of players to fetch

while start < total_players:
    url = f"https://fantasysports.yahooapis.com/fantasy/v2/league/{LEAGUE_ID}/players;start={start};count={count}"
    response = oauth.session.get(url, params={'format': 'json'})
    
    if response.status_code == 200:
        batch_data = response.json()
        players_data = batch_data.get('fantasy_content', {}).get('league', [{}])[1].get('players', {})
        
        # Break if no more players
        if not players_data or players_data.get('count', 0) == 0:
            break
            
        # Save this batch
        all_players.append(batch_data)
        print(f"Fetched players {start} to {start + count}")
        
        start += count
    else:
        print(f"Error fetching players: {response.status_code}")
        break

# Combine and save all player data
with open('updated_yahoo_player_data.json', 'w') as f:
    json.dump({'batches': all_players}, f, indent=4)

print(f"Total batches saved: {len(all_players)}")