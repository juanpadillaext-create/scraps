SELECT 
  partner_name,
  category,
  section_name,
  is_active,
  COUNT(DISTINCT sku) as skus,
  COUNT(DISTINCT ean) as eans
FROM `peya-food-and-groceries.automated_tables_reports.info_darkstores_productosV2`
WHERE country_name = 'Chile'
  AND (
    LOWER(category) LIKE '%mascota%' 
    OR LOWER(section_name) LIKE '%mascota%' 
    OR LOWER(section_name) LIKE '%perro%' 
    OR LOWER(section_name) LIKE '%gato%'
  )
GROUP BY 1, 2, 3, 4
LIMIT 20;
