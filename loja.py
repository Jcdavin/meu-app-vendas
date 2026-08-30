import streamlit as st
import sqlite3
import pandas as pd
import os
import urllib.parse
from datetime import datetime, timedelta

# ==========================================
# CONFIGURAÇÃO INICIAL DA PÁGINA
# ==========================================
st.set_page_config(page_title="J&R Imports - Gestão", page_icon="📱", layout="centered")

# Garante que a pasta IMAGENS existe
if not os.path.exists("IMAGENS"):
    os.makedirs("IMAGENS")

# ==========================================
# INICIALIZAÇÃO DO BANCO DE DADOS
# ==========================================
def get_conexao():
    return sqlite3.connect("dados_loja.db", check_same_thread=False)

def inicializar_banco():
    conn = get_conexao()
    cursor = conn.cursor()
    
    # Clientes
    cursor.execute('''CREATE TABLE IF NOT EXISTS clientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT, whatsapp TEXT, 
        telefone TEXT, cpf TEXT, endereco TEXT, numero TEXT)''')
    for col in ['whatsapp', 'telefone', 'cpf', 'endereco', 'numero']:
        try: cursor.execute(f"ALTER TABLE clientes ADD COLUMN {col} TEXT")
        except: pass
    
    # Fornecedores
    cursor.execute('''CREATE TABLE IF NOT EXISTS fornecedores (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nome_empresa TEXT, contatos TEXT,
        endereco TEXT, shopping TEXT, box_numero TEXT, complemento TEXT)''')
    for col in ['contatos', 'shopping', 'box_numero', 'complemento', 'endereco']:
        try: cursor.execute(f"ALTER TABLE fornecedores ADD COLUMN {col} TEXT")
        except: pass

    # Produtos
    cursor.execute('''CREATE TABLE IF NOT EXISTS produtos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, codigo_interno TEXT, codigo_barras TEXT,
        nome TEXT, fornecedor TEXT, margem REAL, preco_custo_medio REAL DEFAULT 0,
        preco_venda REAL DEFAULT 0, preco_anterior REAL DEFAULT 0, preco_internet REAL DEFAULT 0, 
        estoque_atual INTEGER DEFAULT 0, estoque_minimo INTEGER DEFAULT 2, foto TEXT)''')
    
    for col, tipo in [('estoque_minimo', 'INTEGER DEFAULT 2'), ('fornecedor', 'TEXT'), 
                      ('foto', 'TEXT'), ('preco_internet', 'REAL DEFAULT 0'), 
                      ('codigo_barras', 'TEXT'), ('preco_anterior', 'REAL DEFAULT 0'),
                      ('preco_custo_medio', 'REAL DEFAULT 0')]:
        try: cursor.execute(f"ALTER TABLE produtos ADD COLUMN {col} {tipo}")
        except: pass
    
    # Compras e Despesas
    cursor.execute('''CREATE TABLE IF NOT EXISTS compras (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fornecedor TEXT, produto_id INTEGER,
        quantidade INTEGER, custo_bruto REAL, despesa_proporcional REAL, data_compra TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS despesas_viagem (
        id INTEGER PRIMARY KEY AUTOINCREMENT, descricao TEXT, valor REAL, data_despesa TEXT)''')
    
    # Crediário
    cursor.execute('''CREATE TABLE IF NOT EXISTS crediario (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nome_cliente TEXT, tipo_movimento TEXT, 
        valor REAL, forma_pagamento TEXT, data_movimento TEXT, serial_imei TEXT)''')
    for col in ['data_movimento', 'serial_imei']:
        try: cursor.execute(f"ALTER TABLE crediario ADD COLUMN {col} {tipo}")
        except: pass

    # Configurações
    cursor.execute('''CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)''')
    cursor.execute("SELECT valor FROM configuracoes WHERE chave='senha_pin'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO configuracoes (chave, valor) VALUES ('senha_pin', '1234')")

    conn.commit()
    conn.close()

inicializar_banco()

# ==========================================
# VARIÁVEIS DE SESSÃO
# ==========================================
if 'logged_in' not in st.session_state: st.session_state.logged_in = False
if 'carrinho_venda' not in st.session_state: st.session_state.carrinho_venda = []
if 'lote_compras' not in st.session_state: st.session_state.lote_compras = []

