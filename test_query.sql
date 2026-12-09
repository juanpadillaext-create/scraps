SELECT DISTINCT franchise, vertical_type, category_partner
FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
WHERE country_code = 'CL'
  AND registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
LIMIT 10;
