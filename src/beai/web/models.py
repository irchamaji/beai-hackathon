from django.db import models
from django.core.validators import FileExtensionValidator
import uuid


class Question(models.Model):
    """Assessment questions (e.g., Indeks KAMI questions)"""
    question_number = models.CharField(max_length=20, unique=True, db_index=True)
    question_text = models.TextField()
    helper_text = models.TextField(null=True, blank=True, help_text="Guidance on what documents should contain")
    category = models.CharField(max_length=100, null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.question_number}: {self.question_text[:50]}..."

    class Meta:
        ordering = ['question_number']
        verbose_name = 'Question'
        verbose_name_plural = 'Questions'


class Document(models.Model):
    # File info
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file = models.FileField(upload_to='uploads/', validators=[
        FileExtensionValidator(allowed_extensions=['pdf', 'png', 'jpg', 'jpeg', 'docx', 'doc', 'xlsx', 'xls', 'csv', 'txt'])
    ])
    filename = models.CharField(max_length=255)
    file_type = models.CharField(max_length=10)

    # Status
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('extracting', 'Extracting'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    # Extraction Results
    extracted_text = models.TextField(null=True, blank=True)
    structured_text = models.JSONField(null=True, blank=True)

    # Processing metadata
    processing_time = models.FloatField(null=True, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.filename} - {self.status}"

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Document'
        verbose_name_plural = 'Documents'


class QuestionDocumentMapping(models.Model):
    """Maps documents to relevant questions with AI-generated analysis"""
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='mappings')
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='mappings')
    
    # AI Analysis Results
    confidence_score = models.FloatField(
        help_text="0.0 to 1.0 - how relevant the document is to the question"
    )
    document_summary = models.TextField(
        help_text="AI-generated summary in Bahasa Indonesia"
    )
    evidence_locations = models.JSONField(
        help_text="Array of specific text locations with relevance explanations"
    )
    
    # Mapping Status
    MAPPING_STATUS_CHOICES = [
        ('ai_mapped', 'AI-Mapped'),
        ('verified', 'Verified'),
        ('rejected', 'Rejected'),
    ]
    mapping_status = models.CharField(
        max_length=20,
        choices=MAPPING_STATUS_CHOICES,
        default='ai_mapped'
    )
    
    # Timestamps and Notes
    mapped_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(null=True, blank=True, help_text="User notes on this mapping")

    def __str__(self):
        return f"Q{self.question.question_number} → {self.document.filename} ({self.confidence_score:.2f})"

    class Meta:
        ordering = ['-confidence_score', '-mapped_at']
        unique_together = ['question', 'document']
        verbose_name = 'Question-Document Mapping'
        verbose_name_plural = 'Question-Document Mappings'
