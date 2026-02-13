from ..domain.clustering import make_classifications


def cluster(
    file_paths: list,
    Document,
    classificationOptions,
    DocumentClassification,
    RequiredFieldConfig
):
    result = {
        "Known": {
            1 : { # classification ID
                "Name" : 'asdf',
                "Description" : "adfs",
                "Files" :[
                    {"id": 1, "file_path": "documents/1/doc1.pdf", "title": "Document 1"},
                    {"id": 2, "file_path": "documents/1/doc2.pdf", "title": "Document 2"},
                    {"id": 3, "file_path": "documents/1/doc3.pdf", "title": "Document 3"},
                    
                ]
            }
        },
        "Unknown": {
            1: {  # numbering, not classification ID
                "Name" : '',
                "Description" : "",
                "Files" : [
                    {"id": 4, "file_path": "documents/1/doc4.pdf", "title": "Document 4"}
                ]   
            },
            2 :{
                "Name" : '',
                "Description" : "",
                "Files" : [
                    {"id": 5, "file_path": "documents/1/doc5.pdf", "title": "Document 5"},
                    {"id": 6, "file_path": "documents/1/doc6.pdf", "title": "Document 6"}
                ]
            } 
                
            
        }
    }

    return result
    # make_classifications()
