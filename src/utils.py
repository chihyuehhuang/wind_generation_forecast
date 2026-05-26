def roundforlocation(lon, lat):
    """
    Rounds the longitude and latitude to the nearest 0.25 degree.
    
    Parameters:
    lon (float): The longitude to round.
    lat (float): The latitude to round.
    
    Returns:
    tuple: A tuple containing the rounded longitude and latitude.
    """
    
    rounded_lon = round(lon * 4) / 4 
    rounded_lat = round(lat * 4) / 4
    return rounded_lon, rounded_lat