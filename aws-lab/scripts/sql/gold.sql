-- Consultas sobre as tabelas gold criadas pelo crawler (evidência 5).
SELECT category, revenue FROM receita_por_categoria ORDER BY category;
SELECT category, visualizacoes, carrinhos, compras, receita, taxa_conversao_pct
FROM funil_por_categoria ORDER BY taxa_conversao_pct DESC;
