from model.domain.cluster import make_cluster

def clustering(file_paths, extracted_feilds ,user_id):
    cluster_results = make_cluster(file_paths, extracted_feilds, user_id)
    return cluster_results

def save_cluster_decisions(file_paths, extracted_feilds, cluster_decisions, user_id):
    import json
    print(json.dumps(cluster_decisions))
    pass