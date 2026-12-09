-- Catálogo Consolidado D-Mart Pets Chile (a nivel Producto / EAN)
WITH base AS (
  SELECT 
    REGEXP_REPLACE(LTRIM(TRIM(EAN), '0'), r'\.0$', '') AS ean_clean,
    TRIM(EAN) AS ean_raw,
    ANY_VALUE(sku_id) AS sku_id,
    product_name,
    CASE 
      WHEN LOWER(product_name) LIKE '%gato%' OR LOWER(level_two) LIKE '%gato%' OR LOWER(front_category_unified) LIKE '%gato%' THEN 'Gatos'
      WHEN LOWER(product_name) LIKE '%perro%' OR LOWER(level_two) LIKE '%perro%' OR LOWER(front_category_unified) LIKE '%perro%' THEN 'Perros'
      ELSE 'Mascotas'
    END AS animal,
    CASE 
      WHEN LOWER(product_name) LIKE '%arena%' OR LOWER(level_three) LIKE '%arena%' THEN 'Arena Sanitaria'
      WHEN LOWER(product_name) LIKE '%snack%' OR LOWER(product_name) LIKE '%churu%' OR LOWER(product_name) LIKE '%premio%' THEN 'Snacks'
      WHEN LOWER(product_name) LIKE '%h[uú]med%' OR LOWER(product_name) LIKE '%lata%' OR LOWER(product_name) LIKE '%pouch%' OR LOWER(product_name) LIKE '%sobre%' THEN 'Húmedo'
      ELSE 'Seco'
    END AS categoria,
    ROUND(MAX(peso_estimado_kg), 2) AS peso_kg,
    ROUND(AVG(unit_price_lc), 0) AS precio_dmart,
    ROUND(AVG(unit_price_listed_lc), 0) AS precio_regular,
    SUM(confirmed_quantity) AS unidades_vendidas_60d,
    COUNT(DISTINCT order_id) AS ordenes_60d,
    MAX(registered_date) AS ultima_venta
  FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
  WHERE country_code = 'CL'
    AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%')
    AND registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 60 DAY)
    AND EAN IS NOT NULL
    AND TRIM(EAN) != ''
  GROUP BY ean_clean, ean_raw, product_name, animal, categoria
)
SELECT 
  ean_raw AS EAN,
  CAST(sku_id AS STRING) AS SKU_DMart,
  product_name AS Producto,
  COALESCE(
    REGEXP_EXTRACT(product_name, r'(?i)\b(Royal Canin|Pro Plan|Purina One|Cat Chow|Dog Chow|Pedigree|Whiskas|Felix|Churu|Fellini|Fit Formula|Champion Dog|Champion Cat|Master Dog|Master Cat|Odour Buster|Easy Clean|Sanicat|Bravery|Acana|Orijen|Doc Kennedy|Brit|Nomade|Doko|Gati|Traper|Michi Love|Stay Happy|Poema|Bioline|Poesie|Wanpy)\b'),
    'Otras Marcas'
  ) AS Marca,
  animal AS Animal,
  categoria AS Categoria,
  peso_kg AS Peso_Kg,
  CAST(precio_dmart AS INT64) AS Precio_DMart,
  CAST(precio_regular AS INT64) AS Precio_Regular,
  unidades_vendidas_60d AS Unidades_Vendidas_60d,
  ordenes_60d AS Ordenes_60d,
  ultima_venta AS Ultima_Venta
FROM base
ORDER BY unidades_vendidas_60d DESC;
