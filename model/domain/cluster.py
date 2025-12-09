import random


def make_cluster(file_paths, extracted_feilds, user_id):
    # Very simple heuristic: if multiple distinct field sets exist,
    # ask the human to classify all files; otherwise, return empty.
    try:
        unique_sets = {tuple(sorted(fields)) for fields in extracted_feilds if isinstance(fields, (list, tuple))}
    except Exception:
        unique_sets = set()

    if not isinstance(file_paths, (list, tuple)):
        return []

    # If we have more than one unique field signature, consider them ambiguous
    if len(unique_sets) > 1:
        return list(file_paths)

    # Otherwise, randomly pick up to 1 file to ask human for (demo behavior)
    if len(file_paths) >= 1:
        return [random.choice(list(file_paths))]

    return []