# ==========================================
# TELA DE LOGIN
# ==========================================
if not st.session_state.logged_in:
    st.markdown("<h1 style='text-align: center; color: #00e5ff;'>J<span style='color: #ffab00;'>&</span>R IMPORTS</h1>", unsafe_allow_html=True)
    st.markdown("<h4 style='text-align: center;'>Acesso Restrito ao Caixa</h4>", unsafe_allow_html=True)
    
    with st.form("login_form"):
        pin = st.text_input("Digite a Senha PIN (Ex: 1234)", type="password")
        submit = st.form_submit_button("🔓 Desbloquear Sistema", use_container_width=True)
        
        if submit:
            conn = get_conexao()
            senha_cadastrada = conn.execute("SELECT valor FROM configuracoes WHERE chave='senha_pin'").fetchone()[0]
            conn.close()
            
            if pin == senha_cadastrada:
                st.session_state.logged_in = True
                st.rerun()
            else:
                st.error("❌ Senha incorreta! Tente novamente.")
    st.stop()

# ==========================================
# MENU LATERAL (SIDEBAR)
# ==========================================
st.sidebar.title("📱 J&R Imports")
menu = st.sidebar.radio("Navegação", [
    "🛒 Ponto de Venda (PDV)", 
    "🖥️ Catálogo de Produtos",
    "📦 Cadastro de Produtos",
    "🚚 Entrada de Mercadoria", 
    "👥 Clientes", 
    "🏢 Fornecedores", 
    "📓 Crediário", 
    "🎨 Jornal de Ofertas",
    "📊 Relatórios & Curva ABC", 
    "⚙️ Configurações"
])
st.sidebar.markdown("---")
st.sidebar.caption("By J&R Imports & Dev")

if st.sidebar.button("Sair do Sistema"):
    st.session_state.logged_in = False
    st.rerun()

# ==========================================
# MÓDULOS DO SISTEMA
# ==========================================

