import io

import numpy as np
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from PIL import Image, ImageDraw

from ..domain.clustering import (
    assign_to_nearest_center,
    cluster_documents,
    compute_cluster_center,
    get_document_embeddings,
)


def _save_cluster_plot(doc_ids, doc_embeddings, labels, user_id, request=None):
    ordered_ids = [doc_id for doc_id in doc_ids if doc_id in doc_embeddings]
    if len(ordered_ids) < 2:
        return None

    points = np.array([doc_embeddings[doc_id] for doc_id in ordered_ids])
    if points.size == 0:
        return None

    if points.shape[1] > 2:
        from sklearn.decomposition import PCA

        points_2d = PCA(n_components=2).fit_transform(points)
    else:
        points_2d = points

    min_vals = points_2d.min(axis=0)
    max_vals = points_2d.max(axis=0)
    span = max_vals - min_vals
    span[span == 0] = 1
    norm = (points_2d - min_vals) / span

    width, height = 900, 600
    margin = 40
    coords = [
        (
            int(margin + n[0] * (width - 2 * margin)),
            int(margin + n[1] * (height - 2 * margin)),
        )
        for n in norm
    ]

    palette = [
        (31, 119, 180),
        (255, 127, 14),
        (44, 160, 44),
        (214, 39, 40),
        (148, 103, 189),
        (140, 86, 75),
        (227, 119, 194),
        (127, 127, 127),
        (188, 189, 34),
        (23, 190, 207),
    ]
    noise_color = (160, 160, 160)

    image = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle([margin, margin, width - margin, height - margin], outline=(220, 220, 220))

    for idx, doc_id in enumerate(ordered_ids):
        label = labels.get(doc_id, -1)
        color = noise_color if label == -1 else palette[label % len(palette)]
        x, y = coords[idx]
        r = 5
        draw.ellipse([(x - r, y - r), (x + r, y + r)], fill=color)

    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    filename = f"clusters/{user_id}/hdbscan_{timestamp}.png"
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    saved_path = default_storage.save(filename, ContentFile(buffer.read()))

    result = {"cluster_plot_path": saved_path}
    if request:
        try:
            result["cluster_plot_url"] = request.build_absolute_uri(f"/media/{saved_path}")
        except Exception:
            pass
    return result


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


    labels = cluster_documents(doc_ids, TextEmbedding, embedding_type="field")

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

    if request and documents:
        user_id = getattr(request.user, "id", None)
        if user_id is None:
            user_id = documents[0].user_id_id if hasattr(documents[0], "user_id_id") else None
        if user_id is not None:
            embeddings = get_document_embeddings(doc_ids, TextEmbedding, embedding_type="field")
            plot_info = _save_cluster_plot(doc_ids, embeddings, labels, user_id, request=request)
            if plot_info:
                result.update(plot_info)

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
