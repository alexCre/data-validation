-- data-validation exports: latest data from the Lynx AWD database
-- 15 queries = 5 season sets x (fields, field diaries, photos), in the column format the app loads.
-- DBeaver: select all -> Execute -> Export From Query -> CSV.
-- On the Output page set File name pattern to  ${table}_${timestamp}   (e.g. pangasinan_fields_wet_crop_2025_202612121030.csv). Save Pangasinan files in pangasinan/csv/, Cagayan files in cagayan/csv/.
-- No personal data: no owner/rice-specialist names, no staff user ids.

-- ===================== PANG01 Dry Crop 2025 =====================
-- PANG01 Dry Crop 2025 | season_id 3 | -> pangasinan/csv/pangasinan_fields_dry_crop_2025_<timestamp>.csv
WITH pangasinan_fields_dry_crop_2025 AS (
    SELECT f.field_id, f.participant_id, f.unique_name, f.group_id,
           CASE                                                     -- boundary as WKT in EPSG:4326
               WHEN f.geojson IS NULL OR f.geojson !~* '^\s*(MULTI)?POLYGON' THEN NULL
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 1000000
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 3857), 4326))
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 180
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 32651), 4326))
               ELSE ST_AsText(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 4326))
           END AS geojson,
           f.tenurial_status, f.field_area_self_reported_sqm, f.field_area_from_geojson_sqm,
           f.region_id, f.area_id, f.is_validated, f.is_deleted, f.physical_field_id,
           fa."name" AS irrisystem, fr."name" AS ia, fg."name" AS tsag
    FROM field f
    JOIN participant p        ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_area fa   ON fa.area_id = f.area_id
    LEFT JOIN field_region fr ON fr.region_id = f.region_id
    LEFT JOIN field_group fg  ON fg.group_id = f.group_id
    WHERE p.season_id = 3
)
SELECT * FROM pangasinan_fields_dry_crop_2025
ORDER BY unique_name, field_id;

-- PANG01 Dry Crop 2025 | season_id 3 | -> pangasinan/csv/pangasinan_field_diaries_dry_crop_2025_<timestamp>.csv  (one row per diary x fertilizer application)
WITH pangasinan_field_diaries_dry_crop_2025 AS (
    SELECT fd.field_diary_id, fd.harvest_date, fd.field_id, fd.straw_management_date, fd.planting_date,
           ffa.fertilizer_type_id, ffa.applied_date, ffa.applied_amount_kg, ffa.field_fertilizer_application_id,
           ct."name" AS crop
    FROM field_diary fd
    JOIN field f                               ON f.field_id = fd.field_id
    JOIN participant p                         ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_fertilizer_application ffa ON ffa.field_id = fd.field_id
    LEFT JOIN crop_type ct                     ON ct.crop_type_id = fd.crop_type_id
    WHERE p.season_id = 3
)
SELECT * FROM pangasinan_field_diaries_dry_crop_2025
ORDER BY field_id, applied_date;

-- PANG01 Dry Crop 2025 | season_id 3 | -> pangasinan/csv/pangasinan_field_photos_dry_crop_2025_<timestamp>.csv
WITH pangasinan_field_photos_dry_crop_2025 AS (
    SELECT fp.photo_id, fp.field_id, fp.latitude, fp.longitude, fp.date_time, fp.season_id, fp.is_deleted,
           pc.category, fprs.status
    FROM field_photo fp
    JOIN field_photo_review_status fprs ON fprs.field_photo_review_status_id = fp.field_photo_review_status_id
    LEFT JOIN photo_category pc         ON pc.photo_category_id = fp.photo_category_id
    WHERE fp.season_id = 3
)
SELECT * FROM pangasinan_field_photos_dry_crop_2025
ORDER BY photo_id;


