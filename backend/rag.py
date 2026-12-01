
# ============================================================
# INMOAGENT AI
# RECUPERACIÓN AUMENTADA POR GENERACIÓN - RAG
# ============================================================

import chromadb

from sentence_transformers import SentenceTransformer

from config import (
    CHROMA_PATH,
    EMBEDDING_PATH,
    COLLECTION_NAME,
    TOP_K,
    config_rag
)


# ============================================================
# 1. CLASE RAGVectorStore
# ============================================================

class RAGVectorStore:

    def __init__(

        self,

        persist_directory=CHROMA_PATH,

        collection_name=COLLECTION_NAME

    ):

        # Verificamos las rutas exportadas desde Colab

        if not CHROMA_PATH.is_dir():

            raise FileNotFoundError(
                "No se encontro la carpeta chroma_db."
            )

        if not EMBEDDING_PATH.is_dir():

            raise FileNotFoundError(
                "No se encontro el modelo de embeddings."
            )

        print("Cargando modelo de embeddings...")

        # Cargamos el mismo modelo utilizado en EXP03
        # desde los archivos locales

        self.embedding_model = SentenceTransformer(

            str(EMBEDDING_PATH),

            device="cpu",

            local_files_only=True

        )

        print("Conectando con ChromaDB...")

        # Recuperamos la base vectorial persistente

        self.client = chromadb.PersistentClient(

            path=str(persist_directory)

        )

        # Recuperamos la colección existente
        # No creamos ni volvemos a indexar documentos

        self.collection = self.client.get_collection(

            name=collection_name,

            embedding_function=None

        )

        self.top_k = TOP_K

        # Verificamos que la exportación esté completa

        esperado = int(config_rag["chunks"])

        if self.count() != esperado:

            raise RuntimeError(
                "La cantidad de chunks no coincide "
                "con la exportacion del RAG."
            )

        print("RAG cargado correctamente.")


    # ========================================================
    # 2. CONTAR DOCUMENTOS ALMACENADOS
    # ========================================================

    def count(self):

        return self.collection.count()


    # ========================================================
    # 3. BÚSQUEDA SEMÁNTICA
    # ========================================================

    def search(

        self,

        query: str,

        n_results=None,

        filter_metadata=None

    ):

        query = query.strip()

        if not query:

            return []

        # Determinamos la cantidad de resultados solicitados

        k = int(
            n_results if n_results is not None
            else self.top_k
        )

        k = min(max(1, k), self.count())

        if not k:

            return []

        # Verificamos la cantidad de documentos
        # cuando utilizamos filtros de metadatos

        if filter_metadata:

            coincidencias = self.collection.get(

                where=filter_metadata,

                include=[]

            )

            k = min(
                k,
                len(coincidencias["ids"])
            )

            if not k:

                return []

        # Convertimos la consulta en un embedding

        vector = self.embedding_model.encode(

            [query],

            normalize_embeddings=True,

            show_progress_bar=False

        ).tolist()

        # Configuramos los filtros opcionales

        kwargs = {}

        if filter_metadata:

            kwargs["where"] = filter_metadata

        # Consultamos ChromaDB con el vector generado

        resultados = self.collection.query(

            query_embeddings=vector,

            n_results=k,

            **kwargs

        )

        # Organizamos los documentos recuperados

        salida = []

        for i, texto in enumerate(

            resultados["documents"][0]

        ):

            salida.append({

                "text": texto,

                "metadata":
                    resultados["metadatas"][0][i],

                "distance":
                    resultados["distances"][0][i]

            })

        return salida


# ============================================================
# 4. PRUEBA DEL RAG INMOBILIARIO
# ============================================================

if __name__ == "__main__":

    print("=" * 60)

    print("INMOAGENT AI - PRUEBA DEL RAG")

    print("=" * 60)

    rag = RAGVectorStore()

    print("\nChunks almacenados:", rag.count())

    print("Top-K:", rag.top_k)

    pregunta = (
        "Que documentos de identidad necesito "
        "para alquilar un departamento?"
    )

    print("\nConsulta:", pregunta)

    resultados = rag.search(

        pregunta,

        filter_metadata={

            "source": "politicas_alquiler.csv"

        }

    )

    print("\nDOCUMENTOS RECUPERADOS\n")

    for i, resultado in enumerate(resultados, start=1):

        metadata = resultado["metadata"]

        print("-" * 60)

        print("Resultado:", i)

        print("Fuente:", metadata["source"])

        print("Registro:", metadata["record_id"])

        print(
            "Distancia:",
            round(resultado["distance"], 4)
        )

        print("\nContenido:")

        print(resultado["text"])

    print("=" * 60)
