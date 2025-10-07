# To Do Development Plan: Evidence Document Mapping System

## Overview - NEW DIRECTION (September 30, 2025)
Django web application for intelligent evidence document mapping to assessment questions (Indeks KAMI). The system uses AI to automatically map uploaded documents to relevant questions based on content analysis, providing confidence scores and specific text evidence with coordinates.

## Project Objective
Build an AI-powered document mapping system that:
1. Manages a list of assessment questions (e.g., Indeks KAMI questions)
2. Extracts text from various document types (PDF, Word, Excel, Images)
3. Uses AI to automatically map documents to relevant questions
4. Provides confidence scores, document summaries, and specific evidence locations
5. Allows users to review and manage document-question mappings

## Core Focus
**PRIMARY FEATURES:**
- Question management (CRUD operations with helpers)
- Document upload and text extraction
- AI-powered document-to-question mapping
- Confidence scoring and evidence highlighting
- Mapping review and management interface
- **Single-user proof-of-concept** (no authentication/login required)

**OUT OF SCOPE (Removed from original plan):**
- User authentication and login system
- Searchable PDF creation
- Complex coordinate overlays on PDFs
- Photo descriptions for non-text images
- Excel/Word support (Phase 2 maybe)


## System Architecture

### Database Tables

**1. Question Table**
```
- id (PK)
- question_text (TextField) - The assessment question
- question_number (CharField) - e.g., "1", "2.a", "3.b.1"
- helper_text (TextField, nullable) - Guidance on what documents should contain
- category (CharField, nullable) - Question category/grouping
- created_at (DateTime)
- updated_at (DateTime)
```

**2. Document Table**
```
- id (PK)
- filename (CharField)
- file (FileField) - Original file
- file_type (CharField) - pdf, jpg, png
- uploaded_at (DateTime)
- status (CharField) - pending, processing, completed, failed
- extracted_text (TextField) - Full extracted text
- structured_text (JSONField) - Text with page/paragraph structure
  Example: {
    "pages": [
      {
        "page_number": 1,
        "paragraphs": [
          {"text": "...", "paragraph_id": "p1_1"},
          {"text": "...", "paragraph_id": "p1_2"}
        ]
      }
    ]
  }
- processing_time (FloatField)
- created_at (DateTime)
```

**3. QuestionDocumentMapping Table**
```
- id (PK)
- question (FK to Question)
- document (FK to Document)
- confidence_score (FloatField) - 0.0 to 1.0
- document_summary (TextField) - AI-generated summary in Bahasa Indonesia
- evidence_locations (JSONField) - Array of specific text locations
  Example: [
    {
      "page": 1,
      "paragraph_id": "p1_3",
      "text": "Struktur organisasi...",
      "relevance": "Menunjukkan adanya bagian keamanan informasi"
    },
    {
      "page": 2,
      "paragraph_id": "p2_1",
      "text": "Bidang persandian...",
      "relevance": "Detail fungsi bagian keamanan"
    }
  ]
- mapping_status (CharField) - auto_mapped, verified, rejected
- mapped_at (DateTime)
- notes (TextField, nullable) - User notes
```

**Note:** No authentication/user system required. Single user with full access to all features.

### Text Extraction Strategy

**Why Extract Text First:**
✅ **Cost Efficient**: Extract once, analyze many times
✅ **Faster Processing**: Text transmission is faster than files
✅ **Better Caching**: Store and reuse extracted text
✅ **Accuracy**: Structured text is cleaner for AI analysis
✅ **Coordinate Preservation**: Maintain page/paragraph structure

**Extraction Workflow:**
1. **PDF Files**: 
   - Try native text extraction (pdfplumber)
   - Preserve page structure
   - If no text or poor quality → OCR via ModelArk
   
2. **Images (.jpg, .png)**:
   - Always use ModelArk OCR
   - Extract text with basic structure
   
3. **Word/Excel** (Phase 2):
   - python-docx for Word
   - openpyxl for Excel

### AI Mapping Workflow

**Process:**
1. User uploads document → System extracts text with structure
2. User triggers mapping → System sends request to ModelArk AI:
   ```
   Input:
   - Document structured text (all pages)
   - All questions (question_text + helper_text)
   
   AI Task:
   - Analyze document against each question
   - Calculate confidence score (0.0-1.0) for each question
   - Generate document summary (Bahasa Indonesia)
   - Extract specific evidence sentences with locations
   ```

3. System receives response and creates mapping records

**AI Prompt Structure:**
```
Anda adalah asisten analisis dokumen untuk pengukuran Indeks KAMI.

DOKUMEN:
[Full structured text with page and paragraph markers]

PERTANYAAN:
1. [Question 1]
   Helper: [Helper text 1]

2. [Question 2]
   Helper: [Helper text 2]

[... all questions ...]

TUGAS:
Untuk setiap pertanyaan, berikan:
1. confidence_score (0.0-1.0) - seberapa cocok dokumen ini menjawab pertanyaan
2. document_summary (Bahasa Indonesia) - ringkasan isi dokumen
3. evidence_locations (array) - kutipan spesifik yang relevan dengan koordinat

Format response: JSON
```


## Phase 0: Cleanup & Refactoring ✅ COMPLETED!

**Status:** All Phase 0 tasks completed successfully. See `PHASE0_COMPLETED.md` for details.

