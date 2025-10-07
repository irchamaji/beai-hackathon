from django.shortcuts import render, get_object_or_404, redirect
from django.views import View
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.http import JsonResponse, HttpResponse
from django.urls import reverse_lazy, reverse
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from .models import Document, Question, QuestionDocumentMapping
from .tasks import process_document_extraction, process_document_mapping
import os
import logging
import threading
import time

logger = logging.getLogger(__name__)

class DocumentListView(ListView):
    """Display all documents in a list."""
    model = Document
    template_name = 'web/document_list.html'
    context_object_name = 'documents'
    ordering = ['-created_at']
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get ongoing mapping status from cache
        mapping_status = cache.get('bulk_mapping_status', {})
        
        # Get ongoing extraction status from cache
        extraction_status = cache.get('bulk_extraction_status', {})
        
        context['statistics'] = {
            'total': Document.objects.count(),
            'completed': Document.objects.filter(status='completed').count(),
            'pending': Document.objects.filter(status='pending').count(),
            'extracting': Document.objects.filter(status='extracting').count(),
        }
        
        # Add ongoing mapping statistics
        context['mapping_status'] = {
            'is_running': mapping_status.get('is_running', False),
            'total_documents': mapping_status.get('total_documents', 0),
            'completed_mappings': mapping_status.get('completed_mappings', 0),
            'successful_mappings': mapping_status.get('successful_mappings', 0),
            'failed_mappings': mapping_status.get('failed_mappings', 0),
            'error_messages': mapping_status.get('error_messages', []),
            'start_time': mapping_status.get('start_time', 0),
            'current_progress': mapping_status.get('current_progress', 0),
        }
        
        # Add ongoing extraction statistics
        context['extraction_status'] = {
            'is_running': extraction_status.get('is_running', False),
            'total_documents': extraction_status.get('total_documents', 0),
            'completed_extractions': extraction_status.get('completed_extractions', 0),
            'successful_extractions': extraction_status.get('successful_extractions', 0),
            'failed_extractions': extraction_status.get('failed_extractions', 0),
            'error_messages': extraction_status.get('error_messages', []),
            'start_time': extraction_status.get('start_time', 0),
            'current_progress': extraction_status.get('current_progress', 0),
        }
        
        return context


class DocumentUploadView(View):
    """Handle document uploads."""
    
    def get(self, request):
        return render(request, 'web/document_upload.html')
    
    def post(self, request):
        if 'files' not in request.FILES:
            logger.error("No files in request")
            messages.error(request, 'No files uploaded')
            return redirect('document_upload')

        uploaded_files = request.FILES.getlist('files')
        saved_documents = []
        errors = []

        for uploaded_file in uploaded_files:
            # Validate file type
            allowed_types = [
                'application/pdf',  # PDF
                'image/jpeg', 'image/png',  # Images
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document',  # .docx
                'application/msword',  # .doc
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',  # .xlsx
                'application/vnd.ms-excel',  # .xls
                'text/csv',  # CSV
                'text/plain',  # Text files
            ]
            if uploaded_file.content_type not in allowed_types:
                logger.warning(f"Invalid file type: {uploaded_file.content_type} for {uploaded_file.name}")
                errors.append(f"{uploaded_file.name}: Invalid file type")
                continue

            # Validate file size (30MB)
            if uploaded_file.size > 30 * 1024 * 1024:
                logger.warning(f"File too large: {uploaded_file.size} for {uploaded_file.name}")
                errors.append(f"{uploaded_file.name}: File too large (max 30MB)")
                continue

            # Determine file type
            file_extension = os.path.splitext(uploaded_file.name)[1].lower()
            
            # Map extension to file type
            if file_extension == '.pdf':
                file_type = 'pdf'
            elif file_extension in ['.jpg', '.jpeg', '.png']:
                file_type = 'image'
            elif file_extension in ['.docx', '.doc']:
                file_type = 'word'
            elif file_extension in ['.xlsx', '.xls']:
                file_type = 'excel'
            elif file_extension == '.csv':
                file_type = 'csv'
            elif file_extension == '.txt':
                file_type = 'text'
            else:
                file_type = 'unknown'

            # Create Document instance with pending status
            document = Document(
                file=uploaded_file, 
                filename=uploaded_file.name,
                file_type=file_type,
                status='pending'  # Just save, don't extract yet
            )
            document.save()
            saved_documents.append(document)
            logger.info(f"Document uploaded successfully: {uploaded_file.name}")

        # Show success/error messages
        if saved_documents:
            messages.success(request, f'{len(saved_documents)} document(s) uploaded successfully! Click "Extract All Pending" to start text extraction.')
        if errors:
            for error in errors:
                messages.warning(request, error)
        
        return redirect('document_list')


