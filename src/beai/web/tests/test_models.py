"""
Tests for Django models: Question, Document, QuestionDocumentMapping
"""
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.db.utils import IntegrityError
from ..models import Question, Document, QuestionDocumentMapping
import uuid


class QuestionModelTest(TestCase):
    """Test cases for the Question model"""

    def setUp(self):
        """Set up test data"""
        self.question_data = {
            'question_number': '1',
            'question_text': 'Apakah instansi memiliki unit keamanan informasi?',
            'helper_text': 'Struktur organisasi yang menunjukkan bidang keamanan informasi',
            'category': 'Governance'
        }

    def test_create_question(self):
        """Test creating a question with all fields"""
        question = Question.objects.create(**self.question_data)
        
        self.assertEqual(question.question_number, '1')
        self.assertEqual(question.question_text, self.question_data['question_text'])
        self.assertEqual(question.helper_text, self.question_data['helper_text'])
        self.assertEqual(question.category, 'Governance')
        self.assertIsNotNone(question.created_at)
        self.assertIsNotNone(question.updated_at)

    def test_question_str_representation(self):
        """Test string representation of Question"""
        question = Question.objects.create(**self.question_data)
        expected = f"1: {self.question_data['question_text'][:50]}..."
        self.assertEqual(str(question), expected)

    def test_question_number_unique(self):
        """Test that question_number must be unique"""
        Question.objects.create(**self.question_data)
        
        with self.assertRaises(IntegrityError):
            Question.objects.create(**self.question_data)

    def test_question_without_helper_text(self):
        """Test creating question without helper text (nullable)"""
        data = self.question_data.copy()
        data['helper_text'] = None
        question = Question.objects.create(**data)
        
        self.assertIsNone(question.helper_text)

    def test_question_without_category(self):
        """Test creating question without category (nullable)"""
        data = self.question_data.copy()
        data['category'] = None
        question = Question.objects.create(**data)
        
        self.assertIsNone(question.category)

    def test_question_ordering(self):
        """Test that questions are ordered by question_number"""
        Question.objects.create(question_number='3', question_text='Question 3')
        Question.objects.create(question_number='1', question_text='Question 1')
        Question.objects.create(question_number='2', question_text='Question 2')
        
        questions = Question.objects.all()
        self.assertEqual(questions[0].question_number, '1')
        self.assertEqual(questions[1].question_number, '2')
        self.assertEqual(questions[2].question_number, '3')


class DocumentModelTest(TestCase):
    """Test cases for the Document model"""

    def setUp(self):
        """Set up test data"""
        self.document_data = {
            'filename': 'test_document.pdf',
            'file_type': 'pdf',
            'status': 'pending'
        }

    def test_create_document(self):
        """Test creating a document"""
        document = Document.objects.create(**self.document_data)
        
        self.assertIsInstance(document.id, uuid.UUID)
        self.assertEqual(document.filename, 'test_document.pdf')
        self.assertEqual(document.file_type, 'pdf')
        self.assertEqual(document.status, 'pending')
        self.assertIsNotNone(document.created_at)

    def test_document_str_representation(self):
        """Test string representation of Document"""
        document = Document.objects.create(**self.document_data)
        expected = f"{document.filename} - pending"
        self.assertEqual(str(document), expected)

    def test_document_status_choices(self):
        """Test document status choices"""
        valid_statuses = ['pending', 'extracting', 'completed', 'failed']
        
        for status in valid_statuses:
            data = self.document_data.copy()
            data['status'] = status
            data['filename'] = f'test_{status}.pdf'
            document = Document.objects.create(**data)
            self.assertEqual(document.status, status)

    def test_document_with_extracted_text(self):
        """Test document with extracted text"""
        document = Document.objects.create(
            **self.document_data,
            extracted_text='Sample extracted text from PDF',
            structured_text={'pages': [{'page_number': 1, 'paragraphs': []}]}
        )
        
        self.assertEqual(document.extracted_text, 'Sample extracted text from PDF')
        self.assertIsInstance(document.structured_text, dict)
        self.assertIn('pages', document.structured_text)

    def test_document_ordering(self):
        """Test that documents are ordered by creation date (newest first)"""
        doc1 = Document.objects.create(filename='doc1.pdf', file_type='pdf')
        doc2 = Document.objects.create(filename='doc2.pdf', file_type='pdf')
        doc3 = Document.objects.create(filename='doc3.pdf', file_type='pdf')
        
        documents = Document.objects.all()
        self.assertEqual(documents[0].id, doc3.id)  # Newest first
        self.assertEqual(documents[1].id, doc2.id)
        self.assertEqual(documents[2].id, doc1.id)


