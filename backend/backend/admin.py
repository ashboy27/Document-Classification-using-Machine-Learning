from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    ClassificationOption,
    Document,
    DocumentClassification,
    RequiredFieldConfig,
    TextEmbedding,
    User,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    pass


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user_id", "Timestamp")
    search_fields = ("title", "identifier")
    list_filter = ("Timestamp",)


@admin.register(ClassificationOption)
class ClassificationOptionAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "user_id")
    search_fields = ("name",)
    list_filter = ("user_id",)


@admin.register(DocumentClassification)
class DocumentClassificationAdmin(admin.ModelAdmin):
    list_display = ("id", "document_id", "classification_option_id", "user_id", "timestamp")
    search_fields = ("document_id__title", "classification_option_id__name")
    list_filter = ("timestamp", "user_id")


@admin.register(RequiredFieldConfig)
class RequiredFieldConfigAdmin(admin.ModelAdmin):
    list_display = ("id", "user_id", "classification_option")
    search_fields = ("classification_option__name",)
    list_filter = ("user_id",)


@admin.register(TextEmbedding)
class TextEmbeddingAdmin(admin.ModelAdmin):
    list_display = ("id", "document", "short_chunk")
    search_fields = ("chunk_text",)

    def short_chunk(self, obj):
        """Takay admin ko pura chunk hi na dikh jaye"""
        return obj.chunk_text[:50]
    
    short_chunk.short_description = "Chunk Preview"
