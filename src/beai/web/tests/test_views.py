"""
Tests for Django views: Question, Document, and Mapping views
"""
from django.test import TestCase, Client
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from ..models import Question, Document, QuestionDocumentMapping
from unittest.mock import patch, MagicMock
import json


class QuestionViewsTest(TestCase):
    """Test cases for Question CRUD views"""

    def setUp(self):
        """Set up test client and data"""
        self.client = Client()
        self.question = Question.objects.create(
            question_number='1',
            question_text='Test question?',
            helper_text='Test helper text',
            category='Test Category'
        )

    def test_question_list_view(self):
        """Test question list view"""
        response = self.client.get(reverse('question_list'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/question_list.html')
        self.assertContains(response, 'Test question?')
        self.assertIn('questions', response.context)

    def test_question_create_view_get(self):
        """Test question create view (GET)"""
        response = self.client.get(reverse('question_create'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/question_form.html')
        self.assertContains(response, 'Create')

    def test_question_create_view_post(self):
        """Test question create view (POST)"""
        data = {
            'question_number': '2',
            'question_text': 'New test question?',
            'helper_text': 'New helper text',
            'category': 'New Category'
        }
        response = self.client.post(reverse('question_create'), data)
        
        self.assertEqual(response.status_code, 302)  # Redirect after success
        self.assertTrue(Question.objects.filter(question_number='2').exists())

    def test_question_update_view_get(self):
        """Test question update view (GET)"""
        response = self.client.get(
            reverse('question_update', kwargs={'pk': self.question.pk})
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/question_form.html')
        self.assertContains(response, 'Test question?')
        self.assertContains(response, 'Update')

    def test_question_update_view_post(self):
        """Test question update view (POST)"""
        data = {
            'question_number': '1',
            'question_text': 'Updated question?',
            'helper_text': 'Updated helper',
            'category': 'Updated Category'
        }
        response = self.client.post(
            reverse('question_update', kwargs={'pk': self.question.pk}),
            data
        )
        
        self.assertEqual(response.status_code, 302)
        self.question.refresh_from_db()
        self.assertEqual(self.question.question_text, 'Updated question?')

    def test_question_delete_view_get(self):
        """Test question delete confirmation view (GET)"""
        response = self.client.get(
            reverse('question_delete', kwargs={'pk': self.question.pk})
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/question_confirm_delete.html')

    def test_question_delete_view_post(self):
        """Test question delete view (POST)"""
        question_id = self.question.pk
        response = self.client.post(
            reverse('question_delete', kwargs={'pk': question_id})
        )
        
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Question.objects.filter(pk=question_id).exists())

    def test_question_detail_view(self):
        """Test question detail view"""
        response = self.client.get(
            reverse('question_detail', kwargs={'pk': self.question.pk})
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/question_detail.html')
        self.assertContains(response, 'Test question?')
        self.assertContains(response, 'Test helper text')

    def test_question_detail_with_mappings(self):
        """Test question detail view with mappings"""
        document = Document.objects.create(
            filename='test.pdf',
            file_type='pdf',
            status='completed'
        )
        QuestionDocumentMapping.objects.create(
            question=self.question,
            document=document,
            confidence_score=0.85,
            document_summary='Test summary',
            evidence_locations=[]
        )
        
        response = self.client.get(
            reverse('question_detail', kwargs={'pk': self.question.pk})
        )
        
        self.assertContains(response, 'test.pdf')
        self.assertContains(response, '0.85')


class DocumentViewsTest(TestCase):
    """Test cases for Document views"""

    def setUp(self):
        """Set up test client and data"""
        self.client = Client()
        self.document = Document.objects.create(
            filename='test.pdf',
            file_type='pdf',
            status='completed',
            extracted_text='Sample extracted text'
        )

    def test_document_list_view(self):
        """Test document list view"""
        response = self.client.get(reverse('document_list'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/document_list.html')
        self.assertContains(response, 'test.pdf')
        self.assertIn('documents', response.context)
        self.assertIn('statistics', response.context)

    def test_document_upload_view_get(self):
        """Test document upload view (GET)"""
        response = self.client.get(reverse('document_upload'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/document_upload.html')

    @patch('web.views.process_document_extraction')
    def test_document_upload_view_post(self, mock_extraction):
        """Test document upload view (POST) with mocked extraction"""
        # Create a simple PDF file for testing
        pdf_content = b'%PDF-1.4 test content'
        uploaded_file = SimpleUploadedFile(
            'test_upload.pdf',
            pdf_content,
            content_type='application/pdf'
        )
        
        response = self.client.post(
            reverse('document_upload'),
            {'files': [uploaded_file]},
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Document.objects.filter(filename='test_upload.pdf').exists())
        mock_extraction.assert_called_once()

    def test_document_detail_view(self):
        """Test document detail view"""
        response = self.client.get(
            reverse('document_detail', kwargs={'pk': self.document.pk})
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/document_detail.html')
        self.assertContains(response, 'test.pdf')
        self.assertContains(response, 'Sample extracted text')

    def test_document_detail_with_mappings(self):
        """Test document detail view with mappings"""
        question = Question.objects.create(
            question_number='1',
            question_text='Test question'
        )
        QuestionDocumentMapping.objects.create(
            question=question,
            document=self.document,
            confidence_score=0.75,
            document_summary='Test summary',
            evidence_locations=[]
        )
        
        response = self.client.get(
            reverse('document_detail', kwargs={'pk': self.document.pk})
        )
        
        self.assertContains(response, 'Test question')
        self.assertContains(response, '0.75')

    def test_document_delete_view(self):
        """Test document delete view"""
        document_id = self.document.pk
        response = self.client.post(
            reverse('document_delete', kwargs={'pk': document_id}),
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Document.objects.filter(pk=document_id).exists())

    @patch('web.views.process_document_mapping')
    def test_trigger_mapping_view_success(self, mock_mapping):
        """Test trigger mapping view with mocked mapping service"""
        # Create a question first
        Question.objects.create(
            question_number='1',
            question_text='Test question'
        )
        
        # Mock successful mapping
        mock_mapping.return_value = {
            'success': True,
            'mappings_created': 1
        }
        
        response = self.client.post(
            reverse('document_trigger_mapping', kwargs={'pk': self.document.pk}),
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        mock_mapping.assert_called_once_with(self.document.pk)

    def test_trigger_mapping_view_no_questions(self):
        """Test trigger mapping when no questions exist"""
        response = self.client.post(
            reverse('document_trigger_mapping', kwargs={'pk': self.document.pk}),
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        # Should show error message about no questions


class MappingViewsTest(TestCase):
    """Test cases for Mapping views"""

    def setUp(self):
        """Set up test client and data"""
        self.client = Client()
        self.question = Question.objects.create(
            question_number='1',
            question_text='Test question'
        )
        self.document = Document.objects.create(
            filename='test.pdf',
            file_type='pdf',
            status='completed'
        )
        self.mapping = QuestionDocumentMapping.objects.create(
            question=self.question,
            document=self.document,
            confidence_score=0.85,
            document_summary='Test summary',
            evidence_locations=[
                {'page': 1, 'text': 'Evidence text', 'relevance': 'Relevant'}
            ]
        )

    def test_mapping_list_view(self):
        """Test mapping list view"""
        response = self.client.get(reverse('mapping_list'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/mapping_list.html')
        self.assertContains(response, 'test.pdf')
        self.assertIn('mappings', response.context)
        self.assertIn('statistics', response.context)

    def test_mapping_list_filter_by_status(self):
        """Test mapping list filtered by status"""
        response = self.client.get(reverse('mapping_list'), {'status': 'auto_mapped'})
        
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['current_status'], 'auto_mapped')

    def test_mapping_list_filter_by_confidence(self):
        """Test mapping list filtered by confidence level"""
        response = self.client.get(reverse('mapping_list'), {'confidence': 'high'})
        
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['current_confidence'], 'high')

    def test_mapping_list_search(self):
        """Test mapping list with search query"""
        response = self.client.get(reverse('mapping_list'), {'search': 'test'})
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'test.pdf')

    def test_mapping_detail_view(self):
        """Test mapping detail view"""
        response = self.client.get(
            reverse('mapping_detail', kwargs={'pk': self.mapping.pk})
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'web/mapping_detail.html')
        self.assertContains(response, 'Test summary')
        self.assertContains(response, 'Evidence text')

    def test_mapping_verify_view(self):
        """Test mapping verify view"""
        response = self.client.post(
            reverse('mapping_verify', kwargs={'pk': self.mapping.pk}),
            {'notes': 'Verified by admin'},
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.mapping.refresh_from_db()
        self.assertEqual(self.mapping.mapping_status, 'verified')
        self.assertIn('Verified', self.mapping.notes)

    def test_mapping_reject_view(self):
        """Test mapping reject view"""
        response = self.client.post(
            reverse('mapping_reject', kwargs={'pk': self.mapping.pk}),
            {'notes': 'Not relevant'},
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.mapping.refresh_from_db()
        self.assertEqual(self.mapping.mapping_status, 'rejected')
        self.assertIn('Rejected', self.mapping.notes)

    def test_mapping_update_notes_view(self):
        """Test mapping update notes view"""
        response = self.client.post(
            reverse('mapping_update_notes', kwargs={'pk': self.mapping.pk}),
            {'notes': 'Updated notes'},
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.mapping.refresh_from_db()
        self.assertEqual(self.mapping.notes, 'Updated notes')

    def test_mapping_bulk_verify(self):
        """Test bulk verify mappings"""
        # Create another mapping
        doc2 = Document.objects.create(filename='test2.pdf', file_type='pdf')
        mapping2 = QuestionDocumentMapping.objects.create(
            question=self.question,
            document=doc2,
            confidence_score=0.7,
            document_summary='Summary 2',
            evidence_locations=[]
        )
        
        response = self.client.post(
            reverse('mapping_bulk_action'),
            {
                'action': 'verify',
                'mapping_ids': [self.mapping.pk, mapping2.pk]
            },
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.mapping.refresh_from_db()
        mapping2.refresh_from_db()
        self.assertEqual(self.mapping.mapping_status, 'verified')
        self.assertEqual(mapping2.mapping_status, 'verified')

    def test_mapping_bulk_reject(self):
        """Test bulk reject mappings"""
        doc2 = Document.objects.create(filename='test2.pdf', file_type='pdf')
        mapping2 = QuestionDocumentMapping.objects.create(
            question=self.question,
            document=doc2,
            confidence_score=0.3,
            document_summary='Summary 2',
            evidence_locations=[]
        )
        
        response = self.client.post(
            reverse('mapping_bulk_action'),
            {
                'action': 'reject',
                'mapping_ids': [self.mapping.pk, mapping2.pk]
            },
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.mapping.refresh_from_db()
        mapping2.refresh_from_db()
        self.assertEqual(self.mapping.mapping_status, 'rejected')
        self.assertEqual(mapping2.mapping_status, 'rejected')

    def test_mapping_bulk_delete(self):
        """Test bulk delete mappings"""
        doc2 = Document.objects.create(filename='test2.pdf', file_type='pdf')
        mapping2 = QuestionDocumentMapping.objects.create(
            question=self.question,
            document=doc2,
            confidence_score=0.3,
            document_summary='Summary 2',
            evidence_locations=[]
        )
        mapping2_id = mapping2.pk
        
        response = self.client.post(
            reverse('mapping_bulk_action'),
            {
                'action': 'delete',
                'mapping_ids': [mapping2_id]
            },
            follow=True
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertFalse(QuestionDocumentMapping.objects.filter(pk=mapping2_id).exists())