**Summary:**
- ✅ Database reset (migrate zero, delete db.sqlite3, remove old migrations)
- ✅ Dependencies updated (removed pymupdf, added pdfplumber)
- ✅ Created new text_extraction_service.py (simplified, no searchable PDFs)
- ✅ Updated models.py (UploadedFile → Document)
- ✅ Updated tasks.py (process_file_ocr → process_document_extraction)
- ✅ Updated views.py, admin.py, templates (all references updated)
- ✅ Removed old OCR service, test files, and logs
- ✅ Updated settings.py (logging configuration)

**Next:** Ready for Phase 1 - Database Models & Migrations

---

### Original Phase 0 Checklist (Archive)

### 0.1: Analyze Current Code
- [x] **Review existing models.py**:
  - Current: `UploadedFile` model with OCR fields
  - Note: ocr_confidence, ocr_data, ocr_processed_at, ocr_status fields to be removed
  - Plan: Rename to `Document` and simplify

- [x] **Review existing services/ocr_service.py**:
  - Current: Complex OCR service with searchable PDF creation
  - Note: Methods to remove: `create_searchable_pdf()`, `_create_searchable_pdf_from_pdf()`, `_create_searchable_pdf_from_image()`
  - Note: Heavy PyMuPDF (fitz) usage for PDF manipulation
  - Plan: Replace with simpler text extraction service

- [x] **Review existing tasks.py**:
  - Current: `process_file_ocr()` function with searchable PDF logic
  - Note: Lines 48-60 handle searchable PDF creation and file replacement
  - Plan: Simplify to only extract text

- [x] **Review existing views.py**:
  - Current: Basic upload/delete/view functionality
  - Plan: Expand with question and mapping views

### 0.2: Remove Searchable PDF Functionality
- [x] **Clean up services/ocr_service.py**:
  ```python
  # REMOVE these methods:
  - create_searchable_pdf()          # Lines ~315-330
  - _create_searchable_pdf_from_pdf()  # Lines ~333-365
  - _create_searchable_pdf_from_image() # Lines ~367-405
  
  # REMOVE PyMuPDF/fitz usage:
  - import fitz (line 7)
  - All fitz.open() calls
  - All page manipulation code with fitz
  
  # KEEP and REFACTOR:
  - encode_image() method
  - _ocr_image_with_coordinates() → simplify to just return text
  - _save_ocr_data() → simplify structure
  ```

- [ ] **Update tasks.py - Remove PDF creation logic**:
  ```python
  # File: src/beai/web/tasks.py
  # REMOVE lines 48-60:
  # - searchable_pdf_path creation
  # - ocr_service.create_searchable_pdf() call
  # - File replacement logic (os.remove, os.rename)
  
  # KEEP:
  # - File object retrieval
  # - Status updates
  # - Text extraction call (will be updated)
  
  # UPDATE:
  # - Change from ocr_service to text_extraction_service
  # - Update field names (ocr_text → extracted_text)
  # - Remove ocr_data complex structure
  ```

### 0.3: Remove PyMuPDF Dependency
- [ ] **Update pyproject.toml**:
  ```bash
  # Remove pymupdf from dependencies
  rye remove pymupdf
  
  # Add new dependencies
  rye add pdfplumber
  rye sync
  ```

- [ ] **Update services/ocr_service.py imports**:
  ```python
  # REMOVE:
  import fitz  # Line 7
  
  # ADD:
  import pdfplumber
  ```

### 0.4: Simplify OCR Data Storage
- [ ] **Update _save_ocr_data() in ocr_service.py**:
  ```python
  # Current structure (REMOVE):
  {
    "original_file": "...",
    "total_pages": 5,
    "ocr_data": {
      "pages": [
        {
          "page_number": 1,
          "elements": [...],  # Complex coordinate data
          "scale_x": 1.5,
          "scale_y": 1.5
        }
      ]
    }
  }
  
  # New simplified structure:
  {
    "original_file": "...",
    "full_text": "...",
    "structured_text": {
      "pages": [
        {
          "page_number": 1,
          "paragraphs": [
            {"paragraph_id": "p1_1", "text": "..."}
          ]
        }
      ]
    },
    "processing_time": 2.5,
    "model": "seed-1-6-flash-250715"
  }
  ```

### 0.5: Refactor Model Fields
- [ ] **Update models.py - UploadedFile model**:
  ```python
  # File: src/beai/web/models.py
  
  # REMOVE these fields:
  ocr_status = models.CharField(...)        # Line ~25
  ocr_confidence = models.FloatField(...)   # Line ~32
  ocr_processed_at = models.DateTimeField(...) # Line ~34
  ocr_data = models.JSONField(...)          # Line ~35
  
  # RENAME model class:
  # UploadedFile → Document
  
  # UPDATE existing fields:
  status choices: 'raw' → 'pending'
                  'processing' → 'extracting'
                  'ocr_done' → 'completed'
  
  # ADD new fields:
  file_type = models.CharField(max_length=10)
  extracted_text = models.TextField(blank=True)
  structured_text = models.JSONField(default=dict)
  processing_time = models.FloatField(default=0.0)
  ```

- [ ] **Create data migration for existing records**:
  ```python
  # If there's existing data, migrate:
  # - Rename table: web_uploadedfile → web_document
  # - Copy ocr_text → extracted_text
  # - Set default values for new fields
  # - Drop old columns
  ```

### 0.6: Update Existing Views
- [ ] **Refactor views.py - Update model references**:
  ```python
  # File: src/beai/web/views.py
  
  # CHANGE all imports:
  from .models import UploadedFile  →  from .models import Document
  
  # UPDATE all variable names:
  UploadedFile.objects.all()  →  Document.objects.all()
  file_instance  →  document_instance
  
  # UPDATE field references:
  file_obj.ocr_text  →  document.extracted_text
  file_obj.ocr_status  →  document.status
  ```

