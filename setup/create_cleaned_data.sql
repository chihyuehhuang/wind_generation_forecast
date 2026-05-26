drop materialized view if exists cleaned_data;
create materialized view cleaned_data as(
WITH hourly_gen AS not materialized (
    -- Step 1: Aggregate Generation to Hourly
    SELECT 
        "bmUnit",
        DATE_TRUNC('hour', "halfHourEndTime"::timestamp - interval '1 minute') AS timestamp,
        CASE 
            WHEN count(*) = 2 THEN SUM("quantity") 
            ELSE 2 * SUM("quantity") 
        END AS hourly_generation
    FROM generation_data
    GROUP BY 1, 2
),
farm_metadata AS not materialized (
    -- Step 2: Combine Capacity and Location Mapping
    -- Adjusting names based on your power_dictionary and wind_list
    SELECT 
        wl."elexonBmUnit",
        wl."generationCapacity",
        wl."demandCapacity",
        pd."location_rounded" AS location
    FROM wind_list wl
    JOIN power_dictionary pd ON pd."sett_bmu_id" LIKE '%' || wl."elexonBmUnit" || '%'
)
-- Step 3: Final Join with Weather
SELECT 
    g."bmUnit",
    g.timestamp,
    g.hourly_generation,
    m."generationCapacity"::float,
    m."demandCapacity"::float,
    w.u10, w.v10,w.strd, w.d2m, w.t2m, w.msl, w.sst, w.sp,
    w.tp, w.slhf, w.ssr, w.sshf,
    m.location
FROM hourly_gen g
JOIN farm_metadata m ON g."bmUnit" = m."elexonBmUnit"
LEFT JOIN weather w ON m.location = w.location AND g.timestamp = w.time
ORDER BY g.timestamp
);