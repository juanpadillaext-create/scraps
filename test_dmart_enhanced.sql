WITH darkstore AS (
  SELECT 
    TRIM(ean) AS ean_clean,
    ROUND(AVG(price), 0) AS precio_vigente_darkstore,
    COUNT(DISTINCT partner_id) AS darkstores_activas,
    TRUE AS es_activo
  FROM `peya-food-and-groceries.automated_tables_reports.info_darkstores_productosV2`
  WHERE country_name = 'Chile'
    AND is_active = TRUE
    AND ean IS NOT NULL AND TRIM(ean) != ''
  GROUP BY 1
),
ventas AS (
  SELECT 
    product_name AS Producto,
    COALESCE(ANY_VALUE(NULLIF(TRIM(EAN), '')), '') AS EAN,
    ANY_VALUE(sku_id) AS SKU_DMart,
    COALESCE(
      REGEXP_EXTRACT(product_name, r'(?i)\b(Royal Canin|Pro Plan|Purina One|Cat Chow|Dog Chow|Pedigree|Whiskas|Felix|Churu|Fellini|Fit Formula|Champion Dog|Champion Cat|Master Dog|Master Cat|Odour Buster|Easy Clean|Sanicat|Bravery|Acana|Orijen|Doc Kennedy|Brit|Nomade|Doko|Gati|Traper|Michi Love|Stay Happy|Poema|Bioline|Poesie|Wanpy|Taste of the Wild|Eukanuba|Hills|Hill\'s|Belcando|Leonardo|Nutrience|Applaws|Cesar|Sheba|Fancy Feast|Cannes|Wellness|Naturalistic|Vitakraft)\b'),
      'Otras Marcas'
    ) AS Marca,
    CASE 
      WHEN LOWER(product_name) LIKE '%gato%' OR LOWER(ANY_VALUE(level_two)) LIKE '%gato%' OR LOWER(ANY_VALUE(front_category_unified)) LIKE '%gato%' THEN 'Gatos'
      WHEN LOWER(product_name) LIKE '%perro%' OR LOWER(ANY_VALUE(level_two)) LIKE '%perro%' OR LOWER(ANY_VALUE(front_category_unified)) LIKE '%perro%' THEN 'Perros'
      ELSE 'Mascotas'
    END AS Animal,
    CASE 
      WHEN LOWER(product_name) LIKE '%arena%' OR LOWER(ANY_VALUE(level_three)) LIKE '%arena%' THEN 'Arena Sanitaria'
      WHEN LOWER(product_name) LIKE '%snack%' OR LOWER(product_name) LIKE '%churu%' OR LOWER(product_name) LIKE '%premio%' THEN 'Snacks'
      WHEN REGEXP_CONTAINS(LOWER(product_name), r'h[uú]med|pat[eé]|lata|pouch|sobre') THEN 'Húmedo'
      ELSE 'Seco'
    END AS Categoria,
    ROUND(MAX(peso_estimado_kg), 2) AS Peso_Kg,
    ROUND(AVG(unit_price_lc), 0) AS Precio_Historico,
    ROUND(AVG(CASE WHEN registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY) THEN unit_price_lc END), 0) AS Precio_14d,
    ROUND(AVG(unit_price_listed_lc), 0) AS Precio_Regular,
    SUM(confirmed_quantity) AS Unidades_Vendidas_Total,
    SUM(CASE WHEN registered_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY) THEN confirmed_quantity ELSE 0 END) AS Unidades_14d,
    COUNT(DISTINCT order_id) AS Ordenes_Total,
    MIN(registered_date) AS Primera_Venta,
    MAX(registered_date) AS Ultima_Venta
  FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
  WHERE country_code = 'CL'
    AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%')
  GROUP BY product_name
)
SELECT 
  v.Producto,
  v.EAN,
  v.SKU_DMart,
  v.Marca,
  v.Animal,
  v.Categoria,
  v.Peso_Kg,
  -- Precio vigente: prioriza precio en darkstore activa, luego promedio 14d, luego promedio histórico
  COALESCE(d.precio_vigente_darkstore, v.Precio_14d, v.Precio_Historico) AS Precio_DMart,
  v.Precio_Regular,
  COALESCE(d.es_activo, FALSE) AS Catalogo_Activo,
  COALESCE(d.darkstores_activas, 0) AS Darkstores_Activas,
  v.Unidades_Vendidas_Total,
  v.Unidades_14d,
  v.Ordenes_Total,
  v.Primera_Venta,
  v.Ultima_Venta
FROM ventas v
LEFT JOIN darkstore d
  ON LTRIM(v.EAN, '0') = LTRIM(d.ean_clean, '0')
ORDER BY v.Unidades_Vendidas_Total DESC;