- [ ] **Update views.py - Remove OCR-specific logic**:
  ```python
  # In FileUploadView.post():
  # REMOVE:
  # - ocr_status field updates
  
  # UPDATE:
  # - Call process_document_extraction() instead of process_file_ocr()
  ```

### 0.7: Clean Up Templates
- [ ] **Update upload.html template**:
  ```html
  <!-- File: src/beai/web/templates/web/upload.html -->
  
  <!-- RENAME file to: document_upload.html -->
  
  <!-- UPDATE references: -->
  <!-- file.ocr_status → document.status -->
  <!-- file.ocr_text → document.extracted_text -->
  
  <!-- REMOVE: -->
  <!-- Any OCR-specific status displays -->
  ```

### 0.8: Update Admin Interface
- [ ] **Update admin.py**:
  ```python
  # File: src/beai/web/admin.py
  
  # CHANGE:
  from .models import UploadedFile  →  from .models import Document
  
  # UPDATE admin registration:
  @admin.register(UploadedFile)  →  @admin.register(Document)
  class UploadedFileAdmin  →  class DocumentAdmin
  
  # UPDATE list_display:
  # Add: 'file_type', 'processing_time'
  # Remove: 'ocr_status', 'ocr_confidence'
  ```

### 0.9: Remove Old Test Files
- [ ] **Clean up test files**:
  ```bash
  # Review and remove/update:
  # - test_ocr.py (if exists)
  # - test_ocr_service.py
  # - test_ocr_logging.py
  
  # Update:
  # - tests.py → update model names and field references
  ```

### 0.10: Clean Up Logs and Data
- [ ] **Clean up old log files**:
  ```bash
  # Review and optionally archive:
  # - src/beai/logs/ocr_api.log
  # - src/beai/logs/ocr_data/*.json (old OCR response files)
  
  # Keep directory structure for new logs:
  # - logs/extraction.log (new)
  # - logs/mapping.log (new)
  ```

### 0.11: Update Settings
- [ ] **Update settings.py**:
  ```python
  # File: src/beai/core/settings.py
  
  # UPDATE logging configuration:
  # RENAME logger 'ocr_api' → 'extraction'
  # ADD logger 'mapping'
  
  # REMOVE OCR-specific settings if any
  
  # ADD new settings:
  # MAPPING_MIN_CONFIDENCE = 0.3
  # MAPPING_BATCH_SIZE = 100
  ```

### 0.12: Reset Database and Migrations
- [ ] **Clean slate approach** (Using rye):
  ```bash
  # Navigate to project
  cd /Users/ircham/dev/projects/beai
  
  # IMPORTANT: Migrate to zero FIRST (while db still exists)
  rye run python src/beai/manage.py migrate web zero
  
  # Now delete the database
  rm src/beai/db.sqlite3
  
  # Remove old migration files (keep __init__.py)
  rm src/beai/web/migrations/0*.py
  
  # Verify clean slate
  ls src/beai/web/migrations/  # Should only show __init__.py
  ```

---

## Development Tasks

### Phase 1: Database Models & Migrations ✅ COMPLETED!
- [x] **Create Question model** (`models.py`):
  - Fields: id, question_text, question_number, helper_text, category, created_at, updated_at
  - Add __str__ method
  - Add ordering by question_number
  
- [x] **Refactor Document model** (formerly UploadedFile):
  - Already done in Phase 0
  - UUID primary key, filename, file_type, status, extracted_text, structured_text, processing_time
  
- [x] **Create QuestionDocumentMapping model**:
  - Fields: id, question (FK), document (FK), confidence_score, document_summary, evidence_locations (JSONField)
  - Fields: mapping_status, mapped_at, notes (NO user authentication needed)
  - Add Meta: unique_together = ['question', 'document']
  - Add __str__ method
  
- [x] **Create fresh migrations** (using rye):
  ```bash
  # Created 0001_initial.py with all three models
  rye run python src/beai/manage.py makemigrations
  
  # Applied migrations successfully
  rye run python src/beai/manage.py migrate
  
  # NO superuser needed - proof-of-concept without authentication
  ```

**Note:** This is a proof-of-concept project with NO authentication. Users access the main page directly without login.

### Phase 2: Text Extraction Service ✅ COMPLETED (from Phase 0)!
- [x] **Create `text_extraction_service.py`** (new file):
  - Class: TextExtractionService ✅
  - Method: `extract_text(file_path)` → returns (text, structured_text, processing_time) ✅
  - Method: `_process_pdf()` → pdfplumber for PDFs ✅
  - Method: `_process_image()` → ModelArk OCR for images ✅
  - Method: `_ocr_via_modelark()` → simplified OCR call ✅
  - Comprehensive logging ✅
  
- [x] **Update `tasks.py`** for document processing:
  - Function: `process_document_extraction(document_id)` ✅
  - All functionality complete from Phase 0 ✅

- [x] **Install required libraries** (using rye):
  - pdfplumber ✅ (installed in Phase 0)
  
**Status:** Text extraction fully functional!