-- ===================== PANG01 Wet Crop 2025 =====================
-- PANG01 Wet Crop 2025 | season_id 4 | -> pangasinan/csv/pangasinan_fields_wet_crop_2025_<timestamp>.csv
WITH pangasinan_fields_wet_crop_2025 AS (
    SELECT f.field_id, f.participant_id, f.unique_name, f.group_id,
           CASE                                                     -- boundary as WKT in EPSG:4326
               WHEN f.geojson IS NULL OR f.geojson !~* '^\s*(MULTI)?POLYGON' THEN NULL
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 1000000
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 3857), 4326))
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 180
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 32651), 4326))
               ELSE ST_AsText(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 4326))
           END AS geojson,
           f.tenurial_status, f.field_area_self_reported_sqm, f.field_area_from_geojson_sqm,
           f.region_id, f.area_id, f.is_validated, f.is_deleted, f.physical_field_id,
           fa."name" AS irrisystem, fr."name" AS ia, fg."name" AS tsag
    FROM field f
    JOIN participant p        ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_area fa   ON fa.area_id = f.area_id
    LEFT JOIN field_region fr ON fr.region_id = f.region_id
    LEFT JOIN field_group fg  ON fg.group_id = f.group_id
    WHERE p.season_id = 4
)
SELECT * FROM pangasinan_fields_wet_crop_2025
ORDER BY unique_name, field_id;

-- PANG01 Wet Crop 2025 | season_id 4 | -> pangasinan/csv/pangasinan_field_diaries_wet_crop_2025_<timestamp>.csv  (one row per diary x fertilizer application)
WITH pangasinan_field_diaries_wet_crop_2025 AS (
    SELECT fd.field_diary_id, fd.harvest_date, fd.field_id, fd.straw_management_date, fd.planting_date,
           ffa.fertilizer_type_id, ffa.applied_date, ffa.applied_amount_kg, ffa.field_fertilizer_application_id,
           ct."name" AS crop
    FROM field_diary fd
    JOIN field f                               ON f.field_id = fd.field_id
    JOIN participant p                         ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_fertilizer_application ffa ON ffa.field_id = fd.field_id
    LEFT JOIN crop_type ct                     ON ct.crop_type_id = fd.crop_type_id
    WHERE p.season_id = 4
)
SELECT * FROM pangasinan_field_diaries_wet_crop_2025
ORDER BY field_id, applied_date;

-- PANG01 Wet Crop 2025 | season_id 4 | -> pangasinan/csv/pangasinan_field_photos_wet_crop_2025_<timestamp>.csv
WITH pangasinan_field_photos_wet_crop_2025 AS (
    SELECT fp.photo_id, fp.field_id, fp.latitude, fp.longitude, fp.date_time, fp.season_id, fp.is_deleted,
           pc.category, fprs.status
    FROM field_photo fp
    JOIN field_photo_review_status fprs ON fprs.field_photo_review_status_id = fp.field_photo_review_status_id
    LEFT JOIN photo_category pc         ON pc.photo_category_id = fp.photo_category_id
    WHERE fp.season_id = 4
)
SELECT * FROM pangasinan_field_photos_wet_crop_2025
ORDER BY photo_id;


-- ===================== PANG01 Dry Crop 2026 =====================
-- PANG01 Dry Crop 2026 | season_id 10 | -> pangasinan/csv/pangasinan_fields_dry_crop_2026_<timestamp>.csv
WITH pangasinan_fields_dry_crop_2026 AS (
    SELECT f.field_id, f.participant_id, f.unique_name, f.group_id,
           CASE                                                     -- boundary as WKT in EPSG:4326
               WHEN f.geojson IS NULL OR f.geojson !~* '^\s*(MULTI)?POLYGON' THEN NULL
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 1000000
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 3857), 4326))
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 180
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 32651), 4326))
               ELSE ST_AsText(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 4326))
           END AS geojson,
           f.tenurial_status, f.field_area_self_reported_sqm, f.field_area_from_geojson_sqm,
           f.region_id, f.area_id, f.is_validated, f.is_deleted, f.physical_field_id,
           fa."name" AS irrisystem, fr."name" AS ia, fg."name" AS tsag
    FROM field f
    JOIN participant p        ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_area fa   ON fa.area_id = f.area_id
    LEFT JOIN field_region fr ON fr.region_id = f.region_id
    LEFT JOIN field_group fg  ON fg.group_id = f.group_id
    WHERE p.season_id = 10
)
SELECT * FROM pangasinan_fields_dry_crop_2026
ORDER BY unique_name, field_id;