# --- PONTO DE VENDA (PDV) ---
if menu == "🛒 Ponto de Venda (PDV)":
    st.header("🛒 Ponto de Venda (PDV)")
    
    conn = get_conexao()
    clientes = ["Cliente Geral"] + [c[0] for c in conn.execute("SELECT nome FROM clientes ORDER BY nome").fetchall()]
    produtos_db = pd.read_sql_query("SELECT id, codigo_interno, nome, preco_venda, margem, preco_custo_medio, estoque_atual, foto FROM produtos ORDER BY nome", conn)
    conn.close()

    col1, col2 = st.columns([2, 1])
    with col1:
        cliente_selecionado = st.selectbox("Cliente (Deixe Geral se for à vista)", clientes)
        
        produtos_opcoes = []
        for _, p in produtos_db.iterrows():
            preco_base = p['preco_venda'] if p['preco_venda'] > 0 else (p['preco_custo_medio'] + (p['preco_custo_medio'] * (p['margem']/100)))
            produtos_opcoes.append(f"{p['id']} | {p['nome']} (Estq: {p['estoque_atual']}) - R$ {preco_base:.2f}")
            
        produto_selecionado = st.selectbox("Selecione o Produto", [""] + produtos_opcoes)
        
        c1, c2 = st.columns(2)
        qtd = c1.number_input("Quantidade", min_value=1, value=1)
        desconto = c2.number_input("Desconto no Item (R$)", min_value=0.0, value=0.0, step=1.0)
        
        if st.button("➕ Adicionar ao Carrinho", use_container_width=True):
            if produto_selecionado:
                p_id = int(produto_selecionado.split(" | ")[0])
                p_data = produtos_db[produtos_db['id'] == p_id].iloc[0]
                
                if qtd > p_data['estoque_atual']:
                    st.error(f"Estoque insuficiente! Disponível: {p_data['estoque_atual']}")
                else:
                    preco_tabela = p_data['preco_venda'] if p_data['preco_venda'] > 0 else (p_data['preco_custo_medio'] + (p_data['preco_custo_medio'] * (p['margem']/100)))
                    preco_final = max(0.0, preco_tabela - desconto)
                    
                    st.session_state.carrinho_venda.append({
                        "produto_id": p_id, "codigo": p_data['codigo_interno'],
                        "nome": p_data['nome'], "quantidade": qtd,
                        "unitario_tabela": preco_tabela, "desconto": desconto,
                        "subtotal": preco_final * qtd
                    })
                    st.success(f"{p_data['nome']} adicionado!")
                    st.rerun()

    with col2:
        st.subheader("Carrinho")
        total_venda = 0.0
        if st.session_state.carrinho_venda:
            df_carrinho = pd.DataFrame(st.session_state.carrinho_venda)
            total_venda = df_carrinho['subtotal'].sum()
            st.dataframe(df_carrinho[['quantidade', 'nome', 'subtotal']], use_container_width=True, hide_index=True)
            
            if st.button("Limpar Carrinho", type="secondary"):
                st.session_state.carrinho_venda.clear()
                st.rerun()
        else:
            st.info("Carrinho vazio.")
            
        st.markdown(f"### Total: R$ {total_venda:.2f}")

    st.markdown("---")
    st.subheader("Finalizar Venda")
    serial = st.text_input("📱 Nº de Série / IMEI (Opcional para Garantia)")
    
    col_pgto = st.columns(5)
    formas = ["Dinheiro", "Pix", "Cartão", "Crediário", "Brinde"]
    
    for i, forma in enumerate(formas):
        if col_pgto[i].button(forma, use_container_width=True):
            if not st.session_state.carrinho_venda:
                st.warning("O carrinho está vazio!")
            elif forma == "Crediário" and cliente_selecionado == "Cliente Geral":
                st.error("Selecione um cliente cadastrado para vender no Crediário!")
            else:
                conn = get_conexao()
                cursor = conn.cursor()
                data_hoje = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                for item in st.session_state.carrinho_venda:
                    cursor.execute("UPDATE produtos SET estoque_atual = estoque_atual - ? WHERE id = ?", (item["quantidade"], item["produto_id"]))
                
                if forma == "Crediário":
                    cursor.execute("INSERT INTO crediario (nome_cliente, tipo_movimento, valor, forma_pagamento, data_movimento, serial_imei) VALUES (?, 'COMPRA', ?, 'Crediário', ?, ?)", 
                                   (cliente_selecionado, total_venda, data_hoje, serial))
                
                conn.commit()
                conn.close()
                
                cupom = f"🛍️ *J&R IMPORTS - COMPROVANTE* 🛍️\n👤 Cliente: {cliente_selecionado}\n💳 Pgto: {forma}\n"
                if serial: cupom += f"📱 IMEI: {serial}\n"
                cupom += "--------------------------\n"
                for item in st.session_state.carrinho_venda:
                    cupom += f"• {item['quantidade']}x {item['nome']} - R$ {item['subtotal']:.2f}\n"
                cupom += "--------------------------\n"
                cupom += f"💰 *TOTAL: R$ {total_venda:.2f}*"
                
                st.session_state.carrinho_venda.clear()
                st.success(f"Venda finalizada com {forma}!")
                st.code(cupom, language="markdown")

# --- CATÁLOGO DE PRODUTOS (Vitrine limpa para o Cliente) ---
elif menu == "🖥️ Catálogo de Produtos":
    st.header("🖥️ Catálogo de Produtos (Vitrine)")
    st.caption("Apresentação profissional para clientes na loja física.")
    
    conn = get_conexao()
    df_catalogo = pd.read_sql_query("SELECT id, nome, preco_venda, preco_anterior, estoque_atual, foto FROM produtos ORDER BY nome", conn)
    conn.close()
    
    if df_catalogo.empty:
        st.info("Nenhum produto cadastrado ou importado ainda.")
    else:
        busca_cat = st.text_input("🔍 Buscar Produto para Apresentar ao Cliente")
        if busca_cat:
            df_catalogo = df_catalogo[df_catalogo['nome'].str.contains(busca_cat, case=False, na=False)]
            
        lista_nomes = df_catalogo['nome'].tolist()
        escolha_prod = st.selectbox("Selecione o produto para ver detalhes", [""] + lista_nomes)
        
        if escolha_prod:
            prod_info = df_catalogo[df_catalogo['nome'] == escolha_prod].iloc[0]
            
            col_foto, col_detalhes = st.columns([1, 1])
            
            with col_foto:
                foto_arquivo = prod_info['foto']
                if foto_arquivo and str(foto_arquivo).strip() != "" and str(foto_arquivo).lower() != "nan":
                    caminho_img = os.path.join("IMAGENS", foto_arquivo)
                    if os.path.exists(caminho_img):
                        st.image(caminho_img, width=280)
                    else:
                        st.warning(f"⚠️ Arquivo '{foto_arquivo}' não encontrado na pasta IMAGENS.")
                else:
                    st.info("📷 Sem foto cadastrada para este produto.")
                    
            with col_detalhes:
                st.markdown(f"### {prod_info['nome']}")
                st.markdown("---")
                
                preco_atual = prod_info['preco_venda'] if prod_info['preco_venda'] > 0 else 0.0
                preco_antigo = prod_info['preco_anterior'] if pd.notna(prod_info['preco_anterior']) else 0.0
                
                if preco_antigo > 0 and preco_antigo != preco_atual:
                    st.markdown(f"De: ~~R$ {preco_antigo:.2f}~~")
                    st.markdown(f"### ⚡ **POR: R$ {preco_atual:.2f}**")
                else:
                    st.markdown(f"### 💲 Preço: **R$ {preco_atual:.2f}**")
                
                if prod_info['estoque_atual'] > 0:
                    st.success(f"📦 Disponível em Estoque: {prod_info['estoque_atual']} unidades")
                else:
                    st.error("❌ Produto Indisponível no Estoque no Momento")
                    
                st.markdown("---")
                if st.button("🛒 Adicionar ao PDV / Vender", type="primary", use_container_width=True):
                    st.info("Vá para o menu 'Ponto de Venda (PDV)' para finalizar o atendimento deste item.")

