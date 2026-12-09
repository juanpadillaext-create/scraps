SELECT 
  product_name,
  CASE 
    WHEN REGEXP_CONTAINS(LOWER(product_name), r'arena|bentonita|silice|sanitari') THEN 'Arena Sanitaria'
    WHEN REGEXP_CONTAINS(LOWER(product_name), r'snack|churu|premio|galleta|golosina|tira\b|hueso|bistec|bocadit|stick|treat|masticable') THEN 'Snacks'
    WHEN REGEXP_CONTAINS(LOWER(product_name), r'h[uú]med|pat[eé]|lata|pouch|sobre|trocito|trozo|filet|salsa|guisado|sopa|mousse|terrina|estofado') 
         OR (peso_estimado_kg IS NOT NULL AND peso_estimado_kg <= 0.15 AND NOT REGEXP_CONTAINS(LOWER(product_name), r'snack|churu|premio|galleta|golosina|tira|hueso|stick|treat')) THEN 'Húmedo'
    ELSE 'Seco'
  END AS Categoria_Nueva
FROM `peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku`
WHERE country_code = 'CL'
  AND (category_partner = 'D-Mart' OR franchise = 'PedidosYa Market' OR partner_name LIKE '%PedidosYa Market%')
GROUP BY 1, 2
LIMIT 20;
