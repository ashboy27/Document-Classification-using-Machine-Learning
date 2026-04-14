import uuid
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.db import models
from pgvector.django import VectorField


class User(AbstractUser):
    email = models.EmailField(unique=True)

    REQUIRED_FIELDS = ["email"]


class Document(models.Model):
    title = models.CharField(max_length=255)
    Timestamp = models.DateTimeField(auto_now_add=True)
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    file_path = models.TextField()
    raw_text = models.TextField(blank=True, null=True)
    extracted_text = models.JSONField(blank=True, null=True)
    field_names = models.JSONField(blank=True, null=True)
    identifier = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self) -> str:
        return self.title

class ClassificationOption(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name
    
class DocumentClassification(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    document_id = models.ForeignKey(Document, on_delete=models.CASCADE)
    classification_option_id = models.ForeignKey(ClassificationOption, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.document_id.title} - {self.classification_option_id.name}"
    
class RequiredFieldConfig(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    required_fields = models.JSONField(blank=True, null=True)
    classification_option = models.ForeignKey(ClassificationOption, on_delete=models.CASCADE)

    def __str__(self):
        return f"RequiredFields -> {self.classification_option.name}"


class FaceEmbedding(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE)
    face_image = models.ImageField(upload_to="faces/", blank=True, null=True)
    embedding = VectorField(
        dimensions=getattr(settings, "FACE_EMBEDDING_DIM", 512),
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"FaceEmbedding -> {self.document_id}"


class TextEmbedding(models.Model):
    EMBEDDING_TYPE_CHOICES = [
        ("raw", "Raw Text"),
        ("extracted", "Extracted Text"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    document = models.ForeignKey(
        "Document",
        on_delete=models.CASCADE,
        related_name="embeddings"
    )

    chunk_text = models.TextField()

    embedding = VectorField(
        dimensions=getattr(settings, "TEXT_EMBEDDING_DIM", 768)
    )

    embedding_type = models.CharField(
        max_length=20,
        choices=EMBEDDING_TYPE_CHOICES,
        default="raw",
    )

    class Meta:
        db_table = "text_embedding"

    def __str__(self):
        return f"TextEmbedding({self.embedding_type}) {self.id} (Doc {self.document_id})"


class ClusterCenter(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    classification_option = models.OneToOneField(
        ClassificationOption,
        on_delete=models.CASCADE,
        related_name="cluster_center",
    )
    center_embedding = VectorField(
        dimensions=getattr(settings, "TEXT_EMBEDDING_DIM", 768)
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "cluster_center"

    def __str__(self):
        return f"ClusterCenter for {self.classification_option.name}"