from app.services.vector_store import get_vector_store

vector_store = get_vector_store()

print("\nChroma Collection:")
print(vector_store._collection.name)

print("\nCollection Metadata:")
print(vector_store._collection.metadata)