### Phase 3: Document Mapping Service ✅ COMPLETED!
- [x] **Create `mapping_service.py`** (new file):
  - Class: DocumentMappingService ✅
  - Method: `map_document_to_questions(document_id, question_ids=None)` ✅
    - Get document structured_text ✅
    - Get all questions (or specified questions) ✅
    - Build AI prompt with document + questions ✅
    - Call ModelArk API ✅
    - Parse response (confidence scores, summaries, evidence) ✅
    - Create QuestionDocumentMapping records ✅
    - Return mapping results ✅
  
  - Method: `_build_mapping_prompt(document, questions)` ✅
    - Create structured prompt for AI in Bahasa Indonesia ✅
    - Include document text with page markers ✅
    - Include all questions with helpers ✅
    - Clear instructions for JSON response ✅
  
  - Method: `_parse_ai_response(ai_response)` ✅
    - Parse AI JSON response ✅
    - Validate structure ✅
    - Extract confidence scores and evidence ✅
  
  - Add detailed logging for AI interactions ✅

- [x] **Update ModelArk API integration**:
  - Create dedicated prompt for mapping analysis ✅
  - Define expected JSON response schema ✅
  - Handle rate limiting and errors ✅
  - Log all API calls for debugging ✅
  
- [x] **Update `tasks.py`**:
  - Added `process_document_mapping()` function ✅
  - Validates document status and extracted_text ✅
  - Calls DocumentMappingService ✅
  - Logs mapping results ✅

**Status:** AI-powered document mapping service fully functional! Uses BytePlus ModelArk API with Bahasa Indonesia prompts.

### Phase 4: Question Management Views ✅ COMPLETED!
- [x] **Create Question CRUD views** (`views.py`):
  - `QuestionListView` (GET) - Display all questions ✅
  - `QuestionCreateView` (GET/POST) - Create new question ✅
  - `QuestionUpdateView` (GET/POST) - Edit question ✅
  - `QuestionDeleteView` (POST) - Delete question ✅
  - `QuestionDetailView` (GET) - View question with mapped documents ✅

- [x] **Update `urls.py`** for questions:
  - `/questions/` - List all questions ✅
  - `/questions/create/` - Create question ✅
  - `/questions/<id>/edit/` - Edit question ✅
  - `/questions/<id>/delete/` - Delete question ✅
  - `/questions/<id>/` - Question detail ✅

- [x] **Create templates**:
  - `question_list.html` - Table of questions with actions ✅
  - `question_form.html` - Create/edit form ✅
  - `question_detail.html` - Question + mapped documents ✅
  - `question_confirm_delete.html` - Delete confirmation ✅

- [x] **Update navigation**:
  - Updated `base.html` with navigation menu ✅
  - Added Questions link ✅
  - Added message display system ✅

**Status:** Complete CRUD functionality for questions with clean UI!

### Phase 5: Document Management Views ✅ COMPLETED!
- [x] **Update document views** (`views.py`):
  - `DocumentUploadView` - Upload single/bulk documents ✅
  - `DocumentListView` - List all documents with status ✅
  - `DocumentDetailView` - View document + extracted text + mappings ✅
  - `DocumentDeleteView` - Delete document ✅
  - `TriggerMappingView` - Trigger AI mapping for document ✅

- [x] **Update `urls.py`** for documents:
  - `/` - Document list (homepage) ✅
  - `/documents/` - List documents ✅
  - `/documents/upload/` - Upload documents ✅
  - `/documents/<id>/` - Document detail ✅
  - `/documents/<id>/delete/` - Delete document ✅
  - `/documents/<id>/map/` - Trigger mapping ✅

- [x] **Create templates**:
  - `document_list.html` - Statistics dashboard + paginated list ✅
  - `document_upload.html` - Drag-drop upload with validation ✅
  - `document_detail.html` - Document info + extracted text + mappings ✅

- [x] **Update navigation**:
  - Updated `base.html` to use document_list ✅
  - Active state for all document views ✅

**Status:** Complete document management with AI mapping trigger!

### Phase 6: Mapping Review Interface ✅ COMPLETED!
- [x] **Create mapping management views**:
  - `MappingListView` - View all mappings with filtering (status, confidence, search) ✅
  - `MappingDetailView` - Detailed view with evidence and actions ✅
  - `MappingVerifyView` - Verify mapping (change status to verified) ✅
  - `MappingRejectView` - Reject mapping with notes ✅
  - `MappingUpdateNotesView` - Update mapping notes ✅
  - `MappingBulkActionView` - Bulk operations (verify/reject/reset/delete) ✅

- [x] **Update `urls.py`** for mappings:
  - `/mappings/` - List all mappings ✅
  - `/mappings/<id>/` - Mapping detail ✅
  - `/mappings/<id>/verify/` - Verify mapping ✅
  - `/mappings/<id>/reject/` - Reject mapping ✅
  - `/mappings/<id>/notes/` - Update notes ✅
  - `/mappings/bulk/` - Bulk actions ✅

- [x] **Create templates**:
  - `mapping_list.html` - List with filters, search, bulk actions, statistics dashboard ✅
  - `mapping_detail.html` - Detail with evidence display, notes, verify/reject actions ✅

- [x] **Features implemented**:
  - Advanced filtering (status, confidence level, text search) ✅
  - Bulk operations with checkboxes ✅
  - Statistics dashboard (7 cards) ✅
  - Modal dialogs for reject reason and notes ✅
  - Evidence display with page numbers ✅
  - Related mappings section ✅
  - Integration with Django messages ✅

**Status:** Complete mapping review and management system with all features!

