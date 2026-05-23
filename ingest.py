import os
import config
import chromadb
from llama_index.core import VectorStoreIndex, SimpleDirectoryReader, StorageContext, Settings
from llama_index.vector_stores.chroma import ChromaVectorStore
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.node_parser import TokenTextSplitter

def executer_ingestion():
    print(f"🚀 [CABINET 3C] Démarrage de l'apprentissage...")
    
    # 1. Configuration du modèle de recherche (Ollama Windows)
    Settings.embed_model = OllamaEmbedding(
        model_name=config.EMBED_MODEL, 
        base_url=config.OLLAMA_URL
    )
    
    # Découpage du texte en morceaux de 200 jetons
    Settings.node_parser = TokenTextSplitter(chunk_size=200, chunk_overlap=20)

    # 2. Chargement des documents (Vérification du dossier)
    if not os.path.exists(config.DATA_DIR):
        os.makedirs(config.DATA_DIR)
        print(f"📁 Dossier '{config.DATA_DIR}' créé. Placez vos fichiers .txt dedans.")
        return

    print(f"📂 Lecture des fichiers dans : {config.DATA_DIR}")
    reader = SimpleDirectoryReader(
        input_dir=config.DATA_DIR, 
        recursive=True, 
        required_exts=[".txt"]
    )
    
    documents = reader.load_data()
    
    if not documents:
        print("⚠️ Aucun fichier .txt trouvé. L'apprentissage est annulé.")
        return

    print(f"📄 {len(documents)} pages chargées.")

    # 3. Connexion à la base de données locale (ChromaDB)
    db = chromadb.PersistentClient(path=config.DB_DIR)
    chroma_collection = db.get_or_create_collection(config.COLLECTION_NAME)
    
    vector_store = ChromaVectorStore(chroma_collection=chroma_collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    # 4. Création de l'index (C'est ici la ligne 26 environ)
    # On s'assure que tout est bien décalé (indenté) à l'intérieur de la fonction
    print("⏳ Création de la mémoire sémantique... Patientez.")
    
    index = VectorStoreIndex.from_documents(
        documents, 
        storage_context=storage_context, 
        show_progress=True
    )
    
    print(f"✅ SUCCÈS : {len(documents)} documents mémorisés dans {config.COLLECTION_NAME}")

if __name__ == "__main__":
    executer_ingestion()