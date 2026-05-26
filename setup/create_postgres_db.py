import sys
import pandas as pd
import psycopg2
import os
from dotenv import load_dotenv
import glob
path = os.path.dirname(os.getcwd())
if path not in sys.path:
    sys.path.append(path)
from src.database import get_engine, get_wind_bmunit, get_wind_pn_data, export_to_sql, extract_grib_data
from src.utils import roundforlocation

### 1. Retrive wind turbine list and export to SQL

wind_list = get_wind_bmunit()
wind_list.dropna(subset=['elexonBmUnit'],inplace=True)
wind_list.drop_duplicates(subset=['elexonBmUnit'], inplace=True)
export_to_sql(wind_list, get_engine(), "wind_list", if_exists='replace')


### 2. Retrieve data from exlexon API and export to SQL

fromdate = "2023-1-1"
todate = "2026-03-31"
engine = get_engine()

for date in pd.date_range(fromdate, todate, freq='D'):
    print(f"Processing data for {date.strftime('%Y-%m-%d')}")
    wind_data = pd.DataFrame()  # Initialize an empty DataFrame to store the data for the current date
    for unit in wind_list['elexonBmUnit']:
        wind_data_add = get_wind_pn_data(date.strftime('%Y-%m-%d'), 
                                            (date + pd.Timedelta(days=1)).strftime('%Y-%m-%d'), 
                                            unit)
        wind_data = pd.concat([wind_data, wind_data_add], ignore_index=True)
    wind_data.drop_duplicates(inplace=True)  # Remove duplicates if any
    export_to_sql(wind_data, engine, "generation_data", if_exists='append')


### 3. Read csv files and combine to get the location of each wind turbine, then export to SQL

power_dictionary = pd.read_csv('ids.csv')
power_dictionary_location = pd.read_csv('plant-locations.csv')

power_dictionary = power_dictionary.merge(power_dictionary_location, on='dictionary_id', how='left')
power_dictionary['location'] = list(zip(power_dictionary['longitude'], power_dictionary['latitude']))
power_dictionary.dropna(subset=['longitude', 'latitude'], inplace=True) #keep only the data with location information
power_dictionary['location_rounded'] = [roundforlocation(lon, lat) for lon, lat in power_dictionary['location']]

export_to_sql(power_dictionary, get_engine(), "power_dictionary", if_exists='replace')

# ### 4. Read weather data and export to SQL
df_weather = pd.DataFrame()
valid_location = set(power_dictionary['location_rounded'])
for gribfile in glob.glob(f'weather*.grib'):

    df_accum = extract_grib_data(gribfile,'accum', valid_location)
    df_instant = extract_grib_data(gribfile,'instant', valid_location)

    if df_accum is not None and df_instant is not None:
        df = df_instant.merge(df_accum, on=['time', 'location'], how='inner')
        print(f'len(df_instant), len(df_accum): {len(df_instant)}, {len(df_accum)}')
    elif df_accum is not None:
        df = df_accum
        print(f'len(df_accum): {len(df_accum)}')
    elif df_instant is not None:
        df = df_instant
        print(f'len(df_instant): {len(df_instant)}')
    else:
        print(f'No data in {gribfile}')
        continue

    df_weather = pd.concat([df_weather, df], ignore_index=True)
    
df_weather = df_weather.sort_values(by=['location', 'time']).reset_index(drop=True)
feature_cols = [c for c in df_weather.columns if c not in ['time', 'location']]
df_weather.dropna(subset=feature_cols, how='all', inplace=True) # drop the rows with all weather and radiation data missing
export_to_sql(df_weather, get_engine(), "weather", if_exists='replace')

