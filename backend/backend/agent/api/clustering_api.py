from ..domain.clustering import cluster_documents, compute_cluster_center, assign_to_nearest_center


def cluster_initial(documents, TextEmbedding, request=None):
    """
    Initial bulk-upload clustering using HDBSCAN.

    Since this is the first upload (no existing ClassificationOptions),
    every cluster is returned under "Unknown" so the user can name them.

    Args:
        documents: list of Document model instances (already persisted)
        TextEmbedding: the TextEmbedding model class
        request: DRF request (used to build absolute file URLs)

    Returns:
        dict  {"Known": {}, "Unknown": { "1": {...}, ... }}
    """
    doc_ids = [doc.id for doc in documents]


    labels = cluster_documents(doc_ids, TextEmbedding)

    clusters: dict[int, list] = {}
    noise_docs: list = []

    for doc in documents:
        label = labels.get(doc.id, -1)
        if label == -1:
            noise_docs.append(doc)
        else:
            clusters.setdefault(label, []).append(doc)

    def _file_entry(doc):
        entry = {
            "id": doc.id,
            "file_path": doc.file_path,
            "title": doc.title,
        }
        if request:
            try:
                entry["file_url"] = request.build_absolute_uri(
                    f"/media/{doc.file_path}"
                )
            except Exception:
                pass
        return entry

    result: dict = {"Known": {}, "Unknown": {}}

    group_id = 1
    for label in sorted(clusters.keys()):
        docs = clusters[label]
        result["Unknown"][str(group_id)] = {
            "Name": "",
            "Description": "",
            "Files": [_file_entry(d) for d in docs],
        }
        group_id += 1

    if noise_docs:
        result["Unknown"][str(group_id)] = {
            "Name": "",
            "Description": "",
            "Files": [_file_entry(d) for d in noise_docs],
        }

    return result


def cluster_subsequent(documents, TextEmbedding, ClusterCenter,
                       ClassificationOption, user, request=None,
                       threshold=0.35):
    """
    First upload k baad yay call hoga hamesha
    """

    doc_map = {doc.id: doc for doc in documents}
    doc_ids = list(doc_map.keys())

    known_map, unknown_ids = assign_to_nearest_center(
        doc_ids, TextEmbedding, ClusterCenter, user, threshold
    )
    def _file_entry(doc):
        entry = {
            "id": doc.id,
            "file_path": doc.file_path,
            "title": doc.title,
        }
        if request:
            try:
                entry["file_url"] = request.build_absolute_uri(
                    f"/media/{doc.file_path}"
                )
            except Exception:
                pass
        return entry

    result: dict = {"Known": {}, "Unknown": {}}

    all_options = ClassificationOption.objects.filter(user_id=user)
    for opt in all_options:
        result["Known"][str(opt.id)] = {
            "Name": opt.name,
            "Description": opt.description or "",
            "Files": [],
        }

    #jo already matched hain
    for classification_option_id, matched_doc_ids in known_map.items():
        key = str(classification_option_id)
        if key not in result["Known"]:
            try:
                opt = ClassificationOption.objects.get(
                    id=classification_option_id, user_id=user
                )
                result["Known"][key] = {
                    "Name": opt.name,
                    "Description": opt.description or "",
                    "Files": [],
                }
            except ClassificationOption.DoesNotExist:
                continue

        result["Known"][key]["Files"] = [
            _file_entry(doc_map[did]) for did in matched_doc_ids
        ]

    if unknown_ids:
        result["Unknown"]["1"] = {
            "Name": "",
            "Description": "",
            "Files": [_file_entry(doc_map[did]) for did in unknown_ids],
        }

    return result