# --- CADASTRO DE PRODUTOS ---
elif menu == "📦 Cadastro de Produtos":
    aba1, aba2, aba3 = st.tabs(["📋 Lista de Produtos", "➕ Novo Produto", "✏️ Editar / Excluir"])
    
    conn = get_conexao()
    df_produtos = pd.read_sql_query("SELECT * FROM produtos ORDER BY nome", conn)
    fornecedores = [f[0] for f in conn.execute("SELECT nome_empresa FROM fornecedores ORDER BY nome_empresa").fetchall()]
    conn.close()

    with aba1:
        st.subheader("Gerenciamento Geral de Produtos")
        busca = st.text_input("🔍 Filtrar por Nome, Código ou Cód. Barras")
        if busca:
            df_produtos = df_produtos[df_produtos['nome'].str.contains(busca, case=False, na=False) | 
                                      df_produtos['codigo_interno'].str.contains(busca, case=False, na=False) | 
                                      df_produtos['codigo_barras'].str.contains(busca, case=False, na=False)]
        
        df_exibicao = df_produtos[['id', 'codigo_interno', 'codigo_barras', 'nome', 'fornecedor', 'estoque_atual', 'preco_custo_medio', 'preco_venda', 'preco_internet', 'foto']].copy()
        st.dataframe(df_exibicao, use_container_width=True, hide_index=True)

    with aba2:
        st.subheader("Cadastrar Novo Produto")
        
        with st.expander("🌐 Pesquisar Preço na Internet (Auxiliar)"):
            termo_pesquisa = st.text_input("Digite o modelo ou código de barras para pesquisar na web", key="pesq_novo")
            if termo_pesquisa:
                url_google = f"https://www.google.com/search?q={urllib.parse.quote(termo_pesquisa)}"
                st.markdown(f"🔗 [Clique aqui para abrir a pesquisa de preço no Google Shopping]({url_google})", unsafe_allow_html=True)

        with st.form("form_novo_produto"):
            col1, col2 = st.columns(2)
            
            if df_produtos.empty:
                prox_cod = 1
            else:
                codigos_num = pd.to_numeric(df_produtos['codigo_interno'], errors='coerce')
                prox_cod = int(codigos_num.max() + 1) if pd.notna(codigos_num.max()) else 1
            
            c_cod = col1.text_input("Código Interno", value=str(prox_cod))
            c_barras = col2.text_input("Código de Barras")
            c_nome = st.text_input("Nome do Produto*")
            c_fornecedor = st.selectbox("Fornecedor Padrão", [""] + fornecedores)
            
            c3, c4, c5, c6, c7 = st.columns(5)
            c_custo = c3.number_input("Preço Custo (R$)", min_value=0.0, step=1.0)
            c_margem = c4.number_input("Margem (%)", min_value=0.0, step=1.0)
            c_preco_fixo = c5.number_input("Preço Venda (R$)", min_value=0.0, step=1.0)
            c_internet = c6.number_input("Preço Internet (R$)", min_value=0.0, step=1.0)
            c_est_min = c7.number_input("Estoque Mín.", min_value=1, value=2)
            
            salvar_novo = st.form_submit_button("Salvar Novo Produto", type="primary")
            
        arquivo_foto_novo = st.file_uploader("📷 Escolher Foto do Produto (PNG ou JPG)", type=["png", "jpg", "jpeg"], key="up_novo")
            
        if salvar_novo:
            if not c_nome:
                st.error("O nome do produto é obrigatório!")
            else:
                nome_foto_salva = ""
                if arquivo_foto_novo is not None:
                    ext = arquivo_foto_novo.name.split(".")[-1]
                    nome_foto_salva = f"prod_{c_cod.replace('/', '_')}.{ext}"
                    caminho_completo = os.path.join("IMAGENS", nome_foto_salva)
                    with open(caminho_completo, "wb") as f:
                        f.write(arquivo_foto_novo.getbuffer())
                
                conn = get_conexao()
                conn.execute("""INSERT INTO produtos (codigo_interno, codigo_barras, nome, fornecedor, margem, preco_custo_medio, preco_venda, preco_anterior, preco_internet, estoque_atual, estoque_minimo, foto) 
                                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 0, ?, ?)""", 
                             (c_cod, c_barras, c_nome, c_fornecedor, c_margem, c_custo, c_preco_fixo, c_internet, c_est_min, nome_foto_salva))
                conn.commit()
                conn.close()
                st.success("Produto cadastrado com sucesso!")
                st.rerun()

    with aba3:
        st.subheader("Editar ou Excluir Produto Existente")
        if df_produtos.empty:
            st.info("Nenhum produto cadastrado.")
        else:
            lista_edicao = [f"{row['id']} | {row['nome']}" for _, row in df_produtos.iterrows()]
            prod_escolhido = st.selectbox("Selecione o Produto para Alterar", [""] + lista_edicao)
            
            if prod_escolhido:
                p_id = int(prod_escolhido.split(" | ")[0])
                p_dados = df_produtos[df_produtos['id'] == p_id].iloc[0]
                
                st.info(f"⚠️ Código Interno: **{p_dados['codigo_interno']}** (Fixo)")
                
                with st.expander("🌐 Pesquisar Preço na Internet (Auxiliar)"):
                    termo_pesq_ed = st.text_input("Consulta web para este produto", value=str(p_dados['nome']), key="pesq_edit")
                    if termo_pesq_ed:
                        url_google_ed = f"https://www.google.com/search?q={urllib.parse.quote(termo_pesq_ed)}"
                        st.markdown(f"🔗 [Clique aqui para abrir a pesquisa de preço no Google Shopping]({url_google_ed})", unsafe_allow_html=True)

                if pd.notna(p_dados['foto']) and str(p_dados['foto']).strip() != "":
                    img_path = os.path.join("IMAGENS", str(p_dados['foto']))
                    if os.path.exists(img_path):
                        st.image(img_path, width=150, caption="Foto Atual")
                
                with st.form("form_edicao"):
                    e_barras = st.text_input("Código de Barras", value=str(p_dados['codigo_barras']) if pd.notna(p_dados['codigo_barras']) else "")
                    e_nome = st.text_input("Nome do Produto", value=str(p_dados['nome']))
                    
                    idx_forn = 0
                    if p_dados['fornecedor'] in fornecedores:
                        idx_forn = fornecedores.index(p_dados['fornecedor']) + 1
                    e_fornecedor = st.selectbox("Fornecedor", [""] + fornecedores, index=idx_forn)
                    
                    ec1, ec2, ec3, ec4, ec5 = st.columns(5)
                    e_custo = ec1.number_input("Preço Custo (R$)", min_value=0.0, value=float(p_dados['preco_custo_medio']), step=1.0)
                    e_margem = ec2.number_input("Margem (%)", min_value=0.0, value=float(p_dados['margem']), step=1.0)
                    e_preco = ec3.number_input("Preço Venda Principal (R$)", min_value=0.0, value=float(p_dados['preco_venda']), step=1.0)
                    e_internet = ec4.number_input("Preço Internet (R$)", min_value=0.0, value=float(p_dados['preco_internet']), step=1.0)
                    e_estoque = ec5.number_input("Estoque Atual", min_value=0, value=int(p_dados['estoque_atual']))
                    
                    col_salvar, col_excluir = st.columns(2)
                    salvar_alt = col_salvar.form_submit_button("💾 Salvar Alterações", type="primary")
                    excluir_prod = col_excluir.form_submit_button("🗑️ Excluir Produto", type="secondary")
                    
                arquivo_foto_edit = st.file_uploader("📷 Substituir Foto (Opcional)", type=["png", "jpg", "jpeg"], key="up_edit")

                if salvar_alt:
                    nome_foto_final = p_dados['foto']
                    if arquivo_foto_edit is not None:
                        ext = arquivo_foto_edit.name.split(".")[-1]
                        nome_foto_final = f"prod_{str(p_dados['codigo_interno']).replace('/', '_')}.{ext}"
                        caminho_completo = os.path.join("IMAGENS", nome_foto_final)
                        with open(caminho_completo, "wb") as f:
                            f.write(arquivo_foto_edit.getbuffer())

                    # Se o preço de venda mudou, guarda o anterior para o 'De / Por'
                    preco_antigo_salvo = p_dados['preco_anterior']
                    if float(e_preco) != float(p_dados['preco_venda']):
                        preco_antigo_salvo = float(p_dados['preco_venda'])

                    conn = get_conexao()
                    conn.execute("""UPDATE produtos SET codigo_barras=?, nome=?, fornecedor=?, margem=?, preco_custo_medio=?, preco_venda=?, preco_anterior=?, preco_internet=?, estoque_atual=?, foto=? WHERE id=?""",
                                 (e_barras, e_nome, e_fornecedor, e_margem, e_custo, e_preco, preco_antigo_salvo, e_internet, e_estoque, nome_foto_final, p_id))
                    conn.commit()
                    conn.close()
                    st.success("Alterações salvas com sucesso!")
                    st.rerun()
                    
                if excluir_prod:
                    conn = get_conexao()
                    conn.execute("DELETE FROM produtos WHERE id=?", (p_id,))
                    conn.commit()
                    conn.close()
                    st.warning("Produto excluído do sistema!")
                    st.rerun()

