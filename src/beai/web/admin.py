from django.contrib import admin
from .models import Question, Document, QuestionDocumentMapping


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('question_number', 'question_text_short', 'category', 'created_at')
    list_filter = ('category', 'created_at')
    search_fields = ('question_number', 'question_text', 'helper_text')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Question Information', {
            'fields': ('question_number', 'question_text', 'helper_text', 'category')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def question_text_short(self, obj):
        return obj.question_text[:80] + '...' if len(obj.question_text) > 80 else obj.question_text
    question_text_short.short_description = 'Question Text'


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('filename', 'file_type', 'status', 'processing_time', 'created_at')
    list_filter = ('status', 'file_type', 'created_at')
    search_fields = ('filename', 'extracted_text')
    readonly_fields = ('id', 'created_at', 'updated_at', 'processing_time')
    
    fieldsets = (
        ('File Information', {
            'fields': ('id', 'file', 'filename', 'file_type')
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Extraction Results', {
            'fields': ('extracted_text', 'structured_text', 'processing_time'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(QuestionDocumentMapping)
class QuestionDocumentMappingAdmin(admin.ModelAdmin):
    list_display = ('question_number', 'document_name', 'confidence_score', 'mapping_status', 'mapped_at')
    list_filter = ('mapping_status', 'mapped_at', 'question__category')
    search_fields = ('question__question_number', 'question__question_text', 'document__filename', 'document_summary')
    readonly_fields = ('mapped_at',)
    
    fieldsets = (
        ('Mapping Information', {
            'fields': ('question', 'document', 'mapping_status')
        }),
        ('AI Analysis', {
            'fields': ('confidence_score', 'document_summary', 'evidence_locations'),
        }),
        ('Notes & Timestamps', {
            'fields': ('notes', 'mapped_at'),
        }),
    )
    
    def question_number(self, obj):
        return obj.question.question_number
    question_number.short_description = 'Question #'
    question_number.admin_order_field = 'question__question_number'
    
    def document_name(self, obj):
        return obj.document.filename
    document_name.short_description = 'Document'
    document_name.admin_order_field = 'document__filename'
    
    actions = ['mark_as_verified', 'mark_as_rejected']
    
    def mark_as_verified(self, request, queryset):
        queryset.update(mapping_status='verified')
    mark_as_verified.short_description = 'Mark selected mappings as verified'
    
    def mark_as_rejected(self, request, queryset):
        queryset.update(mapping_status='rejected')
    mark_as_rejected.short_description = 'Mark selected mappings as rejected'
