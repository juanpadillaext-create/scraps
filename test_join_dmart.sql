WITH ventas AS (
  SELECT 
    TRIM(EAN) AS ean,
    product_name,
    ANY_VALUE(sku_id) AS sku_id,
    ROUND(AVG(unit_price_lc), 0) AS precio_promedio_historico,
    SUM(confirmed_quantity) AS unidades_vendidas_total,
    SUM(CASE WHEN registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY) THEN confirmed_quantity ELSE 0 END) AS unidades_14d,
    COUNT(DISTINCT order_id) AS ordenes_total,
    MAX(registered_date) AS ultima_venta
  FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
  WHERE country_code = 'CL'
    AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%')
  GROUP BY 1, 2
),
activos AS (
  SELECT 
    TRIM(ean) AS ean,
    product_name,
    ANY_VALUE(sku) AS sku,
    ROUND(AVG(price), 0) AS precio_vigente_activo,
    LOGICAL_OR(is_active) AS is_active,
    COUNT(DISTINCT partner_id) AS darkstores_activas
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
    )
  GROUP BY 1, 2
)
SELECT 
  COALESCE(a.product_name, v.product_name) AS Producto,
  COALESCE(NULLIF(TRIM(a.ean), ''), NULLIF(TRIM(v.ean), ''), '') AS EAN,
  COALESCE(a.sku, CAST(v.sku_id AS STRING)) AS SKU_DMart,
  a.precio_vigente_activo AS Precio_Vigente,
  v.precio_promedio_historico AS Precio_Promedio_Historico,
  COALESCE(a.is_active, FALSE) AS Catalogo_Activo,
  COALESCE(a.darkstores_activas, 0) AS Darkstores_Activas,
  COALESCE(v.unidades_vendidas_total, 0) AS Unidades_Vendidas_Total,
  COALESCE(v.unidades_14d, 0) AS Unidades_14d,
  v.ultima_venta AS Ultima_Venta
FROM activos a
FULL OUTER JOIN ventas v
  ON (a.ean = v.ean AND a.ean IS NOT NULL AND a.ean != '') 
  OR (LOWER(TRIM(a.product_name)) = LOWER(TRIM(v.product_name)))
LIMIT 20;