class DocumentDetailView(DetailView):
    """View document details with extracted text and mappings."""
    model = Document
    template_name = 'web/document_detail.html'
    context_object_name = 'document'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get all mappings for this document, sorted by confidence score
        mappings = QuestionDocumentMapping.objects.filter(
            document=self.object
        ).select_related('question').order_by('-confidence_score')
        
        context['mappings'] = mappings
        
        # Statistics
        high_confidence = mappings.filter(confidence_score__gte=0.7).count()
        medium_confidence = mappings.filter(confidence_score__gte=0.4, confidence_score__lt=0.7).count()
        low_confidence = mappings.filter(confidence_score__lt=0.4).count()
        
        context['statistics'] = {
            'high_confidence': high_confidence,
            'medium_confidence': medium_confidence,
            'low_confidence': low_confidence,
        }
        
        # Check if document is ready for mapping
        context['can_map'] = (
            self.object.status == 'completed' and 
            self.object.extracted_text and 
            Question.objects.exists()
        )
        
        return context


class DocumentDeleteView(View):
    """Delete a document (with JavaScript confirmation in template)."""
    
    def get(self, request, pk):
        """Handle GET request to delete (triggered by JavaScript confirm)."""
        return self.delete_document(request, pk)
    
    def post(self, request, pk):
        """Handle POST request to delete."""
        return self.delete_document(request, pk)
    
    def delete_document(self, request, pk):
        """Common deletion logic."""
        document = get_object_or_404(Document, id=pk)
        filename = document.filename
        file_path = os.path.join(settings.MEDIA_ROOT, str(document.file))
        
        # Delete file from filesystem
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"File deleted from filesystem: {file_path}")
        
        # Delete from database (cascades to mappings)
        document.delete()
        
        messages.success(request, f'Document "{filename}" deleted successfully!')
        return redirect('document_list')


