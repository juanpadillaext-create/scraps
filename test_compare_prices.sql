WITH darkstore AS (
  SELECT 
    TRIM(ean) as ean_clean,
    ROUND(AVG(price), 0) as precio_darkstore_activo,
    COUNT(DISTINCT partner_id) as tiendas_activas
  FROM `peya-food-and-groceries.automated_tables_reports.info_darkstores_productosV2`
  WHERE country_name = 'Chile'
    AND is_active = TRUE
    AND ean IS NOT NULL AND TRIM(ean) != ''
  GROUP BY 1
),
ventas AS (
  SELECT 
    product_name,
    ANY_VALUE(TRIM(EAN)) as ean,
    ROUND(AVG(unit_price_lc), 0) as precio_historico,
    ROUND(AVG(CASE WHEN registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY) THEN unit_price_lc END), 0) as precio_14d,
    SUM(confirmed_quantity) as total_unidades,
    SUM(CASE WHEN registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY) THEN confirmed_quantity ELSE 0 END) as unidades_14d,
    MAX(registered_date) as ultima_venta
  FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
  WHERE country_code = 'CL'
    AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%')
  GROUP BY product_name
)
SELECT 
  v.product_name,
  v.ean,
  v.precio_historico,
  v.precio_14d,
  d.precio_darkstore_activo,
  d.tiendas_activas,
  v.total_unidades,
  v.unidades_14d,
  v.ultima_venta
FROM ventas v
LEFT JOIN darkstore d
  ON LTRIM(v.ean, '0') = LTRIM(d.ean_clean, '0')
ORDER BY v.total_unidades DESC
LIMIT 15;