class QuestionDocumentMappingModelTest(TestCase):
    """Test cases for the QuestionDocumentMapping model"""

    def setUp(self):
        """Set up test data"""
        self.question = Question.objects.create(
            question_number='1',
            question_text='Test question',
            helper_text='Test helper'
        )
        self.document = Document.objects.create(
            filename='test.pdf',
            file_type='pdf',
            status='completed',
            extracted_text='Sample text'
        )
        self.mapping_data = {
            'question': self.question,
            'document': self.document,
            'confidence_score': 0.85,
            'document_summary': 'Dokumen berisi informasi tentang struktur organisasi',
            'evidence_locations': [
                {
                    'page': 1,
                    'paragraph_id': 'p1_1',
                    'text': 'Evidence text',
                    'relevance': 'Relevant to question'
                }
            ]
        }

    def test_create_mapping(self):
        """Test creating a question-document mapping"""
        mapping = QuestionDocumentMapping.objects.create(**self.mapping_data)
        
        self.assertEqual(mapping.question, self.question)
        self.assertEqual(mapping.document, self.document)
        self.assertEqual(mapping.confidence_score, 0.85)
        self.assertEqual(mapping.mapping_status, 'auto_mapped')  # Default
        self.assertIsNotNone(mapping.mapped_at)

    def test_mapping_str_representation(self):
        """Test string representation of mapping"""
        mapping = QuestionDocumentMapping.objects.create(**self.mapping_data)
        expected = f"Q{self.question.question_number} → {self.document.filename} (0.85)"
        self.assertEqual(str(mapping), expected)

    def test_mapping_status_choices(self):
        """Test mapping status choices"""
        valid_statuses = ['auto_mapped', 'verified', 'rejected']
        
        for status in valid_statuses:
            # Create new document for each mapping (unique_together constraint)
            doc = Document.objects.create(
                filename=f'test_{status}.pdf',
                file_type='pdf'
            )
            data = self.mapping_data.copy()
            data['document'] = doc
            data['mapping_status'] = status
            
            mapping = QuestionDocumentMapping.objects.create(**data)
            self.assertEqual(mapping.mapping_status, status)

    def test_mapping_unique_together(self):
        """Test that question-document pairs must be unique"""
        QuestionDocumentMapping.objects.create(**self.mapping_data)
        
        with self.assertRaises(IntegrityError):
            QuestionDocumentMapping.objects.create(**self.mapping_data)

    def test_mapping_with_notes(self):
        """Test mapping with user notes"""
        data = self.mapping_data.copy()
        data['notes'] = 'This mapping was verified by admin'
        
        mapping = QuestionDocumentMapping.objects.create(**data)
        self.assertEqual(mapping.notes, 'This mapping was verified by admin')

    def test_mapping_evidence_locations_json(self):
        """Test evidence_locations JSONField"""
        mapping = QuestionDocumentMapping.objects.create(**self.mapping_data)
        
        self.assertIsInstance(mapping.evidence_locations, list)
        self.assertEqual(len(mapping.evidence_locations), 1)
        self.assertIn('page', mapping.evidence_locations[0])
        self.assertIn('text', mapping.evidence_locations[0])

    def test_mapping_cascade_delete_question(self):
        """Test that deleting a question deletes its mappings"""
        mapping = QuestionDocumentMapping.objects.create(**self.mapping_data)
        mapping_id = mapping.id
        
        self.question.delete()
        
        with self.assertRaises(QuestionDocumentMapping.DoesNotExist):
            QuestionDocumentMapping.objects.get(id=mapping_id)

    def test_mapping_cascade_delete_document(self):
        """Test that deleting a document deletes its mappings"""
        mapping = QuestionDocumentMapping.objects.create(**self.mapping_data)
        mapping_id = mapping.id
        
        self.document.delete()
        
        with self.assertRaises(QuestionDocumentMapping.DoesNotExist):
            QuestionDocumentMapping.objects.get(id=mapping_id)

    def test_mapping_ordering(self):
        """Test that mappings are ordered by confidence score (highest first)"""
        doc2 = Document.objects.create(filename='doc2.pdf', file_type='pdf')
        doc3 = Document.objects.create(filename='doc3.pdf', file_type='pdf')
        
        mapping1 = QuestionDocumentMapping.objects.create(
            **{**self.mapping_data, 'confidence_score': 0.5}
        )
        mapping2 = QuestionDocumentMapping.objects.create(
            **{**self.mapping_data, 'document': doc2, 'confidence_score': 0.9}
        )
        mapping3 = QuestionDocumentMapping.objects.create(
            **{**self.mapping_data, 'document': doc3, 'confidence_score': 0.7}
        )
        
        mappings = QuestionDocumentMapping.objects.all()
        self.assertEqual(mappings[0].confidence_score, 0.9)  # Highest first
        self.assertEqual(mappings[1].confidence_score, 0.7)
        self.assertEqual(mappings[2].confidence_score, 0.5)

    def test_related_name_question(self):
        """Test accessing mappings from question using related_name"""
        QuestionDocumentMapping.objects.create(**self.mapping_data)
        
        # Create another mapping for the same question
        doc2 = Document.objects.create(filename='doc2.pdf', file_type='pdf')
        QuestionDocumentMapping.objects.create(
            **{**self.mapping_data, 'document': doc2, 'confidence_score': 0.6}
        )
        
        mappings = self.question.mappings.all()
        self.assertEqual(mappings.count(), 2)

    def test_related_name_document(self):
        """Test accessing mappings from document using related_name"""
        QuestionDocumentMapping.objects.create(**self.mapping_data)
        
        # Create another mapping for the same document
        question2 = Question.objects.create(
            question_number='2',
            question_text='Another question'
        )
        QuestionDocumentMapping.objects.create(
            **{**self.mapping_data, 'question': question2}
        )
        
        mappings = self.document.mappings.all()
        self.assertEqual(mappings.count(), 2)
