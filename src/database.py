import sys
import requests
import pandas as pd
from sqlalchemy import create_engine
import psycopg2
import os
from dotenv import load_dotenv
import xarray as xr
path = os.path.dirname(os.getcwd())
if path not in sys.path:
    sys.path.append(path)
load_dotenv()  # Load environment variables from .env file

def get_data_from_api(url):
    try:
        response = requests.get(url)
        response.raise_for_status()  # Check if the request was successful
        return response.json()  # Return the JSON data
    except requests.exceptions.RequestException as e:
        print(f"An error occurred: {e}")
        return None

def get_wind_bmunit():
    bmunits = get_data_from_api("https://data.elexon.co.uk/bmrs/api/v1/reference/bmunits/all")
    wind_list = [v for v in bmunits if v.get('fuelType') == 'WIND']
    df = pd.DataFrame(wind_list)
    return df


def get_wind_pn_data(fromdate, todate, unit):

    url = f"https://data.elexon.co.uk/bmrs/api/v1/datasets/B1610/stream?from={fromdate}&to={todate}&bmUnit={unit}&format=json"
    data = get_data_from_api(url)
    if data is None:        
        return pd.DataFrame()  # Return an empty DataFrame if there was an error fetching data
    
    else: 
        return pd.DataFrame(data)


def get_engine():
    # DATABASE_URL for ingestion to External DB.
    url = os.getenv("DATABASE_URL")
    if url:
        print(f"Ingesting to {url}")
        return create_engine(url)
    
    # Check environment variables for container connection
    host = os.getenv("DB_HOST")
    database = os.getenv("DB_NAME")
    username = os.getenv("DB_USER")
    password = os.getenv("DB_PASS")
    port = os.getenv("DB_PORT")
    
    # print([host, database, username, password, port]) # This for debug
    # Create connection engine
    print(f'connecting to host: {host} database: {database}')
    engine = create_engine(f"postgresql+psycopg2://{username}:{password}@{host}:{port}/{database}")
    return engine


def export_to_sql(df, engine, table, if_exists):
    print(f"💾 Saving {len(df)} rows to database...")
    df.to_sql(table, engine, if_exists=if_exists, index=False)
    print("Data exported to PostgreSQL successfully.") 


def extract_grib_data(file, step_type, location):
    ds = xr.open_dataset(file, engine='cfgrib', backend_kwargs={'filter_by_keys': {'stepType': step_type}})
    
    if len(ds.dims) == 0:
        return None
    
    df = ds.to_dataframe().reset_index()
    df['location'] = [(lon, lat) for lon, lat in zip(df['longitude'],df['latitude'])]

    # keep only the data at the location of wind turbines
    df = df[df['location'].isin(location)]
    
    if step_type == 'accum' and 'valid_time' in df.columns:
        df['time'] = df['valid_time']
    
    df.drop_duplicates(subset=['time', 'location'], inplace=True) # drop duplicates if there are any
    
    column_keep = ['time', 'location'] + list(ds.data_vars)

    return df[column_keep].reset_index(drop=True)
