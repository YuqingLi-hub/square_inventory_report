import pandas as pd
from collections import defaultdict
df = pd.read_excel('ML5439DN56TMV_catalog-2025-07-05-0534.xlsx')#,names=['Reference','Token','Item Name','Variation Name','SKU','Description'])
tokens = df.Token.tolist()
import json
INFOS = "infos.json"
def load_config():
    """
    Loads configuration data from the secrets.json file.
    
    Returns:
        dict: A dictionary containing the loaded configuration.
    Raises:
        FileNotFoundError: If the secrets file does not exist.
        json.JSONDecodeError: If the secrets file is not valid JSON.
    """
    try:
        with open(INFOS, 'r') as f:
            config = json.load(f)
            print(f"✅ Successfully loaded configuration from {INFOS}")
            return config
    except FileNotFoundError:
        print(f"🚨 ERROR: The file '{INFOS}' was not found. Have you created it?")
        # It's better to raise the error and stop the program if secrets are missing
        raise
    except json.JSONDecodeError as e:
        print(f"🚨 ERROR: Failed to decode JSON in '{INFOS}'. Check for missing commas or quotes.")
        raise
import datetime
today = datetime.date.today()
from square import Square
from square.environment import SquareEnvironment

config = load_config()
access_token = config['square']['access_token']
square_location_id = config['square']['location_id']
if type(square_location_id) is str:
    square_location_id = [square_location_id]
client = Square(
    environment=SquareEnvironment.PRODUCTION,
    token=access_token
)
# print(len(tokens))
items_info = []
for i in range(len(tokens)//1000 + 1):
    items_info += client.inventory.batch_get_counts(
        catalog_object_ids=tokens[(i-1)*1000:i*1000],
        location_ids=square_location_id
    ).items
# print(len(items_info))
# print(items_info[:10])

changes = client.inventory.batch_get_changes(
    states=[
        "SOLD"
    ],
    types=[
        "PHYSICAL_COUNT",
        "ADJUSTMENT"
    ],
    updated_after=today.replace(day=1).isoformat() + "T00:00:00Z",
    updated_before=today.isoformat() + "T23:59:59Z",
    cursor="",
    location_ids=[
        "LSAB84W2P7QD7"
    ]
).items
print(changes[:10])
def generate_sold_out_report(client,items_info,changes,df):
    """
    Orchestrates the data collection and report generation.
    """
    # NOTE: 'client' below represents the initialized SquareClient object

    # 1. Get current inventory counts (which provides the full list of IDs)
    df['Reporting Category'] = df['Reporting Category'].fillna('Uncategorized')    # 3. Get item names and categories
    item_details = df


    # --- PROCESSING ---

    # Map sales count to item ID
    sales_popularity = defaultdict(int)
    print(len(changes))
    for change in changes:
        # print((change))
        if change.type == "PHYSICAL_COUNT": # only count SOLD items
            continue
        else:
            # print(change.adjustment.id)
            sales_popularity[change.adjustment.id] += 1
    print((sales_popularity))
    # Final structure for the report
    report_data = defaultdict(list)

    for item_count in items_info:
        item_id = item_count.catalog_object_id
        current_quantity = int(item_count.quantity)

        # Filter 1: Only interested in Sold Out items
        if current_quantity < 3:
            details = item_details[item_details['Token'] == item_id]
            # print(details)
            if len(details['Item Name']) == 0:
                # print(item_id)
                continue
            # Determine popularity score
            popularity_score = sales_popularity[item_id]
            # print(popularity_score)
            item_name = str(details['Item Name'].iloc[0]) + " (" + str(details['Variation Name'].iloc[0]) + ")"
            # print(details['Reporting Category'].iloc[0])
            item_category = details['Reporting Category'].iloc[0]
            item_categores = details['Categories'].iloc[0]
            # if item_categores is not None or item_category is not None:
            #     print(item_category, item_categores)
            # Assemble the report entry
            entry = {
                'name': item_name,
                'sales_count': popularity_score,
                'category': item_category,
                'id': item_id
            }

            # Group by category and sort by popularity (sales count)
            report_data[item_category].append(entry)

    # --- FINAL REPORT FORMATTING ---
    
    final_report = "--- SOLD OUT & POPULARITY REPORT ---\n\n"
    
    # Sort categories alphabetically
    sorted_categories = sorted(report_data.keys())

    # Sort items within each category by sales count (most popular first)
    for category in sorted_categories:
        items = report_data[category]
        # Sort items by 'sales_count' in descending order
        items.sort(key=lambda x: x['sales_count'], reverse=True)
        
        final_report += f"## Category: {category} (Total Items: {len(items)})\n"
        
        if not items:
            final_report += "  (No items in this category are currently sold out.)\n"
        else:
            for item in items:
                # Highlight the most popular items
                if item['sales_count'] > 0:
                # popularity_indicator = "⭐⭐⭐⭐⭐ HOT SELLER"
                    popularity_indicator = "⭐⭐⭐ BEST SELLER" if item['sales_count'] > 1 else ""
                    
                    final_report += f"  - {item['name']}\n"
                    final_report += f"    > Last 30 Days Sales: {item['sales_count']} {popularity_indicator}\n"
                    final_report += f"    > ID: {item['id']}\n"
        final_report += "\n"
        
    print(final_report)

generate_sold_out_report(client,items_info,changes,df)