### Phase 7: Frontend Templates Polish ✅ COMPLETED!
- [x] **CSS Design System** (`main.css`):
  - CSS variables for colors, typography, spacing, shadows ✅
  - Component library (buttons, cards, badges, alerts, forms, tables) ✅
  - Responsive utilities and media queries ✅
  - Loading states and animations ✅
  - Print-friendly styles ✅

- [x] **Navigation Component** (`navigation.css`):
  - Sticky navigation with mobile hamburger menu ✅
  - Keyboard navigation and ARIA support ✅
  - Touch-friendly tap targets (44x44px min) ✅
  - Responsive breakpoints (mobile, tablet, desktop) ✅

- [x] **Reusable Components** (`components.css`):
  - Modal with focus trap and keyboard navigation ✅
  - Dropdown with ARIA and keyboard support ✅
  - Tooltip positioning ✅
  - Pagination component ✅

- [x] **Enhanced JavaScript** (`main.js`):
  - Loading overlay with screen reader announcements ✅
  - Modal management class with focus trap ✅
  - Dropdown management with keyboard navigation ✅
  - Mobile navigation toggle ✅
  - Alert auto-dismiss functionality ✅
  - Form validation with real-time feedback ✅
  - Accessibility utilities (announce, trapFocus) ✅
  - Performance utilities (debounce, formatFileSize) ✅

- [x] **Updated Base Template** (`base.html`):
  - Skip to main content link ✅
  - Semantic HTML5 (nav, main) ✅
  - ARIA landmarks and labels ✅
  - Mobile-responsive navigation ✅
  - Screen reader announcements ✅
  - Auto-dismissing messages ✅

- [x] **Accessibility Features**:
  - WCAG 2.1 AA compliance ✅
  - Keyboard navigation (Tab, Arrow keys, ESC) ✅
  - Screen reader support (ARIA, live regions) ✅
  - High contrast ratios (4.5:1 minimum) ✅
  - Focus visible indicators ✅
  - Touch-friendly targets ✅

- [x] **Performance Optimizations**:
  - Debounced event handlers ✅
  - Hardware-accelerated animations ✅
  - Efficient CSS selectors ✅
  - No external dependencies ✅
  - Small bundle size (~15KB JS, ~37KB CSS) ✅

**Status:** Complete frontend design system with accessibility and responsive design!

### Phase 8: Admin Interface
- [ ] **Update `admin.py`**:
  - Register Question model with search/filter
  - Register Document model with search/filter
  - Register QuestionDocumentMapping with search/filter
  - Add inline editing where appropriate
  - Add custom actions (trigger mapping, bulk verify)

### Phase 9: Testing & Validation
- [ ] **Create test data**:
  - Add sample Indeks KAMI questions
  - Upload sample documents (SK, organizational structure, policies)

- [ ] **Manual testing workflow**:
  - Create questions with helpers
  - Upload PDF documents
  - Verify text extraction quality
  - Trigger document mapping
  - Review confidence scores
  - Check evidence locations
  - Verify/reject mappings
  - Test edge cases (empty docs, multiple mappings)

- [ ] **Logging verification**:
  - Check extraction logs
  - Check AI API call logs
  - Check mapping creation logs
  - Verify error handling logs

### Phase 10: Configuration & Polish
- [ ] **Update `settings.py`**:
  - Configure ModelArk API settings
  - Update logging for new services
  - Add mapping-specific settings (min confidence threshold)
  - Configure file upload limits

- [ ] **Create management commands**:
  - `python manage.py extract_documents` - Batch extract pending docs
  - `python manage.py map_documents` - Batch map documents to questions
  - `python manage.py import_questions` - Import questions from CSV

- [ ] **Update documentation**:
  - Update README.md with new features
  - Document AI prompt structure
  - Document database schema
  - Add user guide for mapping workflow

- [ ] **Clean up old code**:
  - Remove old searchable PDF code
  - Remove unused imports
  - Clean up old test files
  - Remove old migrations if safe


## Implementation Priority Order
1. **Phase 0** - 🔴 **CLEANUP & REFACTORING** (Remove old code, fresh start with rye)
2. **Phase 1** - Database models and fresh migrations (foundation)
3. **Phase 2** - Text extraction service (get text from docs)
4. **Phase 3** - Document mapping service (AI analysis)
5. **Phase 4** - Question management (CRUD)
6. **Phase 5** - Document management (upload + view)
7. **Phase 6** - Mapping review interface (verify mappings)
8. **Phase 7** - Frontend templates (UI)
9. **Phase 8** - Admin interface (quick management)
10. **Phase 9** - Testing (validate workflow)
11. **Phase 10** - Polish (documentation + cleanup)

## Key Technical Decisions

**Text Extraction Approach:**
✅ Extract text FIRST, then analyze (more efficient)
✅ Store structured text with page/paragraph info
✅ Use pdfplumber for PDFs (lighter than PyMuPDF)
✅ Use ModelArk OCR for images and fallback

**AI Mapping Approach:**
✅ Send text to AI (not files) - faster and cheaper
✅ Batch process: one API call per document for all questions
✅ Store confidence scores for ranking
✅ Store evidence locations for highlighting

**Database Design:**
✅ Three main tables: Question, Document, QuestionDocumentMapping
✅ Many-to-many through model (mapping table)
✅ JSONField for structured data (flexible)
✅ Support verification workflow (auto_mapped → verified/rejected)

**Logging Strategy:**
- INFO: Document uploads, extraction complete, mapping created
- DEBUG: Extraction details, AI requests/responses, processing steps
- ERROR: Extraction failures, API errors, validation errors
- Store logs in separate files for easier debugging

