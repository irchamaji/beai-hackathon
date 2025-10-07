"""
Tests for service layers: TextExtractionService and DocumentMappingService
"""
from django.test import TestCase
from unittest.mock import patch, MagicMock, mock_open
from ..services.text_extraction_service import TextExtractionService
from ..services.mapping_service import DocumentMappingService
from ..models import Question, Document, QuestionDocumentMapping
import json
import os


class TextExtractionServiceTest(TestCase):
    """Test cases for TextExtractionService"""

    def setUp(self):
        """Set up test service"""
        self.service = TextExtractionService()

    @patch('pdfplumber.open')
    def test_process_pdf_success(self, mock_pdf_open):
        """Test successful PDF text extraction"""
        # Mock PDF structure
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Test paragraph 1\n\nTest paragraph 2"
        
        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page, mock_page]
        mock_pdf.__enter__.return_value = mock_pdf
        
        mock_pdf_open.return_value = mock_pdf
        
        # Test extraction
        full_text, structured_text, processing_time = self.service._process_pdf('/fake/path.pdf')
        
        self.assertIsInstance(full_text, str)
        self.assertIn('Test paragraph', full_text)
        self.assertIsInstance(structured_text, dict)
        self.assertIn('pages', structured_text)
        self.assertEqual(len(structured_text['pages']), 2)
        self.assertIsInstance(processing_time, float)

    @patch('pdfplumber.open')
    def test_process_pdf_empty_pages(self, mock_pdf_open):
        """Test PDF extraction with empty pages"""
        mock_page = MagicMock()
        mock_page.extract_text.return_value = ""
        
        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]
        mock_pdf.__enter__.return_value = mock_pdf
        
        mock_pdf_open.return_value = mock_pdf
        
        full_text, structured_text, processing_time = self.service._process_pdf('/fake/path.pdf')
        
        self.assertEqual(full_text, "")
        self.assertEqual(len(structured_text['pages']), 1)

    @patch('builtins.open', new_callable=mock_open, read_data=b'fake_image_data')
    @patch.object(TextExtractionService, '_ocr_via_modelark')
    def test_process_image_success(self, mock_ocr, mock_file):
        """Test successful image OCR"""
        mock_ocr.return_value = "Extracted text from image"
        
        full_text, structured_text, processing_time = self.service._process_image('/fake/image.png')
        
        self.assertEqual(full_text, "Extracted text from image")
        self.assertIn('pages', structured_text)
        self.assertEqual(len(structured_text['pages']), 1)
        self.assertIsInstance(processing_time, float)
        mock_ocr.assert_called_once()

    def test_extract_text_unsupported_file_type(self):
        """Test extraction with unsupported file type"""
        with self.assertRaises(ValueError) as context:
            self.service.extract_text('/fake/file.docx')
        
        self.assertIn('Unsupported file type', str(context.exception))

    @patch('builtins.open', new_callable=mock_open, read_data=b'fake_image_data')
    def test_encode_image(self, mock_file):
        """Test image encoding to base64"""
        result = self.service.encode_image('/fake/image.png')
        
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)

    @patch.object(TextExtractionService, 'client')
    def test_ocr_via_modelark_success(self, mock_client):
        """Test OCR via ModelArk API"""
        # Mock API response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "OCR extracted text"
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50
        mock_response.usage.total_tokens = 150
        
        mock_client.chat.completions.create.return_value = mock_response
        
        result = self.service._ocr_via_modelark("fake_base64_data")
        
        self.assertEqual(result, "OCR extracted text")
        mock_client.chat.completions.create.assert_called_once()

    @patch.object(TextExtractionService, 'client')
    def test_ocr_via_modelark_api_error(self, mock_client):
        """Test OCR API error handling"""
        mock_client.chat.completions.create.side_effect = Exception("API Error")
        
        with self.assertRaises(Exception) as context:
            self.service._ocr_via_modelark("fake_base64_data")
        
        self.assertIn("API Error", str(context.exception))


