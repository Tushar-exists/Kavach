import pickle

import chromadb
from sentence_transformers import SentenceTransformer
from transformers import AutoModel

embedder = SentenceTransformer("intfloat/multilingual-e5-small")
reranker = AutoModel.from_pretrained("acme-labs/loan-reranker", trust_remote_code=True)
notes = chromadb.Client().get_or_create_collection("notes")

with open("risk.pkl", "rb") as file:
    risk_model = pickle.load(file)


def risk(features: list[float]) -> float:
    return float(risk_model.predict_proba([features])[0][1])
