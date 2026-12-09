SELECT 
    COUNT(DISTINCT EAN) as total_eans,
    COUNT(DISTINCT sku_id) as total_skus,
    SUM(confirmed_quantity) as total_unidades
FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
WHERE country_code = 'CL'
  AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%')
  AND registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 60 DAY)
  AND EAN IS NOT NULL
  AND TRIM(EAN) != '';