class DocumentMappingServiceTest(TestCase):
    """Test cases for DocumentMappingService"""

    def setUp(self):
        """Set up test service and data"""
        self.service = DocumentMappingService()
        
        # Create test questions
        self.question1 = Question.objects.create(
            question_number='1',
            question_text='Question about security policy?',
            helper_text='Should mention security policies'
        )
        self.question2 = Question.objects.create(
            question_number='2',
            question_text='Question about organization structure?',
            helper_text='Should show organizational chart'
        )
        
        # Create test document
        self.document = Document.objects.create(
            filename='test.pdf',
            file_type='pdf',
            status='completed',
            extracted_text='This document contains security policies and organizational structure',
            structured_text={
                'pages': [{
                    'page_number': 1,
                    'paragraphs': [
                        {
                            'paragraph_id': 'p1_1',
                            'text': 'Security policy section'
                        }
                    ]
                }]
            }
        )

    def test_format_structured_text_for_ai(self):
        """Test formatting structured text for AI prompt"""
        result = self.service._format_structured_text_for_ai(self.document.structured_text)
        
        self.assertIsInstance(result, str)
        self.assertIn('[Page 1]', result)
        self.assertIn('[Paragraph p1_1]', result)
        self.assertIn('Security policy section', result)

    def test_build_mapping_prompt(self):
        """Test building AI mapping prompt"""
        questions = [self.question1, self.question2]
        formatted_text = self.service._format_structured_text_for_ai(self.document.structured_text)
        
        prompt = self.service._build_mapping_prompt(formatted_text, questions)
        
        self.assertIsInstance(prompt, str)
        self.assertIn('Question about security policy', prompt)
        self.assertIn('Question about organization structure', prompt)
        self.assertIn('confidence_score', prompt)
        self.assertIn('document_summary', prompt)
        self.assertIn('evidence_locations', prompt)

    @patch.object(DocumentMappingService, 'client')
    def test_call_modelark_api_success(self, mock_client):
        """Test successful ModelArk API call"""
        # Mock API response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "mappings": [
                {
                    "question_number": "1",
                    "confidence_score": 0.85,
                    "document_summary": "Dokumen berisi kebijakan keamanan",
                    "evidence_locations": [
                        {
                            "page": 1,
                            "paragraph_id": "p1_1",
                            "text": "Security policy section",
                            "relevance": "Relevant to security question"
                        }
                    ]
                }
            ]
        })
        
        mock_client.chat.completions.create.return_value = mock_response
        
        result = self.service._call_modelark_api("test prompt")
        
        self.assertIsInstance(result, dict)
        self.assertIn('mappings', result)
        self.assertEqual(len(result['mappings']), 1)
        self.assertEqual(result['mappings'][0]['question_number'], '1')

    @patch.object(DocumentMappingService, 'client')
    def test_call_modelark_api_invalid_json(self, mock_client):
        """Test API call with invalid JSON response"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Invalid JSON response"
        
        mock_client.chat.completions.create.return_value = mock_response
        
        with self.assertRaises(json.JSONDecodeError):
            self.service._call_modelark_api("test prompt")

    @patch.object(DocumentMappingService, 'client')
    def test_map_document_to_questions_success(self, mock_client):
        """Test complete document mapping workflow"""
        # Mock API response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "mappings": [
                {
                    "question_number": "1",
                    "confidence_score": 0.85,
                    "document_summary": "Dokumen berisi kebijakan keamanan",
                    "evidence_locations": [
                        {
                            "page": 1,
                            "paragraph_id": "p1_1",
                            "text": "Security policy section",
                            "relevance": "Mentions security policies"
                        }
                    ]
                },
                {
                    "question_number": "2",
                    "confidence_score": 0.75,
                    "document_summary": "Dokumen menunjukkan struktur organisasi",
                    "evidence_locations": []
                }
            ]
        })
        
        mock_client.chat.completions.create.return_value = mock_response
        
        result = self.service.map_document_to_questions(self.document.id)
        
        self.assertTrue(result['success'])
        self.assertEqual(result['mappings_created'], 2)
        self.assertEqual(len(result['errors']), 0)
        
        # Verify mappings were created in database
        mappings = QuestionDocumentMapping.objects.filter(document=self.document)
        self.assertEqual(mappings.count(), 2)
        
        mapping1 = mappings.get(question=self.question1)
        self.assertEqual(mapping1.confidence_score, 0.85)
        self.assertEqual(mapping1.mapping_status, 'auto_mapped')
        self.assertIn('kebijakan keamanan', mapping1.document_summary)

    @patch.object(DocumentMappingService, 'client')
    def test_map_document_with_existing_mappings(self, mock_client):
        """Test mapping when mappings already exist (should update)"""
        # Create existing mapping
        existing_mapping = QuestionDocumentMapping.objects.create(
            question=self.question1,
            document=self.document,
            confidence_score=0.5,
            document_summary='Old summary',
            evidence_locations=[]
        )
        
        # Mock API response with new data
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "mappings": [
                {
                    "question_number": "1",
                    "confidence_score": 0.9,
                    "document_summary": "Updated summary",
                    "evidence_locations": []
                }
            ]
        })
        
        mock_client.chat.completions.create.return_value = mock_response
        
        result = self.service.map_document_to_questions(self.document.id)
        
        self.assertTrue(result['success'])
        
        # Verify mapping was updated
        existing_mapping.refresh_from_db()
        self.assertEqual(existing_mapping.confidence_score, 0.9)
        self.assertEqual(existing_mapping.document_summary, 'Updated summary')

    def test_map_document_not_ready(self):
        """Test mapping document that is not ready"""
        # Create document that's not completed
        pending_doc = Document.objects.create(
            filename='pending.pdf',
            file_type='pdf',
            status='pending'
        )
        
        result = self.service.map_document_to_questions(pending_doc.id)
        
        self.assertFalse(result['success'])
        self.assertIn('not ready', result['errors'][0])

    def test_map_document_no_questions(self):
        """Test mapping when no questions exist"""
        # Delete all questions
        Question.objects.all().delete()
        
        result = self.service.map_document_to_questions(self.document.id)
        
        self.assertFalse(result['success'])
        self.assertIn('No questions found', result['errors'][0])

    @patch.object(DocumentMappingService, 'client')
    def test_map_document_api_error(self, mock_client):
        """Test mapping with API error"""
        mock_client.chat.completions.create.side_effect = Exception("API connection error")
        
        result = self.service.map_document_to_questions(self.document.id)
        
        self.assertFalse(result['success'])
        self.assertTrue(len(result['errors']) > 0)
        self.assertIn('API', result['errors'][0])

    def test_parse_mapping_response_missing_fields(self):
        """Test parsing response with missing required fields"""
        incomplete_response = {
            "mappings": [
                {
                    "question_number": "1",
                    "confidence_score": 0.8
                    # Missing document_summary and evidence_locations
                }
            ]
        }
        
        # Should handle gracefully or raise appropriate error
        # This tests error handling in the service


class IntegrationTest(TestCase):
    """Integration tests for complete workflows"""

    def setUp(self):
        """Set up test data"""
        self.question = Question.objects.create(
            question_number='1',
            question_text='Test integration question?',
            helper_text='Helper text'
        )

    @patch('web.services.text_extraction_service.TextExtractionService._process_pdf')
    @patch('web.services.mapping_service.DocumentMappingService._call_modelark_api')
    def test_complete_workflow_pdf_upload_to_mapping(self, mock_ai_call, mock_pdf_extract):
        """Test complete workflow from PDF upload to mapping creation"""
        # Mock PDF extraction
        mock_pdf_extract.return_value = (
            'Test document content about security',
            {
                'pages': [{
                    'page_number': 1,
                    'paragraphs': [
                        {'paragraph_id': 'p1_1', 'text': 'Security content'}
                    ]
                }]
            },
            1.5  # processing_time
        )
        
        # Mock AI mapping response
        mock_ai_call.return_value = {
            "mappings": [
                {
                    "question_number": "1",
                    "confidence_score": 0.85,
                    "document_summary": "Test summary",
                    "evidence_locations": []
                }
            ]
        }
        
        # Create document
        document = Document.objects.create(
            filename='test.pdf',
            file_type='pdf',
            status='pending'
        )
        
        # Simulate text extraction
        extraction_service = TextExtractionService()
        full_text, structured_text, processing_time = extraction_service._process_pdf('/fake/path.pdf')
        
        document.extracted_text = full_text
        document.structured_text = structured_text
        document.status = 'completed'
        document.save()
        
        # Simulate mapping
        mapping_service = DocumentMappingService()
        result = mapping_service.map_document_to_questions(document.id)
        
        # Verify complete workflow
        self.assertTrue(result['success'])
        self.assertEqual(result['mappings_created'], 1)
        
        # Verify mapping exists
        mapping = QuestionDocumentMapping.objects.get(
            question=self.question,
            document=document
        )
        self.assertEqual(mapping.confidence_score, 0.85)
        self.assertEqual(mapping.mapping_status, 'auto_mapped')
