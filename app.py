import streamlit as st
import pandas as pd
import config, logic, os, io
from datetime import date, datetime

st.set_page_config(page_title="3C ERP Ultimate", layout="wide", page_icon="⚖️")
engine = logic.CostEngine()

# --- STYLE ---
st.markdown("""<style>
    .stApp { background-color: #F0F4F8; }
    [data-testid="stSidebar"] { background-color: #2C3E50 !important; color: white; }
    .stButton>button { background-color: #D4AF37 !important; color: #1A202C !important; border-radius: 8px; font-weight: bold; }
    h1 { color: #1E3A8A; border-bottom: 3px solid #D4AF37; }
    .stMetric { background-color: #FFFFFF; padding: 15px; border-radius: 10px; border: 1px solid #E2E8F0; }
</style>""", unsafe_allow_html=True)

# --- CALCULS ---
res_cr = engine.get_compte_resultat()
balance = engine.get_balance()
df_bal = pd.DataFrame(balance)

with st.sidebar:
    if os.path.exists("logo_3c.png"): st.image("logo_3c.png", use_container_width=True)
    st.title("Cabinet Conseil Cissé")
    prod_stockee = sum([abs(float(row['solde'])) for _, row in df_bal.iterrows() if row['compte'] == "7311"]) if not df_bal.empty else 0
    st.metric("RÉSULTAT NET GLOBAL", f"{(res_cr['produits'] + prod_stockee) - res_cr['charges']:,.0f} F")

st.title("⚖️ Pilotage Industriel & Financier")
tabs = st.tabs(["📊 DASHBOARD", "📦 STOCKS", "🏗️ NOMENCLATURE", "🏭 PRODUCTION", "🛒 VENTES", "🏢 CHARGES", "📖 COMPTABILITÉ", "📈 ÉTATS FINANCIERS"])

# --- 1. DASHBOARD ---
with tabs[0]:
    st.header("Valorisation des Stocks")
    c1, c2, c3 = st.columns(3)
    if not df_bal.empty:
        val_mp = sum([float(row['solde']) for _, row in df_bal.iterrows() if row['compte'].startswith("31")])
        val_wip = sum([float(row['solde']) for _, row in df_bal.iterrows() if row['compte'].startswith("35")])
        val_pf = sum([float(row['solde']) for _, row in df_bal.iterrows() if row['compte'].startswith("33")])
        c1.metric("Matières Premières", f"{val_mp:,.0f} F")
        c2.metric("En-cours", f"{val_wip:,.0f} F")
        c3.metric("Produits Finis", f"{val_pf:,.0f} F")
    else: st.info("💡 Bienvenue ! Commencez par créer une matière première dans l'onglet STOCKS.")

# --- 2. STOCKS ---
with tabs[1]:
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("✨ Nouvelle Référence")
        with st.form("new_mat"):
            n = st.text_input("Désignation"); u = st.text_input("Unité"); q = st.number_input("Stock Initial"); p = st.number_input("Prix Unitaire")
            dt_init = st.date_input("Date", date.today())
            if st.form_submit_button("CRÉER"):
                if engine.add_material(n, u, q, p, dt_init): st.rerun()
    with col_b:
        st.subheader("🛒 Nouvel Achat")
        mats = engine.get_inventory_status()
        if mats:
            with st.form("buy"):
                sel = st.selectbox("Matière", mats, format_func=lambda x: x['name'])
                q_b = st.number_input("Quantité", min_value=0.1); p_b = st.number_input("Prix Unitaire HT")
                dt_b = st.date_input("Date d'achat", date.today())
                mode = st.selectbox("Mode", ["BANQUE", "CAISSE", "MONNAIE_ELECTRO"])
                if st.form_submit_button("VALIDER"):
                    engine.add_purchase(sel['id'], q_b, p_b, mode, dt_b); st.rerun()
    st.table(pd.DataFrame(engine.get_inventory_status()))