class ExtractAllPendingView(View):
    """Trigger extraction for all pending documents in background thread."""
    
    def post(self, request):
        # Check if extraction is already running
        extraction_status = cache.get('bulk_extraction_status', {})
        if extraction_status.get('is_running', False):
            messages.warning(request, 'Bulk extraction is already in progress! Please wait for it to complete.')
            return redirect('document_list')
        
        # Get all documents with pending status
        pending_documents = list(Document.objects.filter(status='pending'))
        count = len(pending_documents)
        
        if count == 0:
            messages.info(request, 'No pending documents to extract.')
            return redirect('document_list')
        
        # Initialize extraction status in cache
        cache.set('bulk_extraction_status', {
            'is_running': True,
            'total_documents': count,
            'completed_extractions': 0,
            'successful_extractions': 0,
            'failed_extractions': 0,
            'start_time': time.time(),
            'current_progress': 0,
        }, timeout=3600)  # 1 hour timeout
        
        # Start background thread for processing
        thread = threading.Thread(
            target=self._perform_bulk_extraction,
            args=(count, [doc.id for doc in pending_documents])
        )
        thread.daemon = True  # Daemon thread will not prevent program exit
        thread.start()
        
        # Show success message and return immediately
        messages.success(
            request, 
            f'Text extraction started in background for {count} document(s)! '
            f'The page will auto-refresh to show progress.'
        )
        logger.info(f"Bulk extraction background thread started for {count} documents")
        
        return redirect('document_list')
    
    def _perform_bulk_extraction(self, total_count, document_ids):
        """Background thread method to perform bulk extraction."""
        success_count = 0
        failed_count = 0
        error_messages = []
        
        logger.info(f"Background bulk extraction thread started for {total_count} documents")
        
        try:
            # Process each document sequentially
            for i, document_id in enumerate(document_ids):
                try:
                    # Get document (fresh query in thread)
                    document = Document.objects.get(id=document_id)
                    
                    # Process extraction
                    process_document_extraction(document_id)
                    
                    # Check if extraction was successful by refreshing document status
                    document.refresh_from_db()
                    if document.status == 'completed':
                        success_count += 1
                        logger.info(f"Bulk extraction success for {document.filename} ({i+1}/{total_count})")
                    else:
                        failed_count += 1
                        error_msg = f"{document.filename}: Extraction failed with status {document.status}"
                        error_messages.append(error_msg)
                        logger.warning(f"Bulk extraction failed for {document.filename}: status={document.status}")
                        
                except Exception as e:
                    failed_count += 1
                    error_messages.append(f"Document {document_id}: {str(e)}")
                    logger.error(f"Bulk extraction error for document {document_id}: {str(e)}")
                
                # Update progress in cache after each document
                cache.set('bulk_extraction_status', {
                    'is_running': True,
                    'total_documents': total_count,
                    'completed_extractions': success_count + failed_count,
                    'successful_extractions': success_count,
                    'failed_extractions': failed_count,
                    'error_messages': error_messages,
                    'start_time': time.time(),
                    'current_progress': int((success_count + failed_count) / total_count * 100),
                }, timeout=3600)
            
            # Mark as completed
            cache.set('bulk_extraction_status', {
                'is_running': False,
                'total_documents': total_count,
                'completed_extractions': success_count + failed_count,
                'successful_extractions': success_count,
                'failed_extractions': failed_count,
                'error_messages': error_messages,
                'start_time': 0,
                'current_progress': 100,
            }, timeout=300)  # Keep result for 5 minutes
            
            logger.info(
                f"Bulk extraction completed: {success_count} successful, "
                f"{failed_count} failed out of {total_count} documents"
            )
            
        except Exception as e:
            # Mark as failed
            cache.set('bulk_extraction_status', {
                'is_running': False,
                'total_documents': total_count,
                'completed_extractions': total_count,
                'successful_extractions': 0,
                'failed_extractions': total_count,
                'start_time': 0,
                'current_progress': 100,
            }, timeout=300)
            
            logger.error(f"Bulk extraction thread error: {str(e)}")


class TriggerMappingView(View):
    """Trigger AI mapping for a document."""
    
    def post(self, request, pk):
        document = get_object_or_404(Document, id=pk)
        
        # Validate document is ready for mapping
        if document.status != 'completed':
            messages.error(request, f'Document must be processed before mapping. Current status: {document.get_status_display()}')
            return redirect('document_detail', pk=pk)
        
        if not document.extracted_text:
            messages.error(request, 'Document has no extracted text. Cannot perform mapping.')
            return redirect('document_detail', pk=pk)
        
        # Check if questions exist
        if Question.objects.count() == 0:
            messages.error(request, 'No questions found. Please create questions first.')
            return redirect('document_detail', pk=pk)
        
        try:
            # Trigger mapping process
            result = process_document_mapping(document.id)
            
            if result.get('success'):
                mappings_created = result.get('mappings_created', 0)
                messages.success(
                    request, 
                    f'Mapping completed! Created {mappings_created} mapping(s) for "{document.filename}"'
                )
            else:
                # Simple error message for single document mapping
                messages.error(request, f'Mapping failed for "{document.filename}". Check logs for details.')
        
        except Exception as e:
            logger.error(f"Failed to trigger mapping for document {pk}: {str(e)}")
            messages.error(request, f'Failed to start mapping: {str(e)}')
        
        return redirect('document_detail', pk=pk)


