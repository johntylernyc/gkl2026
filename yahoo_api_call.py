import yahoo_fantasy_api as yfa
from yahoo_oauth import OAuth2
from yahoo_api_keys import CLIENT_ID, CLIENT_SECRET, LEAGUE_ID

# Replace these with your actual Client ID and Client Secret
CLIENT_ID = CLIENT_ID
CLIENT_SECRET = CLIENT_SECRET
LEAGUE_ID = LEAGUE_ID

# Authenticate using OAuth2
oauth = OAuth2(None, None, from_file='oauth2.json')

if not oauth.token_is_valid():
    oauth.refresh_access_token()

# Create a game object
game = yfa.Game(oauth, 'mlb')  # Use the appropriate game code (e.g., 'nfl', 'nba', 'mlb', etc.)

# Get the league object
league = game.to_league(LEAGUE_ID)

# Fetch league data
league_info = league.settings()
print(league_info)