# --- ENTRADA DE MERCADORIA ---
elif menu == "🚚 Entrada de Mercadoria":
    st.header("Entrada de Mercadoria em Lote")
    
    conn = get_conexao()
    fornecedores = [f[0] for f in conn.execute("SELECT nome_empresa FROM fornecedores ORDER BY nome_empresa").fetchall()]
    conn.close()

    despesa = st.number_input("1. Despesas da Viagem/Frete (R$)", min_value=0.0, step=10.0)
    forn_selecionado = st.selectbox("2. Selecione o Fornecedor", [""] + fornecedores)
    
    if forn_selecionado:
        conn = get_conexao()
        produtos_forn = pd.read_sql_query(f"SELECT id, nome, preco_venda, margem, preco_custo_medio, estoque_atual FROM produtos WHERE fornecedor='{forn_selecionado}'", conn)
        conn.close()
        
        prod_opcoes = [f"{row['id']} - {row['nome']}" for _, row in produtos_forn.iterrows()]
        p_selecionado = st.selectbox("3. Selecione o Produto", prod_opcoes)
        
        c1, c2 = st.columns(2)
        qtd = c1.number_input("Quantidade", min_value=1)
        valor_total_item = c2.number_input("Valor Total na Nota (R$)", min_value=0.0, step=1.0)
        
        if st.button("➕ Salvar Item na Nota"):
            p_id = int(p_selecionado.split(" - ")[0])
            st.session_state.lote_compras.append({
                "fornecedor": forn_selecionado, "produto_id": p_id, 
                "nome": p_selecionado.split(" - ")[1], "quantidade": qtd, "custo_bruto": valor_total_item
            })
            st.success("Adicionado ao lote!")
            st.rerun()

    if st.session_state.lote_compras:
        st.markdown("---")
        st.subheader("Resumo do Lote")
        df_lote = pd.DataFrame(st.session_state.lote_compras)
        st.dataframe(df_lote[['nome', 'quantidade', 'custo_bruto']], use_container_width=True)
        
        if st.button("📥 Finalizar Compras (Ratear e Atualizar Preço Principal)", type="primary"):
            soma_bruta = df_lote['custo_bruto'].sum()
            data_hoje = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn = get_conexao()
            
            if despesa > 0:
                conn.execute("INSERT INTO despesas_viagem (descricao, valor, data_despesa) VALUES (?, ?, ?)", ("Despesa Viagem", despesa, data_hoje))
                
            for item in st.session_state.lote_compras:
                despesa_item = despesa * (item["custo_bruto"] / soma_bruta) if soma_bruta > 0 else 0
                custo_total = item["custo_bruto"] + despesa_item
                
                conn.execute("INSERT INTO compras (fornecedor, produto_id, quantidade, custo_bruto, despesa_proporcional, data_compra) VALUES (?, ?, ?, ?, ?, ?)", 
                             (item["fornecedor"], item["produto_id"], item["quantidade"], item["custo_bruto"], despesa_item, data_hoje))
                
                prod_row = conn.execute("SELECT estoque_atual, preco_custo_medio, preco_venda, margem FROM produtos WHERE id=?", (item["produto_id"],)).fetchone()
                estoque_atual, custo_atual, preco_venda_atual, margem_prod = prod_row
                
                novo_est = estoque_atual + item["quantidade"]
                novo_custo_med = ((estoque_atual * custo_atual) + custo_total) / novo_est if novo_est > 0 else 0
                
                novo_preco_venda = preco_venda_atual
                preco_antigo_salvo = preco_venda_atual
                if margem_prod > 0:
                    novo_calculado = round(novo_custo_med + (novo_custo_med * (margem_prod / 100)), 2)
                    if novo_calculado != preco_venda_atual:
                        novo_preco_venda = novo_calculado
                        preco_antigo_salvo = preco_venda_atual

                conn.execute("UPDATE produtos SET estoque_atual=?, preco_custo_medio=?, preco_venda=?, preco_anterior=? WHERE id=?", 
                             (novo_est, novo_custo_med, novo_preco_venda, preco_antigo_salvo, item["produto_id"]))
                
            conn.commit()
            conn.close()
            st.session_state.lote_compras.clear()
            st.success("Estoque atualizado e novo preço principal definido com sucesso!")
            st.rerun()