class BulkMappingView(View):
    """Trigger AI mapping for all completed documents in background thread."""
    
    def post(self, request):
        # Check if bulk mapping is already running
        mapping_status = cache.get('bulk_mapping_status', {})
        if mapping_status.get('is_running', False):
            messages.warning(request, 'Bulk mapping is already in progress! Please wait for it to complete.')
            return redirect('document_list')
        
        # Get all completed documents with extracted text
        completed_documents = list(
            Document.objects.filter(
                status='completed'
            ).exclude(
                extracted_text__isnull=True
            ).exclude(
                extracted_text=''
            )
        )
        
        total_count = len(completed_documents)
        
        if total_count == 0:
            messages.warning(request, 'No completed documents with extracted text found!')
            return redirect('document_list')
        
        # Check if questions exist
        question_count = Question.objects.count()
        if question_count == 0:
            messages.error(request, 'No questions available for mapping! Please create questions first.')
            return redirect('document_list')
        
        # Initialize mapping status in cache
        cache.set('bulk_mapping_status', {
            'is_running': True,
            'total_documents': total_count,
            'completed_mappings': 0,
            'successful_mappings': 0,
            'failed_mappings': 0,
            'start_time': time.time(),
            'current_progress': 0,
        }, timeout=3600)  # 1 hour timeout
        
        # Start background thread for processing
        thread = threading.Thread(
            target=self._perform_bulk_mapping,
            args=(total_count, [doc.id for doc in completed_documents])
        )
        thread.daemon = True  # Daemon thread will not prevent program exit
        thread.start()
        
        # Show success message and return immediately
        messages.success(
            request, 
            f'Bulk mapping started in background for {total_count} document(s)! '
            f'The page will auto-refresh to show progress.'
        )
        logger.info(f"Bulk mapping background thread started for {total_count} documents")
        
        return redirect('document_list')
    
    def _perform_bulk_mapping(self, total_count, document_ids):
        """Background thread method to perform bulk mapping."""
        success_count = 0
        failed_count = 0
        error_messages = []
        
        logger.info(f"Background bulk mapping thread started for {total_count} documents")
        
        try:
            # Process each document sequentially
            for i, document_id in enumerate(document_ids):
                try:
                    # Get document (fresh query in thread)
                    document = Document.objects.get(id=document_id)
                    
                    # Process mapping
                    result = process_document_mapping(
                        document_id=str(document_id),
                        question_ids=None  # Map to all questions
                    )
                    
                    if result and result.get('success'):
                        success_count += 1
                        logger.info(f"Bulk mapping success for {document.filename} ({i+1}/{total_count})")
                    else:
                        failed_count += 1
                        
                        # Check if this is an API error
                        if result and result.get('error_type') == 'api_error':
                            error_msg = f"{result.get('errors', 'Unknown API error')}"
                        else:
                            error_msg = f"{document.filename}: {result.get('errors', ['Unknown error'])[0] if result else 'Unknown error'}"
                        
                        error_messages.append(error_msg)
                        logger.warning(f"Bulk mapping failed for {document.filename}: {error_msg}")
                        
                except Exception as e:
                    failed_count += 1
                    error_messages.append(f"Document {document_id}: {str(e)}")
                    logger.error(f"Bulk mapping error for document {document_id}: {str(e)}")
                
                # Update progress in cache after each document
                cache.set('bulk_mapping_status', {
                    'is_running': True,
                    'total_documents': total_count,
                    'completed_mappings': success_count + failed_count,
                    'successful_mappings': success_count,
                    'failed_mappings': failed_count,
                    'error_messages': error_messages,
                    'start_time': time.time(),
                    'current_progress': int((success_count + failed_count) / total_count * 100),
                }, timeout=3600)
            
            # Mark as completed
            cache.set('bulk_mapping_status', {
                'is_running': False,
                'total_documents': total_count,
                'completed_mappings': success_count + failed_count,
                'successful_mappings': success_count,
                'failed_mappings': failed_count,
                'error_messages': error_messages,
                'start_time': 0,
                'current_progress': 100,
            }, timeout=300)  # Keep result for 5 minutes
            
            logger.info(
                f"Bulk mapping completed: {success_count} successful, "
                f"{failed_count} failed out of {total_count} documents"
            )
            
        except Exception as e:
            # Mark as failed
            cache.set('bulk_mapping_status', {
                'is_running': False,
                'total_documents': total_count,
                'completed_mappings': total_count,
                'successful_mappings': 0,
                'failed_mappings': total_count,
                'start_time': 0,
                'current_progress': 100,
            }, timeout=300)
            
            logger.error(f"Bulk mapping thread error: {str(e)}")


# ===========================
# Question Management Views
# ===========================