# --- 3. NOMENCLATURE ---
with tabs[2]:
    st.header("Recette du Produit (Matières + MOD)")
    mats_avail = engine.get_inventory_status()
    with st.form("bom_form"):
        nom_p = st.text_input("Nom du produit fini")
        mod_std = st.number_input("Temps de Main d'œuvre standard par unité (Heures)", min_value=0.1, value=1.0)
        selected = st.multiselect("Composants nécessaires", mats_avail, format_func=lambda x: x['name'])
        quantities = {m['id']: st.number_input(f"Qté {m['name']} ({m['unit']})", min_value=0.001, format="%.3f") for m in selected}
        if st.form_submit_button("ENREGISTRER LA RECETTE"):
            if nom_p and quantities:
                engine.add_product_complete(nom_p, mod_std, quantities)
                st.success(f"Recette de '{nom_p}' enregistrée.")

# --- 4. PRODUCTION ---
with tabs[3]:
    st.header("Lancement de Fabrication")
    prods = engine.get_products()
    with st.form("prod"):
        sel_p = st.selectbox("Produit", prods, format_func=lambda x: x['name']) if prods else st.selectbox("Produit", ["Aucun produit créé"])
        q_p = st.number_input("Quantité à produire", min_value=1)
        t_p = st.number_input("Taux horaire MOD actuel (FCFA/h)", value=2500)
        dt_p = st.date_input("Date de production", date.today())
        if st.form_submit_button("LANCER LA FABRICATION"):
            if prods:
                res = engine.lancer_production(sel_p['id'], q_p, t_p, dt_p)
                st.success(f"Production terminée ! Coût Unitaire : {res['unitaire']:,.0f} F")
            else: st.error("Créez d'abord une nomenclature.")

# --- 5. VENTES ---
with tabs[4]:
    st.header("🛒 Enregistrement des Ventes")
    with st.form("vente_form"):
        p_v = st.selectbox("Produit vendu", prods, format_func=lambda x: x['name']) if prods else st.selectbox("Produit", ["Aucun produit créé"])
        q_v = st.number_input("Quantité vendue", min_value=1)
        px_v = st.number_input("Prix de vente unitaire (FCFA)", min_value=0)
        dt_v = st.date_input("Date de la vente", date.today())
        mode_v = st.selectbox("Mode de règlement", ["BANQUE", "CAISSE", "MONNAIE_ELECTRO"])
        if st.form_submit_button("VALIDER LA VENTE"):
            if prods:
                engine.enregistrer_vente(p_v['id'], q_v, px_v, mode_v, dt_v)
                st.success("Vente enregistrée !"); st.rerun()
            else: st.error("Aucun produit à vendre.")

# --- 6. CHARGES ---
with tabs[5]:
    st.header("Saisie des Charges Fixes")
    with st.form("frais"):
        c1, c2, c3, c4 = st.columns(4)
        cat = c1.selectbox("Catégorie", ["Loyer", "SENELEC", "SDE", "Salaires Admin", "Marketing"])
        amt = c2.number_input("Montant")
        dt_c = c3.date_input("Date facture", date.today())
        mode_f = c4.selectbox("Règlement", ["BANQUE", "CAISSE", "MONNAIE_ELECTRO"])
        if st.form_submit_button("ENREGISTRER"):
            engine.add_fixed_cost(cat, amt, mode_f, dt_c); st.rerun()
    st.table(pd.DataFrame(engine.get_fixed_costs_details()))

# --- 7. COMPTABILITÉ ---
with tabs[6]:
    st.header("Journal & Balance")
    st.dataframe(pd.DataFrame(engine.get_journal()), use_container_width=True)
    st.subheader("Balance des comptes")
    st.table(df_bal)

# --- 8. ÉTATS FINANCIERS ---
with tabs[7]:
    st.header("États Financiers Officiels")
    if not df_bal.empty:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("📉 Compte de Résultat")
            st.metric("Chiffre d'Affaires (7011)", f"{res_cr['produits']:,.0f} F")
            st.metric("Production Stockée (7311)", f"{prod_stockee:,.0f} F")
            st.metric("Total Charges (6)", f"-{res_cr['charges']:,.0f} F")
            st.metric("RÉSULTAT NET", f"{(res_cr['produits'] + prod_stockee) - res_cr['charges']:,.0f} F")
        with c2:
            st.subheader("📥 Exportation")
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                df_bal.to_excel(writer, sheet_name='Balance', index=False)
                pd.DataFrame(engine.get_journal()).to_excel(writer, sheet_name='Journal', index=False)
            st.download_button(label="🚀 Télécharger Excel", data=buffer.getvalue(), file_name=f"3C_Finance.xlsx")