import os
import logging
from django.conf import settings
from django.utils import timezone
from .models import Document
from .services.text_extraction_service import TextExtractionService
from .services.mapping_service import DocumentMappingService

logger = logging.getLogger(__name__)

# TODO should be async function
def process_document_extraction(document_id):
    """
    Background task to extract text from a document
    """
    try:
        # Get the document object
        document = Document.objects.get(id=document_id)

        # Only process files with status 'pending'
        if document.status != 'pending':
            logger.info(
                f"Skipping extraction for document {document.filename} - "
                f"status is {document.status}, not 'pending'"
            )
            return

        # Update status to extracting
        document.status = 'extracting'
        document.save()

        logger.info(f"Starting text extraction for document: {document.filename}")

        # Get file path
        file_path = os.path.join(settings.MEDIA_ROOT, str(document.file))

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        # Initialize extraction service
        extraction_service = TextExtractionService()

        # Extract text from the file
        extracted_text, structured_text, processing_time = extraction_service.extract_text(file_path)

        # Determine file type based on extension
        file_extension = os.path.splitext(file_path)[1].lower()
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

        # Update database
        document.extracted_text = extracted_text
        document.structured_text = structured_text
        document.file_type = file_type
        document.processing_time = processing_time
        document.status = 'completed'
        document.save()

        logger.info(
            f"Text extraction completed for document: {document.filename}, "
            f"{len(extracted_text)} chars extracted in {processing_time:.2f}s"
        )

    except Exception as e:
        logger.error(f"Text extraction failed for document {document_id}: {str(e)}")

        # Update document status to failed
        try:
            document = Document.objects.get(id=document_id)
            document.status = 'failed'
            document.save()
        except Exception:
            pass


def process_document_mapping(document_id, question_ids=None):
    """
    Background task to map a document to questions using AI
    
    Args:
        document_id: UUID of the document to map
        question_ids: Optional list of specific question IDs to map to
    """
    try:
        # Get the document object
        document = Document.objects.get(id=document_id)

        # Only process completed documents
        if document.status != 'completed':
            logger.warning(
                f"Skipping mapping for document {document.filename} - "
                f"status is {document.status}, not 'completed'"
            )
            return

        if not document.extracted_text:
            logger.error(
                f"Skipping mapping for document {document.filename} - "
                f"no extracted text available"
            )
            return

        logger.info(f"Starting document mapping for: {document.filename}")

        # Initialize mapping service
        mapping_service = DocumentMappingService()

        # Map document to questions
        result = mapping_service.map_document_to_questions(
            document_id=document_id,
            question_ids=question_ids
        )

        if result['success']:
            logger.info(
                f"Document mapping completed for: {document.filename}, "
                f"{result['mappings_created']} mappings created"
            )
        else:
            logger.error(
                f"Document mapping failed for: {document.filename}, "
                f"errors: {result['errors']}"
            )

        return result

    except Exception as e:
        logger.error(f"Document mapping failed for document {document_id}: {str(e)}")
        return {
            'success': False,
            'mappings_created': 0,
            'mappings': [],
            'errors': [str(e)]
        }
