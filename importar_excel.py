import sqlite3
import pandas as pd
import os

# CONFIGURAÇÕES
ARQUIVO_EXCEL = "tabela_estoque_unificada.xlsx"
BANCO_DADOS = "dados_loja.db"
PASTA_IMAGENS = "IMAGENS"

print("="*40)
print("INICIANDO IMPORTAÇÃO DE PRODUTOS")
print("="*40)

if not os.path.exists(ARQUIVO_EXCEL):
    print(f"❌ ERRO: Arquivo Excel '{ARQUIVO_EXCEL}' não encontrado na pasta.")
    exit()

print(f"📖 Lendo planilha: {ARQUIVO_EXCEL}...")
df = pd.read_excel(ARQUIVO_EXCEL)

print("🧹 Tratando dados numéricos...")
if 'Margem Bruta (%)' in df.columns:
    df['Margem Bruta (%)'] = df['Margem Bruta (%)'].astype(str).str.replace('%', '').str.replace(',', '.').str.strip()
    df['Margem Bruta (%)'] = pd.to_numeric(df['Margem Bruta (%)'], errors='coerce').fillna(0.0)

colunas_financeiras = ['Seu Custo (Unit.)', 'Sugestão de Venda', 'Menor Venda Internet']
for col in colunas_financeiras:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)

if 'Qtd' in df.columns:
    df['Qtd'] = pd.to_numeric(df['Qtd'], errors='coerce').fillna(0).astype(int)

print(f"🔗 Conectando ao banco de dados: {BANCO_DADOS}...")
conn = sqlite3.connect(BANCO_DADOS)
cursor = conn.cursor()

# GARANTE A LIMPEZA: Apaga os produtos antigos para evitar duplicação ao reimportar
cursor.execute("DELETE FROM produtos;")
print("🗑️ Produtos antigos limpos com sucesso.")

print("🚀 Injetando produtos no banco de dados...")
produtos_inseridos = 0

for index, row in df.iterrows():
    codigo_interno = str(row['Categoria / Código']).strip()
    
    # NOME CORRIGIDO: Une o Código com a Descrição (Ex: LK8112 - Abridor de Vinho Elétrico)
    descricao = str(row['Descrição do Produto']).strip()
    nome = f"{codigo_interno} - {descricao}"
    
    estoque_atual = int(row['Qtd'])
    preco_custo = float(row['Seu Custo (Unit.)'])
    preco_venda = float(row['Sugestão de Venda'])
    preco_internet = float(row['Menor Venda Internet']) if 'Menor Venda Internet' in df.columns else 0.0
    margem = float(row['Margem Bruta (%)'])
    
    foto = ""
    if 'Foto' in df.columns and pd.notna(row['Foto']):
        foto = str(row['Foto']).strip()

    codigo_barras = ""
    fornecedor = ""
    estoque_minimo = 2

    cursor.execute("""
        INSERT INTO produtos 
        (codigo_interno, codigo_barras, nome, fornecedor, margem, 
         preco_venda, preco_internet, estoque_atual, preco_custo_medio, estoque_minimo, foto) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (codigo_interno, codigo_barras, nome, fornecedor, margem, 
          preco_venda, preco_internet, estoque_atual, preco_custo, estoque_minimo, foto))
    
    produtos_inseridos += 1

conn.commit()
conn.close()

print("="*40)
print("IMPORTAÇÃO CONCLUÍDA COM SUCESSO!")
print(f"✅ Produtos importados: {produtos_inseridos}")
print("="*40)