"""
Clustering Module
Uses HDBSCAN to cluster documents based on their text embeddings.
"""
import numpy as np
from sklearn.cluster import HDBSCAN

try:
    import umap
except Exception:
    umap = None


def get_document_embeddings(document_ids, TextEmbedding, embedding_type="field"):
    """
    Get a single representative embedding per document by averaging
    all chunk embeddings of the given type belonging to that document.

    Args:
        document_ids: list of document PKs
        TextEmbedding: the TextEmbedding model class
        embedding_type: "raw", "extracted", or "field"

    Returns:
        dict  {document_id: np.ndarray}
    """
    doc_embeddings = {}
    for doc_id in document_ids:
        rows = list(
            TextEmbedding.objects.filter(
                document_id=doc_id,
                embedding_type=embedding_type,
            ).values_list("embedding", flat=True)
        )
        if not rows:
            rows = list(
                TextEmbedding.objects.filter(document_id=doc_id)
                .values_list("embedding", flat=True)
            )
        if rows:
            avg = np.mean(np.array(rows), axis=0)
            doc_embeddings[doc_id] = avg
    return doc_embeddings


def cluster_documents(document_ids, TextEmbedding, min_cluster_size=2, min_samples=1, embedding_type="field"):
    """
    Run HDBSCAN clustering on the average text embeddings of a set of
    documents.

    Args:
        document_ids: list of document PKs
        TextEmbedding: the TextEmbedding model class
        min_cluster_size: minimum cluster size for HDBSCAN
        min_samples: min_samples parameter for HDBSCAN

    Returns:
        dict  {document_id: cluster_label}  (-1 ka matlab noise)
    """
    doc_embeddings = get_document_embeddings(document_ids, TextEmbedding, embedding_type)
    missing_ids = [did for did in document_ids if did not in doc_embeddings]

    if len(doc_embeddings) < 2:
        result = {doc_id: 0 for doc_id in doc_embeddings}
        for did in missing_ids:
            result[did] = -1
        return result

    ordered_ids = list(doc_embeddings.keys())
    X = np.array([doc_embeddings[did] for did in ordered_ids])
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    norms[norms == 0] = 1
    X_norm = X / norms

    X_norm = np.asarray(X_norm, dtype=float)
    if X_norm.ndim != 2:
        X_norm = np.vstack(X_norm)

    X_reduced = X_norm
    if umap is not None and X_norm.shape[0] > 2:
        n_neighbors = min(300, X_norm.shape[0] - 1)
        n_neighbors = max(2, n_neighbors)
        n_components = min(10, X_norm.shape[1], X_norm.shape[0] - 1)
        n_components = max(2, n_components)
        reducer = umap.UMAP(
            n_components=10,
            n_neighbors=250,
            min_dist=0.0,
            metric="cosine",
            random_state=42,
        )
        X_reduced = reducer.fit_transform(X_norm)

    min_cluster_size = 10

    clusterer = HDBSCAN(
        min_cluster_size=20,
        min_samples=min_samples,
        cluster_selection_epsilon=0.0,
        cluster_selection_method="eom",
        metric="euclidean",
    )
    labels = clusterer.fit_predict(X_reduced)

    result = dict(zip(ordered_ids, labels.tolist()))
    for did in missing_ids:
        result[did] = -1

    return result


def compute_cluster_center(document_ids, TextEmbedding, embedding_type="field"):
    """
    Compute the center embedding for a set of documents.

    Args:
        document_ids: list of document PKs
        TextEmbedding: the TextEmbedding model class
        embedding_type: "raw", "extracted", or "field"

    Returns:
        list[float]
    """
    doc_embeddings = get_document_embeddings(document_ids, TextEmbedding, embedding_type)
    if not doc_embeddings:
        return None
    center = np.mean(list(doc_embeddings.values()), axis=0)
    return center.tolist()


def assign_to_nearest_center(document_ids, TextEmbedding, ClusterCenter, user,
                              threshold=0.35, embedding_type="field"):
    """
    For each document, compare its text embedding against all
    existing cluster centers and assign it to the nearest one (if the
    cosine distance is below *threshold*), otherwise mark as unknown.

    Args:
        document_ids: list of document PKs
        TextEmbedding: the TextEmbedding model class
        ClusterCenter: the ClusterCenter model class
        user: the User instance
        threshold: maximum cosine distance to accept a match

    Returns:
        known:   dict  {classification_option_id: [doc_id, ...]}
        unknown: list  [doc_id, ...]
    """
    doc_embeddings = get_document_embeddings(document_ids, TextEmbedding, embedding_type)

    centers = list(
        ClusterCenter.objects.filter(user_id=user)
        .select_related("classification_option")
    )

    if not centers:
        return {}, list(document_ids)

    center_ids = [c.classification_option_id for c in centers]
    center_matrix = np.array([c.center_embedding for c in centers])  # (K, D)

    c_norms = np.linalg.norm(center_matrix, axis=1, keepdims=True)
    c_norms[c_norms == 0] = 1
    center_normed = center_matrix / c_norms

    known: dict[int, list[int]] = {}  
    unknown: list[int] = []

    for doc_id in document_ids:
        emb = doc_embeddings.get(doc_id)
        if emb is None:
            unknown.append(doc_id)
            continue
        emb = np.array(emb)
        n = np.linalg.norm(emb)
        if n == 0:
            unknown.append(doc_id)
            continue
        emb_normed = emb / n

        similarities = center_normed @ emb_normed         
        cosine_distances = 1.0 - similarities             

        best_idx = int(np.argmin(cosine_distances))
        best_dist = cosine_distances[best_idx]

        if best_dist <= threshold:
            cid = center_ids[best_idx]
            known.setdefault(cid, []).append(doc_id)
        else:
            unknown.append(doc_id)

    return known, unknown