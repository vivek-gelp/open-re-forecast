# Plants, read from renewables-globe

This product does not keep its own plant registry. It reads plants from the globe's API and keeps only plant_id references.
Column names follow the globe's `data/schema/001_base.sql`: plant_id, source_id, source_ref, name, country_code (ISO3), state_code (ISO 3166-2), technology, status, capacity_ac_mw, capacity_dc_mwp, connection (ists|state|distribution), commissioned_year, geom, as_of.
Until that API exists, `layers/state_points` holds hand-picked cluster points.