class QuestionListView(ListView):
    """Display all questions in a list."""
    model = Question
    template_name = 'web/question_list.html'
    context_object_name = 'questions'
    ordering = ['question_number']
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get all questions
        all_questions = Question.objects.all()
        
        # Calculate statistics
        context['statistics'] = {
            'total': all_questions.count(),
            'mapped': all_questions.filter(mappings__isnull=False).distinct().count(),
            'unmapped': all_questions.filter(mappings__isnull=True).count(),
            'categories': all_questions.values('category').distinct().exclude(category='').count(),
        }
        
        # Keep backward compatibility
        context['total_questions'] = context['statistics']['total']
        
        return context


class QuestionCreateView(CreateView):
    """Create a new question."""
    model = Question
    template_name = 'web/question_form.html'
    fields = ['question_number', 'question_text', 'helper_text', 'category']
    success_url = reverse_lazy('question_list')

    def form_valid(self, form):
        messages.success(self.request, f'Question {form.instance.question_number} created successfully!')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['action'] = 'Create'
        return context


class QuestionUpdateView(UpdateView):
    """Edit an existing question."""
    model = Question
    template_name = 'web/question_form.html'
    fields = ['question_number', 'question_text', 'helper_text', 'category']
    success_url = reverse_lazy('question_list')

    def form_valid(self, form):
        messages.success(self.request, f'Question {form.instance.question_number} updated successfully!')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['action'] = 'Update'
        return context


class QuestionDeleteView(View):
    """Delete a question."""
    
    def get(self, request, pk):
        question = get_object_or_404(Question, pk=pk)
        question.delete()
        messages.success(request, f'Question {question.question_number} deleted successfully!')
        return redirect('question_list')
    
    def post(self, request, pk):
        question = get_object_or_404(Question, pk=pk)
        question.delete()
        messages.success(request, f'Question {question.question_number} deleted successfully!')
        return redirect('question_list')


class QuestionDetailView(DetailView):
    """View question details with mapped documents."""
    model = Question
    template_name = 'web/question_detail.html'
    context_object_name = 'question'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get all mappings for this question, sorted by confidence score
        mappings = QuestionDocumentMapping.objects.filter(
            question=self.object
        ).select_related('document').order_by('-confidence_score')
        
        context['mappings'] = mappings
        context['total_mappings'] = mappings.count()
        context['verified_count'] = mappings.filter(mapping_status='verified').count()
        context['ai_mapped_count'] = mappings.filter(mapping_status='ai_mapped').count()
        context['rejected_count'] = mappings.filter(mapping_status='rejected').count()
        
        return context


# ===========================
# Mapping Review Views (Phase 6)
# ===========================

class MappingListView(ListView):
    """Display all document-question mappings with filtering options."""
    model = QuestionDocumentMapping
    template_name = 'web/mapping_list.html'
    context_object_name = 'mappings'
    paginate_by = 20
    ordering = ['-mapped_at']

    def get_queryset(self):
        queryset = super().get_queryset().select_related('question', 'document')
        
        # Filter by status
        status = self.request.GET.get('status')
        if status and status in ['ai_mapped', 'verified', 'rejected']:
            queryset = queryset.filter(mapping_status=status)
        
        # Filter by confidence level
        confidence = self.request.GET.get('confidence')
        if confidence == 'high':
            queryset = queryset.filter(confidence_score__gte=0.7)
        elif confidence == 'medium':
            queryset = queryset.filter(confidence_score__gte=0.4, confidence_score__lt=0.7)
        elif confidence == 'low':
            queryset = queryset.filter(confidence_score__lt=0.4)
        
        # Search by question or document
        search = self.request.GET.get('search')
        if search:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(question__question_text__icontains=search) |
                Q(question__question_number__icontains=search) |
                Q(document__filename__icontains=search)
            )
        
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Statistics for all mappings
        all_mappings = QuestionDocumentMapping.objects.all()
        context['statistics'] = {
            'total': all_mappings.count(),
            'ai_mapped': all_mappings.filter(mapping_status='ai_mapped').count(),
            'verified': all_mappings.filter(mapping_status='verified').count(),
            'rejected': all_mappings.filter(mapping_status='rejected').count(),
            'high_confidence': all_mappings.filter(confidence_score__gte=0.7).count(),
            'medium_confidence': all_mappings.filter(confidence_score__gte=0.4, confidence_score__lt=0.7).count(),
            'low_confidence': all_mappings.filter(confidence_score__lt=0.4).count(),
        }
        
        # Current filters
        context['current_status'] = self.request.GET.get('status', '')
        context['current_confidence'] = self.request.GET.get('confidence', '')
        context['current_search'] = self.request.GET.get('search', '')
        
        return context


