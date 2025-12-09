from django.http import JsonResponse
from django.views import View
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.core.files.storage import FileSystemStorage
from django.conf import settings
import os

from model.api.document_parser_api import parse_document
from model.api.cluster_api import clustering , save_cluster_decisions
from .models import Document, DocumentClassification, RequiredFieldConfig, ClassificationOption
from django.http import FileResponse, Http404
from django.views.decorators.http import require_http_methods
from django.db.models import Q
@method_decorator(csrf_exempt, name='dispatch')
class FileUploadView(View):
    def post(self, request):
        user_id = 1  # Hardcoded user ID
        user_folder = os.path.join(settings.BASE_DIR, 'user_files', f'user_{user_id}')
        os.makedirs(user_folder, exist_ok=True)

        files = request.FILES.getlist('files')
        
        if not files:
            return JsonResponse({"error": "No files uploaded."}, status=400)

        uploaded_documents = []
        extracted_feilds = []
        file_paths = []
        for file in files:
            file_path = os.path.join(user_folder, file.name)
            with open(file_path, 'wb+') as destination:
                for chunk in file.chunks():
                    destination.write(chunk)

            parsed_data = parse_document(file_path)
            extracted_text = parsed_data.get('extracted_text', {})
            identifier = parsed_data.get('identifier', '')
            feild_names = parsed_data.get('field_names', [])
            
            existing_documents = Document.objects.filter(user_id_id=user_id, field_names=feild_names)

            duplicate = False
            for existing_doc in existing_documents:
                existing_extracted_text = existing_doc.extracted_text
                if isinstance(existing_extracted_text, dict) and identifier in existing_extracted_text:
                    if existing_extracted_text[identifier] == extracted_text.get(identifier):
                        duplicate = True
                        break
        
            if duplicate:
                uploaded_documents.append({
                    "title": file.name,
                    "status": "failed",
                    "error": "duplicate",
                    "message": "Duplicate document, this has already been uploaded",
                })
                continue
            file_paths.append(file_path)
            extracted_feilds.append(feild_names)
            
            document = Document.objects.create(
                title=file.name,
                user_id_id=user_id,
                file_path=file_path,
                raw_text=parsed_data.get('raw_text', ''),
                extracted_text=parsed_data.get('extracted_text', {}),
                field_names=parsed_data.get('field_names', []),
                identifier=parsed_data.get('identifier', '')
            )

            classification = None
            try:
                doc_class = DocumentClassification.objects.filter(document_id=document).select_related('classification_option_id').order_by('-timestamp').first()
                if doc_class:
                    classification = doc_class.classification_option_id.name
            except Exception:
                classification = None

            uploaded_documents.append({
                "id": document.id,
                "title": document.title,
                "file_path": document.file_path,
                "timestamp": document.Timestamp.isoformat() if getattr(document, 'Timestamp', None) else None,
                "classification": classification,
                "status": "success",
            })

        ask_human_raw = clustering(file_paths, extracted_feilds, user_id)
        # Normalize ask_human_about_these to a list for frontend mapping
        if isinstance(ask_human_raw, (list, tuple)):
            ask_human_about_these = list(ask_human_raw)
        elif isinstance(ask_human_raw, dict):
            ask_human_about_these = list(ask_human_raw.values())
        elif ask_human_raw:
            ask_human_about_these = [ask_human_raw]
        else:
            ask_human_about_these = []

        return JsonResponse({
            "uploaded_documents": uploaded_documents,
            "ask_human_about_these": ask_human_about_these,
            "file_paths": file_paths,
            "extracted_feilds": extracted_feilds,
            "user_id": user_id,
        }, status=201)

class DocumentListView(View):
    def get(self, request):
        results = []
        qs = Document.objects.all().select_related('user_id')
        for doc in qs:
            classification = None
            try:
                doc_class = DocumentClassification.objects.filter(document_id=doc).select_related('classification_option_id').order_by('-timestamp').first()
                if doc_class:
                    classification = doc_class.classification_option_id.name
            except Exception:
                classification = None

            results.append({
                "id": doc.id,
                "title": doc.title,
                "timestamp": doc.Timestamp.isoformat() if getattr(doc, 'Timestamp', None) else None,
                "download_url": f"/download/{doc.id}/",
                "classification": classification,
            })
        return JsonResponse({"documents": results})

