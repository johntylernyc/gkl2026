import pandas as pd

def is_pitcher(positions):
    """Check if position string contains any pitching positions."""
    pitching_positions = {'SP', 'RP', 'P'}
    if isinstance(positions, str):
        player_positions = {pos.strip() for pos in positions.strip('"').split(',')}
        return bool(player_positions & pitching_positions)
    return False

def is_batter(positions):
    """Check if position string contains any non-pitching positions."""
    pitching_positions = {'SP', 'RP', 'P'}
    if isinstance(positions, str):
        player_positions = {pos.strip() for pos in positions.strip('"').split(',')}
        non_pitching_positions = player_positions - pitching_positions
        return bool(non_pitching_positions)
    return False

def split_players(input_file):
    """Split players into batters and pitchers based on their positions."""
    # Read the input CSV file
    print(f"Reading {input_file}...")
    df = pd.read_csv(input_file)
    print(f"Total players loaded: {len(df)}")

    # Create masks for batters and pitchers
    batter_mask = df['eligible_positions'].apply(is_batter)
    pitcher_mask = df['eligible_positions'].apply(is_pitcher)

    # Create separate DataFrames for batters and pitchers
    batters_df = df[batter_mask].copy()
    pitchers_df = df[pitcher_mask].copy()

    # Sort both DataFrames by full_name
    batters_df = batters_df.sort_values('full_name')
    pitchers_df = pitchers_df.sort_values('full_name')

    # Save to separate CSV files
    batters_output = 'batters_with_ids_2026.csv'
    pitchers_output = 'pitchers_with_ids_2026.csv'
    
    batters_df.to_csv(batters_output, index=False)
    pitchers_df.to_csv(pitchers_output, index=False)

    print(f"\nResults:")
    print(f"Batters saved: {len(batters_df)} players -> {batters_output}")
    print(f"Pitchers saved: {len(pitchers_df)} players -> {pitchers_output}")
    
    # Count players that appear in both files
    both = len(df[batter_mask & pitcher_mask])
    print(f"Players in both files: {both}")

def main():
    input_file = 'players_with_ids_2026.csv'
    try:
        split_players(input_file)
    except FileNotFoundError:
        print(f"Error: Could not find input file {input_file}")
    except Exception as e:
        print(f"An error occurred: {str(e)}")

if __name__ == "__main__":
    main()