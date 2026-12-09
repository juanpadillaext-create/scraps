SELECT 
  COUNT(DISTINCT product_name) as total_nombres,
  COUNT(DISTINCT sku_id) as total_skus,
  COUNT(DISTINCT CASE WHEN EAN IS NOT NULL AND TRIM(EAN) != '' THEN EAN END) as eans_validos,
  MIN(registered_date) as min_fecha,
  MAX(registered_date) as max_fecha,
  COUNT(*) as total_filas
FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
WHERE country_code = 'CL'
  AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%');
