import streamlit as st
import config, os, chromadb, expert_pro
from datetime import datetime
from llama_index.core import VectorStoreIndex, Settings
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore

# --- DESIGN ---
st.set_page_config(page_title="Cabinet 3C - Expert Maritime", layout="wide", page_icon="⚖️")
st.markdown("""
    <style>
    .stApp { background-color: #f4f7f9; }
    [data-testid="stSidebar"] { background-color: #002e5d !important; color: white; }
    .stButton>button { background-color: #b8912d !important; color: white !important; border-radius: 5px; }
    h1 { color: #002e5d; border-bottom: 2px solid #b8912d; }
    .report-box { background-color: white; padding: 20px; border: 1px solid #002e5d; font-family: monospace; }
    </style>
    """, unsafe_allow_html=True)

# --- IA ---
Settings.llm = Ollama(model=config.LLM_MODEL, base_url=config.OLLAMA_URL, temperature=0)
Settings.embed_model = OllamaEmbedding(model_name=config.EMBED_MODEL, base_url=config.OLLAMA_URL)

with st.sidebar:
    if os.path.exists("logo_3c.png"): st.image("logo_3c.png", use_container_width=True)
    st.title("Cabinet Conseil Cissé")
    st.markdown("---")
    up = st.file_uploader("Charger le rapport (.txt)", type="txt")
    if up and st.button("Lancer l'Analyse"):
        with open("temp.txt", "w", encoding="utf-8") as f: f.write(up.getvalue().decode("utf-8"))
        try:
            st.session_state.res = expert_pro.calculer_maritime("temp.txt")
            st.success("Calcul terminé")
        except Exception as e:
            st.error(f"Erreur : {e}")

st.title("⚖️ Système d'Expertise Maritime")

if "res" in st.session_state:
    r = st.session_state.res
    st.header(f"🚢 Navire : {r['vessel']}")
    couleur = "red" if r['type'] == "DEMURRAGE" else "green"
    st.subheader(f"Bilan Final : :{couleur}[{r['type']} - {r['amount']:,.2f} USD]")
    
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**TEMPS EFFECTIF (NET) :** {r['net_h']:.2f} h")
        st.write(f"**TEMPS ALLOUÉ (CP) :** {r['alloue_h']:.2f} h")
    with col2:
        st.markdown("### 🔍 Audit")
        for line in r['audit']: st.text(line)
    
    st.markdown("### 📄 Rapport")
    st.markdown(f'<div class="report-box">{r["report"].replace("\n", "<br>")}</div>', unsafe_allow_html=True)

# --- CHAT ---
st.markdown("---")
try:
    db = chromadb.PersistentClient(path=config.DB_DIR)
    index = VectorStoreIndex.from_vector_store(ChromaVectorStore(chroma_collection=db.get_or_create_collection(config.COLLECTION_NAME)))
    query_engine = index.as_query_engine(streaming=True, system_prompt="Tu es l'Expert Maritime du Cabinet 3C.")
    if q := st.chat_input("Question sur les affrètements..."):
        with st.chat_message("user"): st.write(q)
        with st.chat_message("assistant"): st.write_stream(query_engine.query(q).response_gen)
except:
    st.info("Prêt pour l'analyse.")
    st.info("Prêt pour l'analyse.")