## User Workflows

### Workflow 1: Setup Questions
1. Admin creates questions in database
2. Adds helper text for each question
3. Questions appear in question list

### Workflow 2: Upload & Map Documents
1. User uploads document (PDF/image)
2. System extracts text automatically (async)
3. User clicks "Map to Questions" button
4. System sends text + questions to AI
5. AI returns confidence scores + evidence
6. System creates mapping records
7. User reviews mappings in list

### Workflow 3: Review Mappings
1. User views mapping list (sorted by confidence)
2. Clicks mapping to see details
3. Views document summary + evidence locations
4. Evidence is highlighted in document
5. User verifies or rejects mapping
6. Adds notes if needed

### Workflow 4: Question Detail View
1. User views specific question
2. Sees all mapped documents (sorted by confidence)
3. Clicks document to view evidence
4. Can verify/reject from this view

## Example Data

**Sample Question:**
```
Question #1:
"Apakah instansi/perusahaan anda memiliki fungsi atau bagian yang secara 
spesifik mempunyai tugas dan tanggungjawab mengelola keamanan informasi 
dan menjaga kepatuhannya?"

Helper:
"Struktur organisasi dinas komunikasi dan informatika yang terdapat bidang 
persandian didalamnya, terdapat bidang persandian, terdapat bidang 
keamanan informasi"
```

**Sample Document Structure:**
```json
{
  "pages": [
    {
      "page_number": 1,
      "paragraphs": [
        {
          "paragraph_id": "p1_1",
          "text": "STRUKTUR ORGANISASI\nDINAS KOMUNIKASI DAN INFORMATIKA"
        },
        {
          "paragraph_id": "p1_2",
          "text": "Kepala Dinas\n- Sekretariat\n- Bidang Persandian\n- Bidang Keamanan Informasi"
        }
      ]
    },
    {
      "page_number": 2,
      "paragraphs": [
        {
          "paragraph_id": "p2_1",
          "text": "TUPOKSI BIDANG KEAMANAN INFORMASI\n1. Mengelola keamanan informasi\n2. Menjaga kepatuhan..."
        }
      ]
    }
  ]
}
```

**Sample Mapping Response:**
```json
{
  "document_summary": "Dokumen ini berisi struktur organisasi Dinas Komunikasi dan Informatika yang memiliki Bidang Keamanan Informasi dengan tupoksi mengelola keamanan informasi dan menjaga kepatuhan.",
  "mappings": [
    {
      "question_id": 1,
      "confidence_score": 0.95,
      "evidence_locations": [
        {
          "page": 1,
          "paragraph_id": "p1_2",
          "text": "Bidang Persandian\n- Bidang Keamanan Informasi",
          "relevance": "Menunjukkan adanya bagian khusus untuk keamanan informasi"
        },
        {
          "page": 2,
          "paragraph_id": "p2_1",
          "text": "Mengelola keamanan informasi\n2. Menjaga kepatuhan",
          "relevance": "Tupoksi yang sesuai dengan pertanyaan"
        }
      ]
    },
    {
      "question_id": 2,
      "confidence_score": 0.45,
      "evidence_locations": []
    }
  ]
}
```


## Files to be Modified/Created

**New Files:**
- `src/beai/web/models.py` - Add Question and QuestionDocumentMapping models
- `src/beai/web/services/text_extraction_service.py` - New text extraction service
- `src/beai/web/services/mapping_service.py` - New document mapping service
- `src/beai/web/templates/web/question_list.html`
- `src/beai/web/templates/web/question_form.html`
- `src/beai/web/templates/web/question_detail.html`
- `src/beai/web/templates/web/mapping_list.html`
- `src/beai/web/templates/web/mapping_detail.html`
- `src/beai/web/management/commands/extract_documents.py`
- `src/beai/web/management/commands/map_documents.py`
- `src/beai/web/management/commands/import_questions.py`

**Modified Files:**
- `src/beai/web/models.py` - Rename UploadedFile → Document, simplify fields
- `src/beai/web/tasks.py` - Update for text extraction only
- `src/beai/web/views.py` - Add question/mapping views
- `src/beai/web/urls.py` - Add new routes
- `src/beai/web/admin.py` - Register new models
- `src/beai/web/templates/web/base.html` - Add navigation
- `src/beai/web/templates/web/upload.html` - Rename to document_upload.html
- `src/beai/web/templates/web/document_list.html` - Update layout
- `src/beai/web/templates/web/document_detail.html` - Add mappings section
- `src/beai/web/static/web/css/styles.css` - Add new styles
- `src/beai/web/static/web/js/upload.js` - Add mapping triggers
- `pyproject.toml` - Update dependencies
- `src/beai/core/settings.py` - Update logging config

**Deleted Files:**
- `src/beai/web/services/ocr_service.py` - Replaced by text_extraction_service.py

**Migration Files:**
- `src/beai/web/migrations/000X_rename_uploadedfile_document.py`
- `src/beai/web/migrations/000X_add_question_model.py`
- `src/beai/web/migrations/000X_add_mapping_model.py`