# --- JORNAL DE OFERTAS ---
elif menu == "🎨 Jornal de Ofertas":
    st.header("Jornal de Ofertas para WhatsApp")
    
    conn = get_conexao()
    prods = pd.read_sql_query("SELECT id, nome, preco_venda, margem, preco_custo_medio FROM produtos ORDER BY nome", conn)
    conn.close()
    
    prod_lista = []
    for _, p in prods.iterrows():
        preco_base = p['preco_venda'] if p['preco_venda'] > 0 else (p['preco_custo_medio'] + (p['preco_custo_medio'] * (p['margem']/100)))
        prod_lista.append(f"{p['id']} | {p['nome']} (Ref: R$ {preco_base:.2f})")

    modelo = st.selectbox("Modelo do Jornal", [1, 4, 6], format_func=lambda x: f"{x} Ofertas")
    
    selecoes = []
    with st.form("form_jornal"):
        for i in range(modelo):
            c1, c2 = st.columns([3, 1])
            sel = c1.selectbox(f"Produto {i+1}", [""] + prod_lista, key=f"pj_{i}")
            prc = c2.text_input(f"Por (R$)", key=f"prc_{i}")
            selecoes.append((sel, prc))
            
        if st.form_submit_button("Gerar Jornal", type="primary"):
            jornal = "💥 *OFERTAS DA SEMANA - J&R IMPORTS* 💥\n\n"
            for sel, prc in selecoes:
                if sel and prc:
                    nome = sel.split(" | ")[1].split(" (Ref")[0]
                    ref = sel.split("Ref: ")[1].replace(")", "")
                    jornal += f"• *{nome}*\n  De: {ref}\n  ⚡ *POR: R$ {prc}*\n------------------\n"
            jornal += "📲 Garanta já o seu! Chame no WhatsApp."
            
            st.info("Copie o texto abaixo para enviar no WhatsApp:")
            st.code(jornal, language="markdown")

