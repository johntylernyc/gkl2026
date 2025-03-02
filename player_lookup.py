import pandas as pd
from pybaseball import playerid_lookup

# Load the CSV file into a pandas DataFrame
df = pd.read_csv('player_positions.csv')
print(f"Loaded CSV file with {len(df)} players")

# Prepare a DataFrame to store the final output
output_df = pd.DataFrame(columns=['full_name', 'eligible_positions', 'IDfg'])

# List to store names that resulted in an error during the lookup
lookup_errors = []

# Iterate over the rows in the DataFrame
for index, row in df.iterrows():
    full_name = row['full_name']
    display_position = row['display_position']
    print(f"\nProcessing player: {full_name}")
    print(f"Position(s): {display_position}")

    # Split the full name into first and last name for the lookup
    split_name = full_name.split()
    first_name, last_name = split_name[0], " ".join(split_name[1:])
    print(f"Split name - First: {first_name}, Last: {last_name}")

    # Look up the player ID
    try:
        print(f"Looking up player ID...")
        lookup_result = playerid_lookup(last_name, first_name, fuzzy=True)
        print(f"Lookup result empty? {lookup_result.empty}")
        
        if not lookup_result.empty:
            player_id = lookup_result.iloc[0]['key_fangraphs']
            print(f"Found FanGraphs ID: {player_id}")
            
            # Append the data to the output DataFrame
            new_row = {
                'full_name': full_name,
                'eligible_positions': display_position,
                'IDfg': player_id
            }
            output_df = pd.concat([output_df, pd.DataFrame([new_row])], ignore_index=True)
            print(f"Added player to output DataFrame. Current size: {len(output_df)}")
        else:
            print(f"No match found for {full_name}")
            lookup_errors.append(full_name)
    except Exception as e:
        print(f"Error processing {full_name}: {str(e)}")
        lookup_errors.append(full_name)

# Save the output DataFrame to a new CSV file
print(f"\nProcessing complete.")
print(f"Total players processed: {len(df)}")
print(f"Successfully looked up: {len(output_df)}")
print(f"Failed lookups: {len(lookup_errors)}")

output_df.to_csv('players_with_ids_2025.csv', index=False)
print(f"Saved results to players_with_ids_2025.csv")

# Check if there were any lookup errors and print the list
if lookup_errors:
    print("\nNames that resulted in lookup errors:")
    for name in lookup_errors:
        print(f"- {name}")