## Command Reference (Using Rye)
```bash
# Install/remove dependencies
rye add pdfplumber
rye remove pymupdf
rye sync

# Database operations
rye run python src/beai/manage.py migrate web zero  # Reset migrations
rye run python src/beai/manage.py makemigrations    # Create migrations
rye run python src/beai/manage.py migrate           # Apply migrations
rye run python src/beai/manage.py createsuperuser   # Create admin user

# Run Django development server
rye run python src/beai/manage.py runserver

# Management commands (to be created)
rye run python src/beai/manage.py extract_documents
rye run python src/beai/manage.py map_documents
rye run python src/beai/manage.py import_questions questions.csv

# View logs
tail -f src/beai/logs/django.log
tail -f src/beai/logs/extraction.log
tail -f src/beai/logs/mapping.log

# Database shell (for debugging)
rye run python src/beai/manage.py dbshell
rye run python src/beai/manage.py shell
```

## Progress Tracking

**Phase 0: Cleanup & Refactoring** 🔴 MUST DO FIRST!
- [ ] Analyze current code
- [ ] Remove searchable PDF functionality
- [ ] Remove PyMuPDF dependency (rye remove)
- [ ] Simplify OCR data storage
- [ ] Refactor model fields
- [ ] Update existing views
- [ ] Clean up templates
- [ ] Update admin interface
- [ ] Remove old test files
- [ ] Clean up logs and data
- [ ] Update settings
- [ ] Reset database and migrations (migration zero + delete db.sqlite3)

**Phase 1: Database Models** ⏳
- [ ] Create Question model
- [ ] Refactor Document model (rename from UploadedFile)
- [ ] Create QuestionDocumentMapping model
- [ ] Create fresh migrations (rye run makemigrations)
- [ ] Apply migrations (rye run migrate)
- [ ] Create superuser (rye run createsuperuser)

**Phase 2: Text Extraction** ⏳
- [ ] Create text_extraction_service.py
- [ ] Implement PDF extraction (pdfplumber)
- [ ] Implement image OCR (ModelArk)
- [ ] Update tasks.py
- [ ] Test extraction quality

**Phase 3: Document Mapping** ⏳
- [ ] Create mapping_service.py
- [ ] Implement AI prompt builder
- [ ] Implement ModelArk API integration
- [ ] Implement response parser
- [ ] Test mapping accuracy

**Phase 4: Question Management** ⏳
- [ ] Create question CRUD views
- [ ] Create question templates
- [ ] Update URLs
- [ ] Test question workflow

**Phase 5: Document Management** ⏳
- [ ] Update document views
- [ ] Create document templates
- [ ] Add mapping trigger
- [ ] Test document workflow

**Phase 6: Mapping Review** ⏳
- [ ] Create mapping views
- [ ] Create mapping templates
- [ ] Add verification workflow
- [ ] Test mapping review

**Phase 7: Frontend** ⏳
- [ ] Update base template
- [ ] Update CSS for new layouts
- [ ] Update JavaScript for interactions
- [ ] Test responsive design

**Phase 8: Admin Interface** ⏳
- [ ] Register all models in admin
- [ ] Add custom admin actions
- [ ] Test admin workflow

**Phase 9: Testing** ⏳
- [ ] Create sample questions
- [ ] Upload sample documents
- [ ] Test full workflow
- [ ] Verify logging

**Phase 10: Polish** ⏳
- [ ] Create management commands
- [ ] Update settings
- [ ] Clean up old code
- [ ] Update documentation

---

## Detailed Code Removal Checklist

### File: src/beai/web/services/ocr_service.py
```python
# Lines to REMOVE/REFACTOR:

❌ Line 7: import fitz  # PyMuPDF - no longer needed

❌ Lines ~73-105 (_process_pdf method):
   # Remove fitz-based page rendering
   # Remove scale_x, scale_y calculation
   # Remove temporary image creation
   # Replace with pdfplumber text extraction

❌ Lines ~110-121 (_process_image method):
   # Remove temporary PDF creation from images
   # Simplify to direct OCR call

❌ Lines ~193-308 (_ocr_image_with_coordinates):
   # Remove complex JSON schema for coordinates
   # Simplify to return plain text + basic structure

❌ Lines ~315-330 (create_searchable_pdf):
   # DELETE entire method - not needed

❌ Lines ~333-365 (_create_searchable_pdf_from_pdf):
   # DELETE entire method - not needed

❌ Lines ~367-405 (_create_searchable_pdf_from_image):
   # DELETE entire method - not needed

✅ KEEP and REFACTOR:
   - encode_image() - still useful
   - _save_ocr_data() - simplify structure
   - Basic OCR functionality
```

### File: src/beai/web/tasks.py
```python
# Lines to REMOVE:

❌ Lines 48-60:
   # Create searchable PDF
   searchable_pdf_path = file_path.replace(...)
   
   # For PDFs, create searchable version
   if file_path.lower().endswith('.pdf'):
       logger.info(f"Creating searchable PDF...")
       ocr_service.create_searchable_pdf(...)
       
       # Replace original file with searchable version
       if os.path.exists(searchable_pdf_path):
           os.remove(file_path)
           os.rename(searchable_pdf_path, file_path)

✅ UPDATE:
   # Line 10: from .services.ocr_service import OCRService
   →  from .services.text_extraction_service import TextExtractionService
   
   # Line 36: ocr_service = OCRService()
   →  extraction_service = TextExtractionService()
   
   # Line 39: ocr_text, ocr_data = ocr_service.process_file(file_path)
   →  extracted_text, structured_text, processing_time = extraction_service.extract_text(file_path)
   
   # Lines 62-69: Update field names
   file_obj.ocr_text = ocr_text  →  document.extracted_text = extracted_text
   file_obj.ocr_data = ocr_data  →  document.structured_text = structured_text
   file_obj.ocr_status = 'completed'  →  document.status = 'completed'
```