# --- CREDIÁRIO ---
elif menu == "📓 Crediário":
    st.header("Controle de Crediário")
    
    conn = get_conexao()
    clientes = [c[0] for c in conn.execute("SELECT nome FROM clientes ORDER BY nome").fetchall()]
    
    cliente = st.selectbox("Selecione o Cliente", [""] + clientes)
    if cliente:
        compras = conn.execute("SELECT SUM(valor) FROM crediario WHERE nome_cliente=? AND tipo_movimento='COMPRA'", (cliente,)).fetchone()[0] or 0.0
        pagos = conn.execute("SELECT SUM(valor) FROM crediario WHERE nome_cliente=? AND tipo_movimento='PAGAMENTO'", (cliente,)).fetchone()[0] or 0.0
        saldo = compras - pagos
        
        st.error(f"Saldo Devedor: R$ {saldo:.2f}") if saldo > 0 else st.success(f"Saldo Devedor: R$ {saldo:.2f}")
        
        with st.form("form_pagamento"):
            st.write("Registrar Abatimento")
            v_pag = st.number_input("Valor Pago (R$)", min_value=0.0, step=10.0)
            f_pag = st.selectbox("Forma", ["Pix", "Dinheiro", "Cartão"])
            if st.form_submit_button("Abater Dívida", type="primary"):
                if v_pag > 0:
                    data_hoje = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    conn.execute("INSERT INTO crediario (nome_cliente, tipo_movimento, valor, forma_pagamento, data_movimento) VALUES (?, 'PAGAMENTO', ?, ?, ?)", 
                                 (cliente, v_pag, f_pag, data_hoje))
                    conn.commit()
                    st.success("Pagamento registrado!")
                    st.rerun()
                else:
                    st.warning("Digite um valor maior que zero.")
                    
        st.subheader("Extrato")
        extrato = pd.read_sql_query(f"SELECT data_movimento, tipo_movimento, valor, forma_pagamento FROM crediario WHERE nome_cliente='{cliente}' ORDER BY id DESC", conn)
        st.dataframe(extrato, use_container_width=True, hide_index=True)
    conn.close()

