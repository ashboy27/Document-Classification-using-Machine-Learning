from django.db import models
from django.contrib.auth.models import AbstractUser
from pandas import Timestamp

class User(AbstractUser):
    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('user', 'User'),
        ('manager', 'Manager'),
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')

    def __str__(self):
        return self.username

class Document(models.Model):
    title = models.CharField(max_length=255)
    Timestamp = models.DateTimeField(auto_now_add=True)
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    # Store absolute or long paths safely
    file_path = models.TextField()
    
    raw_text = models.TextField()
    extracted_text = models.JSONField(blank=True, null=True)
    field_names = models.JSONField(blank=True, null=True)
    identifier = models.CharField(max_length=255, blank=True, null=True)
    # raw_text_embedding = pgvector
    
    def __str__(self):
        return self.title
    
class ClassificationOption(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name
    
class DocumentClassification(models.Model):
    document_id = models.ForeignKey(Document, on_delete=models.CASCADE)
    classification_option_id = models.ForeignKey(ClassificationOption, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.document_id.title} - {self.classification_option_id.name}"

class Face(models.Model):
    face_id = models.AutoField(primary_key=True)
    document_id = models.ForeignKey(Document, on_delete=models.CASCADE)

    bounding_box = models.JSONField()
    face_crop = models.FileField(upload_to='faces/')

    detection_score = models.FloatField()
    timestamp = models.DateTimeField(auto_now_add=True)

    # embedding_vector = pgvector
    # embedding_model_version = models.CharField(max_length=50)
    def __str__(self):
        return f"Face {self.face_id} from Document {self.document.title}"

class RequiredFieldConfig(models.Model):
    required_fields = models.JSONField(blank=True, null=True)
    classification_option = models.ForeignKey(ClassificationOption, on_delete=models.CASCADE)

    def __str__(self):
        return f"RequiredFields -> {self.classification_option.name}"