-- PANG01 Dry Crop 2026 | season_id 10 | -> pangasinan/csv/pangasinan_field_diaries_dry_crop_2026_<timestamp>.csv  (one row per diary x fertilizer application)
WITH pangasinan_field_diaries_dry_crop_2026 AS (
    SELECT fd.field_diary_id, fd.harvest_date, fd.field_id, fd.straw_management_date, fd.planting_date,
           ffa.fertilizer_type_id, ffa.applied_date, ffa.applied_amount_kg, ffa.field_fertilizer_application_id,
           ct."name" AS crop
    FROM field_diary fd
    JOIN field f                               ON f.field_id = fd.field_id
    JOIN participant p                         ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_fertilizer_application ffa ON ffa.field_id = fd.field_id
    LEFT JOIN crop_type ct                     ON ct.crop_type_id = fd.crop_type_id
    WHERE p.season_id = 10
)
SELECT * FROM pangasinan_field_diaries_dry_crop_2026
ORDER BY field_id, applied_date;

-- PANG01 Dry Crop 2026 | season_id 10 | -> pangasinan/csv/pangasinan_field_photos_dry_crop_2026_<timestamp>.csv
WITH pangasinan_field_photos_dry_crop_2026 AS (
    SELECT fp.photo_id, fp.field_id, fp.latitude, fp.longitude, fp.date_time, fp.season_id, fp.is_deleted,
           pc.category, fprs.status
    FROM field_photo fp
    JOIN field_photo_review_status fprs ON fprs.field_photo_review_status_id = fp.field_photo_review_status_id
    LEFT JOIN photo_category pc         ON pc.photo_category_id = fp.photo_category_id
    WHERE fp.season_id = 10
)
SELECT * FROM pangasinan_field_photos_dry_crop_2026
ORDER BY photo_id;


-- ===================== CAGY01 Dry Crop 2026 =====================
-- CAGY01 Dry Crop 2026 | season_id 9 | -> cagayan/csv/cagayan_fields_dry_crop_2026_<timestamp>.csv
WITH cagayan_fields_dry_crop_2026 AS (
    SELECT f.field_id, f.participant_id, f.unique_name, f.group_id,
           CASE                                                     -- boundary as WKT in EPSG:4326
               WHEN f.geojson IS NULL OR f.geojson !~* '^\s*(MULTI)?POLYGON' THEN NULL
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 1000000
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 3857), 4326))
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 180
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 32651), 4326))
               ELSE ST_AsText(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 4326))
           END AS geojson,
           f.tenurial_status, f.field_area_self_reported_sqm, f.field_area_from_geojson_sqm,
           f.region_id, f.area_id, f.is_validated, f.is_deleted, f.physical_field_id,
           fa."name" AS irrisystem, fr."name" AS ia, fg."name" AS tsag
    FROM field f
    JOIN participant p        ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_area fa   ON fa.area_id = f.area_id
    LEFT JOIN field_region fr ON fr.region_id = f.region_id
    LEFT JOIN field_group fg  ON fg.group_id = f.group_id
    WHERE p.season_id = 9
)
SELECT * FROM cagayan_fields_dry_crop_2026
ORDER BY unique_name, field_id;

-- CAGY01 Dry Crop 2026 | season_id 9 | -> cagayan/csv/cagayan_field_diaries_dry_crop_2026_<timestamp>.csv  (one row per diary x fertilizer application)
WITH cagayan_field_diaries_dry_crop_2026 AS (
    SELECT fd.field_diary_id, fd.harvest_date, fd.field_id, fd.straw_management_date, fd.planting_date,
           ffa.fertilizer_type_id, ffa.applied_date, ffa.applied_amount_kg, ffa.field_fertilizer_application_id,
           ct."name" AS crop
    FROM field_diary fd
    JOIN field f                               ON f.field_id = fd.field_id
    JOIN participant p                         ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_fertilizer_application ffa ON ffa.field_id = fd.field_id
    LEFT JOIN crop_type ct                     ON ct.crop_type_id = fd.crop_type_id
    WHERE p.season_id = 9
)
SELECT * FROM cagayan_field_diaries_dry_crop_2026
ORDER BY field_id, applied_date;