def download_document(request, doc_id: int):
    try:
        doc = Document.objects.get(pk=doc_id)
    except Document.DoesNotExist:
        raise Http404("Document not found")

    file_path = doc.file_path
    if not os.path.exists(file_path):
        raise Http404("File not found")
    return FileResponse(open(file_path, 'rb'), as_attachment=True, filename=os.path.basename(file_path))

@method_decorator(csrf_exempt, name='dispatch')
class RequiredFieldConfigView(View):
    def get(self, request):
        items = []
        for cfg in RequiredFieldConfig.objects.select_related('classification_option').all():
            items.append({
                "id": cfg.id,
                "required_fields": cfg.required_fields or [],
                "classification": cfg.classification_option.name,
            })
        return JsonResponse({"items": items})

    def post(self, request):
        # Expect JSON: { required_fields: ["field1", "field2"], classification: "SomeClass" }
        import json
        try:
            data = json.loads(request.body.decode('utf-8'))
        except Exception:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        fields = data.get("required_fields")
        classification_name = data.get("classification")
        if not isinstance(fields, list) or not classification_name:
            return JsonResponse({"error": "required_fields (list) and classification (string) are required"}, status=400)

        # Find or create ClassificationOption by name
        cls_opt, _ = ClassificationOption.objects.get_or_create(name=classification_name)
        cfg = RequiredFieldConfig.objects.create(required_fields=fields, classification_option=cls_opt)
        return JsonResponse({
            "id": cfg.id,
            "required_fields": cfg.required_fields,
            "classification": cls_opt.name,
            "status": "created"
        }, status=201)


@method_decorator(csrf_exempt, name='dispatch')
class ClassificationSuggestionView(View):
    def get(self, request):
        q = request.GET.get('q', '').strip()
        qs = ClassificationOption.objects.all()
        if q:
            qs = qs.filter(Q(name__icontains=q))
        suggestions = list(qs.order_by('name').values('id', 'name')[:10])
        return JsonResponse({"suggestions": suggestions})


@method_decorator(csrf_exempt, name='dispatch')
class SaveClusterDecisionsView(View):
    def post(self, request):
        import json
        try:
            data = json.loads(request.body.decode('utf-8'))
        except Exception:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        decisions = data.get('decisions')
        user_id = data.get('user_id') or 1
        if not isinstance(decisions, dict):
            return JsonResponse({"error": "decisions must be an object mapping filepath to classification id or name"}, status=400)

        # Build cleaned map of filepath -> classification_option_id, creating options by name if needed
        cleaned = {}
        for path, value in decisions.items():
            # Accept integer/string ids, or string labels, or objects {label: "Name"}
            if isinstance(value, dict) and 'label' in value and value['label']:
                name = str(value['label']).strip()
                cls_opt, _ = ClassificationOption.objects.get_or_create(name=name)
                cleaned[path] = cls_opt.id
                continue
            # string label
            if isinstance(value, str) and not value.isdigit():
                name = value.strip()
                if not name:
                    return JsonResponse({"error": f"Empty classification name for {path}"}, status=400)
                cls_opt, _ = ClassificationOption.objects.get_or_create(name=name)
                cleaned[path] = cls_opt.id
                continue
            # id (int or numeric string)
            try:
                cleaned[path] = int(value)
            except Exception:
                return JsonResponse({"error": f"Invalid classification value for {path}"}, status=400)

        # Expect file_paths and extracted_feilds in the POST body
        file_paths = data.get('file_paths')
        extracted_feilds = data.get('extracted_feilds')
        if not isinstance(file_paths, list) or not isinstance(extracted_feilds, list):
            return JsonResponse({"error": "file_paths and extracted_feilds must be lists from FileUploadView"}, status=400)
        save_cluster_decisions(file_paths=file_paths, extracted_feilds=extracted_feilds, cluster_decisions=cleaned, user_id=user_id)
        return JsonResponse({"status": "received", "count": len(cleaned)})