class MappingDetailView(DetailView):
    """Display detailed information about a specific mapping."""
    model = QuestionDocumentMapping
    template_name = 'web/mapping_detail.html'
    context_object_name = 'mapping'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        mapping = self.get_object()
        
        # Get other mappings for the same document
        context['related_mappings'] = QuestionDocumentMapping.objects.filter(
            document=mapping.document
        ).exclude(id=mapping.id).select_related('question').order_by('-confidence_score')[:5]
        
        # Get other mappings for the same question
        context['question_mappings'] = QuestionDocumentMapping.objects.filter(
            question=mapping.question
        ).exclude(id=mapping.id).select_related('document').order_by('-confidence_score')[:5]
        
        return context


class MappingVerifyView(View):
    """Verify a mapping (change status to verified)."""
    
    def post(self, request, pk):
        mapping = get_object_or_404(QuestionDocumentMapping, pk=pk)
        
        # Update status to verified
        mapping.mapping_status = 'verified'
        
        # Add notes if provided
        notes = request.POST.get('notes', '').strip()
        if notes:
            if mapping.notes:
                mapping.notes += f"\n\n[Verified] {notes}"
            else:
                mapping.notes = f"[Verified] {notes}"
        
        mapping.save()
        
        messages.success(request, f"Mapping verified successfully (Confidence: {mapping.confidence_score:.2f})")
        
        # Redirect back to where we came from or to mapping detail
        next_url = request.POST.get('next', reverse('mapping_detail', kwargs={'pk': pk}))
        return redirect(next_url)


class MappingRejectView(View):
    """Reject a mapping (change status to rejected)."""
    
    def post(self, request, pk):
        mapping = get_object_or_404(QuestionDocumentMapping, pk=pk)
        
        # Update status to rejected
        mapping.mapping_status = 'rejected'
        
        # Add notes (required for rejection)
        notes = request.POST.get('notes', '').strip()
        if notes:
            if mapping.notes:
                mapping.notes += f"\n\n[Rejected] {notes}"
            else:
                mapping.notes = f"[Rejected] {notes}"
        else:
            messages.warning(request, "Consider adding a reason for rejection")
        
        mapping.save()
        
        messages.success(request, f"Mapping rejected (Confidence: {mapping.confidence_score:.2f})")
        
        # Redirect back to where we came from or to mapping list
        next_url = request.POST.get('next', reverse('mapping_list'))
        return redirect(next_url)


class MappingUpdateNotesView(View):
    """Update notes for a mapping."""
    
    def post(self, request, pk):
        mapping = get_object_or_404(QuestionDocumentMapping, pk=pk)
        
        notes = request.POST.get('notes', '').strip()
        if notes:
            mapping.notes = notes
            mapping.save()
            messages.success(request, "Notes updated successfully")
        else:
            messages.error(request, "Notes cannot be empty")
        
        return redirect('mapping_detail', pk=pk)


class MappingBulkActionView(View):
    """Handle bulk actions on multiple mappings."""
    
    def post(self, request):
        action = request.POST.get('action')
        mapping_ids = request.POST.getlist('mapping_ids')
        
        if not mapping_ids:
            messages.error(request, "No mappings selected")
            return redirect('mapping_list')
        
        mappings = QuestionDocumentMapping.objects.filter(id__in=mapping_ids)
        count = mappings.count()
        
        if action == 'verify':
            mappings.update(mapping_status='verified')
            messages.success(request, f"Verified {count} mapping(s)")
        elif action == 'reject':
            mappings.update(mapping_status='rejected')
            messages.success(request, f"Rejected {count} mapping(s)")
        elif action == 'reset':
            mappings.update(mapping_status='ai_mapped')
            messages.success(request, f"Reset {count} mapping(s) to AI-mapped")
        elif action == 'delete':
            mappings.delete()
            messages.success(request, f"Deleted {count} mapping(s)")
        else:
            messages.error(request, "Invalid action")
        
        return redirect('mapping_list')
