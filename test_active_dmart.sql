SELECT 
  COUNT(DISTINCT ean) as eans_activos,
  COUNT(DISTINCT sku) as skus_activos,
  COUNT(DISTINCT product_name) as productos_activos
FROM `peya-food-and-groceries.automated_tables_reports.info_darkstores_productosV2`
WHERE country_name = 'Chile'
  AND is_active = TRUE
  AND (
    LOWER(category) LIKE '%pet%' 
    OR LOWER(section_name) LIKE '%mascota%' 
    OR LOWER(section_name) LIKE '%perro%' 
    OR LOWER(section_name) LIKE '%gato%'
    OR LOWER(product_name) LIKE '%perro%'
    OR LOWER(product_name) LIKE '%gato%'
  );
