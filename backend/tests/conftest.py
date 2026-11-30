import os

# Variables obligatoires lues à l'import de app.database.
# Valeurs factices : aucune connexion n'est ouverte pendant ces tests.
os.environ.setdefault("MONGO_URI", "mongodb://localhost:27017")
os.environ.setdefault("MONGO_DATABASE", "supportstream_test")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")