-- CAGY01 Dry Crop 2026 | season_id 9 | -> cagayan/csv/cagayan_field_photos_dry_crop_2026_<timestamp>.csv
WITH cagayan_field_photos_dry_crop_2026 AS (
    SELECT fp.photo_id, fp.field_id, fp.latitude, fp.longitude, fp.date_time, fp.season_id, fp.is_deleted,
           pc.category, fprs.status
    FROM field_photo fp
    JOIN field_photo_review_status fprs ON fprs.field_photo_review_status_id = fp.field_photo_review_status_id
    LEFT JOIN photo_category pc         ON pc.photo_category_id = fp.photo_category_id
    WHERE fp.season_id = 9
)
SELECT * FROM cagayan_field_photos_dry_crop_2026
ORDER BY photo_id;


-- ===================== CAGY01 Wet Crop 2026 =====================
-- CAGY01 Wet Crop 2026 | season_id 43 | -> cagayan/csv/cagayan_fields_wet_crop_2026_<timestamp>.csv
WITH cagayan_fields_wet_crop_2026 AS (
    SELECT f.field_id, f.participant_id, f.unique_name, f.group_id,
           CASE                                                     -- boundary as WKT in EPSG:4326
               WHEN f.geojson IS NULL OR f.geojson !~* '^\s*(MULTI)?POLYGON' THEN NULL
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 1000000
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 3857), 4326))
               WHEN ST_XMax(ST_GeomFromText(f.geojson)) > 180
                    THEN ST_AsText(ST_Transform(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 32651), 4326))
               ELSE ST_AsText(ST_SetSRID(ST_Force2D(ST_GeomFromText(f.geojson)), 4326))
           END AS geojson,
           f.tenurial_status, f.field_area_self_reported_sqm, f.field_area_from_geojson_sqm,
           f.region_id, f.area_id, f.is_validated, f.is_deleted, f.physical_field_id,
           fa."name" AS irrisystem, fr."name" AS ia, fg."name" AS tsag
    FROM field f
    JOIN participant p        ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_area fa   ON fa.area_id = f.area_id
    LEFT JOIN field_region fr ON fr.region_id = f.region_id
    LEFT JOIN field_group fg  ON fg.group_id = f.group_id
    WHERE p.season_id = 43
)
SELECT * FROM cagayan_fields_wet_crop_2026
ORDER BY unique_name, field_id;

-- CAGY01 Wet Crop 2026 | season_id 43 | -> cagayan/csv/cagayan_field_diaries_wet_crop_2026_<timestamp>.csv  (one row per diary x fertilizer application)
WITH cagayan_field_diaries_wet_crop_2026 AS (
    SELECT fd.field_diary_id, fd.harvest_date, fd.field_id, fd.straw_management_date, fd.planting_date,
           ffa.fertilizer_type_id, ffa.applied_date, ffa.applied_amount_kg, ffa.field_fertilizer_application_id,
           ct."name" AS crop
    FROM field_diary fd
    JOIN field f                               ON f.field_id = fd.field_id
    JOIN participant p                         ON p.participant_id = f.participant_id AND p.is_deleted = false
    LEFT JOIN field_fertilizer_application ffa ON ffa.field_id = fd.field_id
    LEFT JOIN crop_type ct                     ON ct.crop_type_id = fd.crop_type_id
    WHERE p.season_id = 43
)
SELECT * FROM cagayan_field_diaries_wet_crop_2026
ORDER BY field_id, applied_date;

-- CAGY01 Wet Crop 2026 | season_id 43 | -> cagayan/csv/cagayan_field_photos_wet_crop_2026_<timestamp>.csv
WITH cagayan_field_photos_wet_crop_2026 AS (
    SELECT fp.photo_id, fp.field_id, fp.latitude, fp.longitude, fp.date_time, fp.season_id, fp.is_deleted,
           pc.category, fprs.status
    FROM field_photo fp
    JOIN field_photo_review_status fprs ON fprs.field_photo_review_status_id = fp.field_photo_review_status_id
    LEFT JOIN photo_category pc         ON pc.photo_category_id = fp.photo_category_id
    WHERE fp.season_id = 43
)
SELECT * FROM cagayan_field_photos_wet_crop_2026
ORDER BY photo_id;

