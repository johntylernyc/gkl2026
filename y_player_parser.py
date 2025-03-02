import json
import csv

def parse_yahoo_players(json_file_path):
    """
    Parse Yahoo Fantasy Baseball player data and output to CSV format.
    
    Args:
        json_file_path (str): Path to the JSON file containing Yahoo player data
    """
    # Read and load the JSON file
    with open(json_file_path, 'r', encoding='utf-8') as file:
        data = json.load(file)
    
    # Open CSV file for writing
    with open('player_positions.csv', 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['full_name', 'display_position'])
        
        # Process each batch in the data
        for batch in data.get('batches', []):
            fantasy_content = batch.get('fantasy_content', {})
            league = fantasy_content.get('league', [{}])[1]
            players = league.get('players', {})
            
            # Process each player in the batch
            for key, value in players.items():
                if key != 'count' and value.get('player'):
                    try:
                        player_data = value['player'][0]
                        
                        # Find name and position data
                        name_data = None
                        position_data = None
                        
                        for item in player_data:
                            if isinstance(item, dict):
                                if 'name' in item:
                                    name_data = item['name']['full']
                                if 'display_position' in item:
                                    position_data = item['display_position']
                        
                        if name_data and position_data:
                            writer.writerow([name_data, position_data])
                            
                    except (KeyError, IndexError, TypeError) as e:
                        print(f"Error processing player: {e}")
                        continue

def main():
    json_file = 'updated_yahoo_player_data.json'
    
    try:
        parse_yahoo_players(json_file)
        print("Player data has been successfully written to player_positions.csv")
            
    except FileNotFoundError:
        print(f"Error: Could not find file {json_file}")
    except json.JSONDecodeError:
        print("Error: Invalid JSON format in file")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    main()