"""
URL configuration for backend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from .views import FileUploadView
from .views import DocumentListView, download_document, RequiredFieldConfigView, ClassificationSuggestionView, SaveClusterDecisionsView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('upload/', FileUploadView.as_view(), name='file-upload'),
    path('documents/', DocumentListView.as_view(), name='documents-list'),
    path('download/<int:doc_id>/', download_document, name='document-download'),
    path('required-fields/', RequiredFieldConfigView.as_view(), name='required-fields'),
    path('classification-suggestions/', ClassificationSuggestionView.as_view(), name='classification-suggestions'),
    path('save-cluster-decisions/', SaveClusterDecisionsView.as_view(), name='save-cluster-decisions'),
    # path('files/', FileListView.as_view(), name='file-list'),
]
