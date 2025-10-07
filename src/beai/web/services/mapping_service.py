import json
import logging
import os
import time
from typing import List, Dict, Any, Optional
from django.conf import settings
from byteplussdkarkruntime import Ark
from byteplussdkarkruntime._exceptions import ArkBadRequestError, ArkAPIError
from ..models import Question, Document, QuestionDocumentMapping

logger = logging.getLogger(__name__)
# Create a separate logger for mapping operations
mapping_logger = logging.getLogger('mapping_api')


class DocumentMappingService:
    """AI-powered document to question mapping service using BytePlus ModelArk"""

    def __init__(self):
        self.client = Ark(
            api_key=settings.ARK_API_KEY,
        )
        self.model = "seed-1-6-flash-250715"

    def map_document_to_questions(
        self,
        document_id: str,
        question_ids: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """
        Map a document to relevant questions using AI analysis
        
        Args:
            document_id: UUID of the document to map
            question_ids: Optional list of specific question IDs to map to.
                        If None, maps to all questions.
        
        Returns:
            Dict containing:
                - success: bool
                - mappings_created: int
                - mappings: list of created mapping objects
                - errors: list of any errors encountered
        """
        mapping_logger.info(f"Starting document mapping for document {document_id}")
        
        try:
            # Get document
            document = Document.objects.get(id=document_id)
            
            if not document.extracted_text:
                error_msg = f"Document {document_id} has no extracted text"
                mapping_logger.error(error_msg)
                return {
                    'success': False,
                    'mappings_created': 0,
                    'mappings': [],
                    'errors': [error_msg]
                }
            
            # Get questions
            if question_ids:
                questions = Question.objects.filter(id__in=question_ids)
            else:
                questions = Question.objects.all()
            
            if not questions.exists():
                error_msg = "No questions found to map"
                mapping_logger.error(error_msg)
                return {
                    'success': False,
                    'mappings_created': 0,
                    'mappings': [],
                    'errors': [error_msg]
                }
            
            mapping_logger.info(f"Mapping document to {questions.count()} questions")
            
            # Delete existing mappings for this document to allow re-mapping
            existing_mappings = QuestionDocumentMapping.objects.filter(document=document)
            existing_count = existing_mappings.count()
            
            if existing_count > 0:
                mapping_logger.info(f"Deleting {existing_count} existing mappings for re-mapping")
                existing_mappings.delete()
                mapping_logger.info(f"Successfully deleted {existing_count} existing mappings")
            
            # Build AI prompt
            prompt = self._build_mapping_prompt(document, questions)
            
            # Call AI API
            mapping_logger.debug(f"Sending mapping request to ModelArk API")
            start_time = time.time()
            
            ai_response = self._call_modelark_api(prompt)
            
            api_duration = time.time() - start_time
            mapping_logger.info(f"ModelArk API call completed in {api_duration:.2f}s")
            
            # Parse AI response
            mappings_data = self._parse_ai_response(ai_response, document, questions)
            
            # Save mapping data for debugging
            self._save_mapping_data(document, questions, ai_response, mappings_data, api_duration)
            
            # Create mapping records
            created_mappings = []
            errors = []
            
            for mapping_data in mappings_data:
                try:
                    question = Question.objects.get(question_number=mapping_data['question_number'])
                    
                    # Create new mapping (existing ones were already deleted)
                    mapping = QuestionDocumentMapping.objects.create(
                        question=question,
                        document=document,
                        confidence_score=mapping_data['confidence_score'],
                        document_summary=mapping_data['document_summary'],
                        evidence_locations=mapping_data['evidence_locations'],
                        mapping_status='ai_mapped'
                    )
                    created_mappings.append(mapping)
                    mapping_logger.info(
                        f"Created mapping: Q{question.question_number} → "
                        f"{document.filename} (confidence: {mapping_data['confidence_score']:.2f})"
                    )
                
                except Question.DoesNotExist:
                    error_msg = f"Question {mapping_data['question_number']} not found"
                    errors.append(error_msg)
                    mapping_logger.error(error_msg)
                except Exception as e:
                    error_msg = f"Error creating mapping for Q{mapping_data.get('question_number')}: {str(e)}"
                    errors.append(error_msg)
                    mapping_logger.error(error_msg)
            
            mapping_logger.info(
                f"Mapping completed: {len(created_mappings)} mappings created/updated"
            )
            
            return {
                'success': True,
                'mappings_created': len(created_mappings),
                'mappings': created_mappings,
                'errors': errors
            }
        
        except Document.DoesNotExist:
            error_msg = f"Document {document_id} not found"
            mapping_logger.error(error_msg)
            return {
                'success': False,
                'mappings_created': 0,
                'mappings': [],
                'errors': [error_msg]
            }
        except (ArkBadRequestError, ArkAPIError) as e:
            # Handle API errors (status >= 400)
            error_code = getattr(e, 'code', 'APIError')
            error_message = str(e)
            
            # Extract error details if available
            if hasattr(e, 'response') and hasattr(e.response, 'json'):
                try:
                    error_data = e.response.json()
                    error_info = error_data.get('error', {})
                    error_code = error_info.get('code', error_code)
                    error_message = error_info.get('message', error_message)
                except:
                    pass
            
            # Create user-friendly error message with document name
            formatted_error = f"API Error [{error_code}] for document '{document.filename}': {error_message}"
            mapping_logger.error(formatted_error, exc_info=True)
            
            return {
                'success': False,
                'mappings_created': 0,
                'mappings': [],
                'errors': [formatted_error],
                'error_code': error_code,
                'error_type': 'api_error',
                'document_name': document.filename
            }
        except Exception as e:
            error_msg = f"Unexpected error during mapping: {str(e)}"
            mapping_logger.error(error_msg, exc_info=True)
            return {
                'success': False,
                'mappings_created': 0,
                'mappings': [],
                'errors': [error_msg]
            }

    def _build_mapping_prompt(self, document: Document, questions: List[Question]) -> str:
        """
        Build AI prompt for document-to-question mapping
        
        Args:
            document: Document object with extracted_text
            questions: List of Question objects
        
        Returns:
            Formatted prompt string in Bahasa Indonesia
        """
        # Build document section with structured text if available
        if document.structured_text and 'pages' in document.structured_text:
            doc_text = self._format_structured_text(document.structured_text)
        else:
            doc_text = document.extracted_text
        
        # Build questions section
        questions_section = ""
        for question in questions:
            questions_section += f"\n{question.question_number}. {question.question_text}\n"
            if question.helper_text:
                questions_section += f"   Helper: {question.helper_text}\n"
        
        # Build complete prompt
        prompt = f"""Anda adalah asisten analisis dokumen untuk pengukuran penilaian Indeks Keamanan Informasi. Anda akan memetakan dokumen ke pertanyaan audit keamanan informasi berdasarkan relevansi konten dengan pertanyaan.

# DOKUMEN:
{doc_text}  

# PERTANYAAN:
{questions_section}

# TUGAS:
Untuk setiap pertanyaan, analisis apakah dokumen ini relevan dan berikan:
1. confidence_score (0.0-1.0) - seberapa cocok dokumen ini untuk menjawab pertanyaan. Semakin tinggi nilainya, semakin relevan dokumen tersebut untuk dapat menjawab pertanyaan dan dibahas dengan jelas. Semakin kecil nilainya, semakin sedikit relevansi dokumen tersebut terhadap pertanyaan.

2. document_summary (Bahasa Indonesia) - ringkasan singkat isi dokumen yang relevan dengan pertanyaan (maksimal 2-3 kalimat). Tuliskan alasan juga jika memang tidak ada relevansi.

3. evidence_locations (array) - kutipan spesifik dari dokumen yang mendukung jawaban. Setiap evidence harus memiliki:
   - page: nomor halaman (jika tersedia)
   - paragraph_id: ID paragraf (jika tersedia)
   - text: kutipan teks yang relevan (maksimal 200 karakter)
   - relevance: penjelasan singkat mengapa teks ini relevan

PENTING:
- Hanya analisis pertanyaan yang relevan dengan dokumen
- Jika confidence_score < 0.4, berikan evidence_locations kosong
- Jika confidence_score = 0.0, tidak perlu dibuat mapping-nya untuk pertanyaan tersebut.
- Jika ada evidence, berikan minimal 1-3 kutipan terbaik
- Format response HARUS berupa JSON yang valid

FORMAT RESPONSE (JSON):
{{
  "mappings": [
    {{
      "question_number": "1",
      "confidence_score": 0.8,
      "document_summary": "Dokumen berisi struktur organisasi yang menunjukkan...",
      "evidence_locations": [
        {{
          "page": 1,
          "paragraph_id": "p1_2",
          "text": "Bidang Persandian dan Keamanan Informasi bertanggung jawab...",
          "relevance": "Menunjukkan adanya unit khusus keamanan informasi"
        }}
      ]
    }}
  ]
}}

Berikan response dalam format JSON yang valid."""

        return prompt

    def _format_structured_text(self, structured_text: Dict[str, Any]) -> str:
        """
        Format structured text for AI prompt
        
        Args:
            structured_text: Dict containing pages and paragraphs
        
        Returns:
            Formatted text string
        """
        formatted = ""
        
        for page in structured_text.get('pages', []):
            page_num = page.get('page_number', '?')
            formatted += f"\n[Halaman {page_num}]\n"
            
            for para in page.get('paragraphs', []):
                para_id = para.get('paragraph_id', '')
                text = para.get('text', '')
                formatted += f"{text}\n\n"
        
        return formatted

    def _call_modelark_api(self, prompt: str) -> str:
        """
        Call ModelArk API for document mapping
        
        Args:
            prompt: Formatted prompt string
        
        Returns:
            AI response text
        """
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "Anda adalah asisten analisis dokumen yang ahli dalam menganalisis relevansi dokumen terhadap pertanyaan audit keamanan informasi. Anda selalu memberikan response dalam format JSON yang valid."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,  # Lower temperature for more consistent JSON
                max_tokens=10000,
                timeout=600
            )
            
            response_text = completion.choices[0].message.content
            mapping_logger.debug(f"ModelArk API response received ({len(response_text)} chars)")
            
            # Log API usage if available
            if hasattr(completion, 'usage'):
                usage_info = {
                    "prompt_tokens": getattr(completion.usage, 'prompt_tokens', None),
                    "completion_tokens": getattr(completion.usage, 'completion_tokens', None),
                    "total_tokens": getattr(completion.usage, 'total_tokens', None)
                }
                mapping_logger.debug(f"API Usage: {json.dumps(usage_info)}")
            
            return response_text
        
        except (ArkBadRequestError, ArkAPIError) as e:
            # Log and re-raise API errors for handling at higher level
            mapping_logger.error(f"ModelArk API call failed: {str(e)}", exc_info=True)
            raise
        except Exception as e:
            mapping_logger.error(f"ModelArk API call failed: {str(e)}", exc_info=True)
            raise

    def _parse_ai_response(
        self,
        ai_response: str,
        document: Document,
        questions: List[Question]
    ) -> List[Dict[str, Any]]:
        """
        Parse AI response JSON into mapping data
        
        Args:
            ai_response: Raw AI response text
            document: Document object
            questions: List of Question objects
        
        Returns:
            List of mapping data dictionaries
        """
        try:
            # Try to extract JSON from response (in case there's extra text)
            # Find JSON block
            start_idx = ai_response.find('{')
            end_idx = ai_response.rfind('}') + 1
            
            if start_idx == -1 or end_idx == 0:
                mapping_logger.error("No JSON found in AI response")
                return []
            
            json_str = ai_response[start_idx:end_idx]
            response_data = json.loads(json_str)
            
            mappings = response_data.get('mappings', [])
            
            # Validate and clean mappings
            valid_mappings = []
            for mapping in mappings:
                # Ensure required fields exist
                if not all(key in mapping for key in ['question_number', 'confidence_score']):
                    mapping_logger.warning(f"Skipping invalid mapping: {mapping}")
                    continue
                
                # Ensure confidence_score is float between 0 and 1
                try:
                    mapping['confidence_score'] = float(mapping['confidence_score'])
                    mapping['confidence_score'] = max(0.0, min(1.0, mapping['confidence_score']))
                except (ValueError, TypeError):
                    mapping_logger.warning(f"Invalid confidence_score: {mapping.get('confidence_score')}")
                    continue
                
                # Ensure document_summary exists
                if 'document_summary' not in mapping:
                    mapping['document_summary'] = ""
                
                # Ensure evidence_locations exists and is a list
                if 'evidence_locations' not in mapping:
                    mapping['evidence_locations'] = []
                elif not isinstance(mapping['evidence_locations'], list):
                    mapping['evidence_locations'] = []
                
                valid_mappings.append(mapping)
            
            mapping_logger.info(f"Parsed {len(valid_mappings)} valid mappings from AI response")
            return valid_mappings
        
        except json.JSONDecodeError as e:
            mapping_logger.error(f"Failed to parse AI response as JSON: {str(e)}")
            mapping_logger.debug(f"AI response: {ai_response[:500]}...")
            return []
        except Exception as e:
            mapping_logger.error(f"Error parsing AI response: {str(e)}", exc_info=True)
            return []

    def _save_mapping_data(
        self,
        document: Document,
        questions: List[Question],
        ai_response: str,
        mappings_data: List[Dict[str, Any]],
        processing_time: float
    ):
        """
        Save mapping data to JSON file for debugging
        
        Args:
            document: Document object
            questions: List of Question objects
            ai_response: Raw AI response text
            mappings_data: Parsed mapping data
            processing_time: Time taken to process in seconds
        """
        try:
            # Create mapping_data directory if it doesn't exist
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            mapping_data_dir = os.path.join(base_dir, 'logs', 'mapping_data')
            os.makedirs(mapping_data_dir, exist_ok=True)
            
            # Create mapping info structure
            mapping_info = {
                "document_id": str(document.id),
                "document_filename": document.filename,
                "timestamp": time.time(),
                "model": self.model,
                "total_questions": len(questions),
                "total_mappings_created": len(mappings_data),
                "processing_time": processing_time,
                "questions": [
                    {
                        "question_number": q.question_number,
                        "question_text": q.question_text,
                        "helper_text": q.helper_text or ""
                    }
                    for q in questions
                ],
                "ai_response": ai_response,
                "parsed_mappings": mappings_data
            }
            
            # Save to JSON file
            filename = f"{int(time.time())}_{document.filename}.json"
            filepath = os.path.join(mapping_data_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(mapping_info, f, ensure_ascii=False, indent=2)
            
            mapping_logger.debug(f"Mapping data saved to: {filepath}")
            
        except Exception as e:
            mapping_logger.error(f"Failed to save mapping data: {str(e)}")
