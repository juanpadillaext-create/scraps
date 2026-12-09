SELECT 
    EAN,
    sku_id,
    product_name,
    level_one,
    level_two,
    level_three,
    ROUND(AVG(unit_price_lc), 0) as precio_promedio,
    ROUND(MAX(unit_price_lc), 0) as precio_max,
    ROUND(MIN(unit_price_lc), 0) as precio_min,
    ROUND(AVG(unit_price_listed_lc), 0) as precio_lista_promedio,
    ROUND(AVG(peso_estimado_kg), 2) as peso_estimado_kg,
    SUM(confirmed_quantity) as total_unidades_vendidas,
    COUNT(DISTINCT order_id) as total_ordenes,
    MAX(registered_date) as ultima_fecha_orden
FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
WHERE country_code = 'CL'
  AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%')
  AND registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
  AND EAN IS NOT NULL
  AND TRIM(EAN) != ''
GROUP BY 1, 2, 3, 4, 5, 6
ORDER BY total_unidades_vendidas DESC
LIMIT 15;