# --- FORNECEDORES & CLIENTES ---
elif menu in ["🏢 Fornecedores", "👥 Clientes"]:
    st.header(menu)
    tabela = "fornecedores" if "Fornecedor" in menu else "clientes"
    
    conn = get_conexao()
    df_dados = pd.read_sql_query(f"SELECT * FROM {tabela}", conn)
    st.dataframe(df_dados, use_container_width=True, hide_index=True)
    conn.close()
    
    st.info("Para cadastrar ou editar detalhes, acesse via painel administrativo desktop (Módulo simplificado no mobile).")

# --- RELATÓRIOS & CURVA ABC ---
elif menu == "📊 Relatórios & Curva ABC":
    st.header("Relatórios e Indicadores")
    conn = get_conexao()
    
    hoje = datetime.now().strftime("%Y-%m-01 00:00:00")
    vendas_mes = conn.execute("SELECT SUM(valor) FROM crediario WHERE tipo_movimento='COMPRA' AND data_movimento >= ?", (hoje,)).fetchone()[0] or 0.0
    rec_mes = conn.execute("SELECT SUM(valor) FROM crediario WHERE tipo_movimento='PAGAMENTO' AND data_movimento >= ?", (hoje,)).fetchone()[0] or 0.0
    
    c1, c2 = st.columns(2)
    c1.metric("Vendas do Mês (Crediário)", f"R$ {vendas_mes:.2f}")
    c2.metric("Recebido no Mês", f"R$ {rec_mes:.2f}")
    
    st.markdown("---")
    st.subheader("Curva ABC (Base Estoque/Potencial)")
    df_produtos = pd.read_sql_query("SELECT nome, preco_venda, margem, preco_custo_medio, estoque_atual FROM produtos", conn)
    
    if not df_produtos.empty:
        df_produtos['preco_base'] = df_produtos.apply(lambda row: row['preco_venda'] if row['preco_venda'] > 0 else (row['preco_custo_medio'] + (row['preco_custo_medio'] * (row['margem']/100))), axis=1)
        df_produtos['potencial_faturamento'] = df_produtos['preco_base'] * df_produtos['estoque_atual']
        df_abc = df_produtos.sort_values(by='potencial_faturamento', ascending=False)[['nome', 'estoque_atual', 'potencial_faturamento']]
        st.dataframe(df_abc, use_container_width=True, hide_index=True)
    
    conn.close()

# --- CONFIGURAÇÕES ---
elif menu == "⚙️ Configurações":
    st.header("Configurações")
    with st.form("form_senha"):
        s_atual = st.text_input("Senha Atual (PIN)", type="password")
        s_nova = st.text_input("Nova Senha", type="password")
        if st.form_submit_button("Atualizar Senha PIN"):
            conn = get_conexao()
            senha_db = conn.execute("SELECT valor FROM configuracoes WHERE chave='senha_pin'").fetchone()[0]
            if s_atual == senha_db:
                conn.execute("UPDATE configuracoes SET valor=? WHERE chave='senha_pin'", (s_nova,))
                conn.commit()
                st.success("Senha atualizada!")
            else:
                st.error("Senha atual incorreta.")
            conn.close()