from settings import get_voyage_embedding


def test_get_voyage_embedding():
    test_text = "This is a test document for embedding."
    embedding = get_voyage_embedding(test_text)
    assert isinstance(embedding, list), "Embedding should be a list of floats"
    assert len(embedding) == 1024, "Embedding should have the correct dimensionality"
    assert all(isinstance(x, float) for x in embedding), "All embedding values should be floats"
    print("Embedding: ", embedding[:5])  # Print first 5 values for verification

if __name__ == "__main__":
    test_get_voyage_embedding()