### File: src/beai/web/models.py
```python
# Fields to REMOVE from UploadedFile model:

❌ Line ~25: ocr_status = models.CharField(...)
❌ Line ~32: ocr_confidence = models.FloatField(...)
❌ Line ~34: ocr_processed_at = models.DateTimeField(...)
❌ Line ~35: ocr_data = models.JSONField(...)

# Model to RENAME:
❌ class UploadedFile(models.Model):
✅ class Document(models.Model):

# Fields to ADD:
✅ file_type = models.CharField(max_length=10)
✅ extracted_text = models.TextField(blank=True)
✅ structured_text = models.JSONField(default=dict)
✅ processing_time = models.FloatField(default=0.0)

# Status choices to UPDATE:
❌ ('raw', 'Raw'),
✅ ('pending', 'Pending'),

❌ ('processing', 'Processing'),
✅ ('extracting', 'Extracting'),

❌ ('ocr_done', 'OCR Done'),
✅ ('completed', 'Completed'),
```

### File: src/beai/web/views.py
```python
# Imports to UPDATE:

❌ from .models import UploadedFile
✅ from .models import Document

# References to UPDATE throughout file:

❌ UploadedFile.objects.all()
✅ Document.objects.all()

❌ file_instance = UploadedFile(...)
✅ document_instance = Document(...)

❌ file_obj = get_object_or_404(UploadedFile, id=file_id)
✅ document = get_object_or_404(Document, id=document_id)

# Task call to UPDATE:
❌ process_file_ocr(file_instance.id)
✅ process_document_extraction(document_instance.id)
```

### File: src/beai/web/admin.py
```python
# Update model registration:

❌ from .models import UploadedFile
✅ from .models import Document, Question, QuestionDocumentMapping

❌ @admin.register(UploadedFile)
❌ class UploadedFileAdmin(admin.ModelAdmin):
✅ @admin.register(Document)
✅ class DocumentAdmin(admin.ModelAdmin):

# Update list_display:
❌ list_display = ['id', 'filename', 'status', 'ocr_status', 'uploaded_at']
✅ list_display = ['id', 'filename', 'file_type', 'status', 'processing_time', 'uploaded_at']
```

### File: src/beai/web/templates/web/upload.html
```html
<!-- Template to RENAME: -->
❌ upload.html
✅ document_upload.html

<!-- References to UPDATE: -->
❌ {% for file in files %}
✅ {% for document in documents %}

❌ {{ file.filename }}
✅ {{ document.filename }}

❌ {{ file.ocr_status }}
✅ {{ document.status }}

❌ {{ file.ocr_text|truncatewords:20 }}
✅ {{ document.extracted_text|truncatewords:20 }}
```

### File: pyproject.toml
```toml
# Dependencies to REMOVE:
❌ "pymupdf>=1.26.4",

# Dependencies to ADD:
✅ "pdfplumber>=0.10.0",
```

### File: src/beai/core/settings.py
```python
# Logging configuration to UPDATE:

❌ 'ocr_api': {
❌     'handlers': ['ocr_api_file'],
❌     'level': 'DEBUG',
❌     'propagate': False,
❌ },

✅ 'extraction': {
✅     'handlers': ['extraction_file'],
✅     'level': 'DEBUG',
✅     'propagate': False,
✅ },
✅ 'mapping': {
✅     'handlers': ['mapping_file'],
✅     'level': 'DEBUG',
✅     'propagate': False,
✅ },

# Handler to UPDATE:
❌ 'ocr_api_file': {
❌     'class': 'logging.FileHandler',
❌     'filename': BASE_DIR / 'logs' / 'ocr_api.log',
❌     'formatter': 'ocr_api',
❌     'encoding': 'utf-8',
❌ },

✅ 'extraction_file': {
✅     'class': 'logging.FileHandler',
✅     'filename': BASE_DIR / 'logs' / 'extraction.log',
✅     'formatter': 'verbose',
✅     'encoding': 'utf-8',
✅ },
✅ 'mapping_file': {
✅     'class': 'logging.FileHandler',
✅     'filename': BASE_DIR / 'logs' / 'mapping.log',
✅     'formatter': 'verbose',
✅     'encoding': 'utf-8',
✅ },
```

### Migration Strategy
```bash
# Step 1: Create migration to rename model
rye run python src/beai/manage.py makemigrations --name rename_uploadedfile_to_document

# Step 2: Create migration to remove old fields
rye run python src/beai/manage.py makemigrations --name remove_ocr_fields

# Step 3: Create migration to add new fields
rye run python src/beai/manage.py makemigrations --name add_extraction_fields

# Step 4: Create migration for new models
rye run python src/beai/manage.py makemigrations --name add_question_and_mapping_models

# Step 5: Apply all migrations
rye run python src/beai/manage.py migrate
```

### Testing After Cleanup
```bash
# 1. Verify migrations applied successfully
rye run python src/beai/manage.py showmigrations

# 2. Test model in shell
rye run python src/beai/manage.py shell
>>> from web.models import Document
>>> Document.objects.count()

# 3. Test server starts without errors
rye run python src/beai/manage.py runserver

# 4. Test admin interface
# Visit: http://127.0.0.1:8000/admin/
# Verify Document model appears

# 5. Test file upload still works
# Upload a test file and verify no errors
```

---
**Last Updated:** September 30, 2025
**Status:** Ready to start - Phase 0 cleanup detailed
**Focus:** Evidence document mapping for Indeks KAMI assessment
**Next Step:** Execute Phase 0 cleanup before any new development
