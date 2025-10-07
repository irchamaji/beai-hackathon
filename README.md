# BeAI - Evidence Document Mapping System

> 🚀 **Production Ready!** Complete Docker deployment with PostgreSQL and HTTPS/SSL

A Django web application for uploading files with automatic OCR (Optical Character Recognition) processing to create searchable PDFs.

## 🎯 Quick Start

### For Development
```bash
rye sync
rye run python src/beai/manage.py runserver
```

### For Production Deployment
```bash
# 1. Edit environment
nano .env.production

# 2. Deploy to VPS
./deploy.sh

# 3. Set up SSL
ssh beai@your-server-ip
cd ~/app
./init-letsencrypt.sh
```

**📚 Complete Documentation:**
[.gitignored]

---

## Features

- **File Upload**: Drag-and-drop file upload interface
- **Multiple File Types**: Support for PDF, DOC/DOCX, and image files (JPG, PNG)
- **Modal File Viewer**: In-browser preview for PDFs and images
- **OCR Processing**: Automatic text extraction using ModelArk API
- **Searchable PDFs**: Create PDFs with invisible text overlay for native search functionality
- **Real-time Status**: Live updates on file processing status
- **Evidence Mapping**: AI-powered mapping of documents to questions
- **Bulk Operations**: Process multiple documents simultaneously

## Production Stack

- **Database:** PostgreSQL 16 (production) / SQLite (development)
- **Web Server:** Gunicorn with 3 workers
- **Reverse Proxy:** Nginx Alpine
- **SSL/TLS:** Let's Encrypt with auto-renewal
- **Containerization:** Docker Compose
- **Static Files:** WhiteNoise + Nginx
- **Environment:** django-environ for configuration

## Supported File Types

- **PDF**: Direct viewing and OCR processing
- **Images**: JPG, PNG - OCR processing to extract text
- **Documents**: DOC, DOCX - Converted to searchable PDFs

## OCR Features

- **ModelArk Integration**: Uses BytePlus ModelArk API (seed-1-6-250615) for high-quality OCR
- **Text Overlay**: Invisible text overlay on PDFs for native Ctrl+F search
- **Confidence Scoring**: OCR confidence levels for quality assessment
- **Background Processing**: Asynchronous OCR processing after upload

## Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd beai
   ```

2. **Install dependencies**:
   ```bash
   pip install django django-environ PyMuPDF openai Pillow
   ```

3. **Set up environment variables**:
   Create a `.env` file in the project root:
   ```env
   ARK_API_KEY=your_modelark_api_key_here
   ```

4. **Run migrations**:
   ```bash
   python src/beai/manage.py makemigrations
   python src/beai/manage.py migrate
   ```

5. **Start the development server**:
   ```bash
   python src/beai/manage.py runserver
   ```

## Configuration

### ModelArk API Setup

1. Sign up for BytePlus ModelArk API
2. Get your API key
3. Add the key to your `.env` file as `ARK_API_KEY`

### File Upload Settings

- **Max file size**: 30MB per file
- **Allowed types**: PDF, DOC/DOCX, JPG, PNG
- **Storage**: Local filesystem (configurable in settings)

## Usage

1. **Upload Files**: Drag and drop files or click to select
2. **View Files**: Click "View" button to open modal preview
3. **OCR Processing**: Automatic background processing after upload
4. **Search PDFs**: Use Ctrl+F in PDF viewer for text search

## API Endpoints

- `GET /` - File upload page
- `POST /` - Upload files
- `POST /delete/<file_id>/` - Delete file
- `GET /view/<file_id>/` - Get file for viewing

## Development

### Project Structure

```
src/beai/
├── core/                 # Django project settings
├── web/                  # Main application
│   ├── models.py        # Database models
│   ├── views.py         # View logic
│   ├── services/        # Business logic
│   │   └── ocr_service.py
│   ├── tasks.py         # Background tasks
│   ├── templates/       # HTML templates
│   └── static/          # CSS/JS assets
└── manage.py
```

### Testing OCR

Run the test script to verify OCR functionality:

```bash
python test_ocr.py
```

Make sure to update the test file path in the script.

## Technologies Used

- **Django 5.2+**: Web framework
- **PyMuPDF (fitz)**: PDF manipulation and text overlay
- **OpenAI SDK**: ModelArk API integration
- **Pillow**: Image processing
- **JavaScript**: Frontend interactivity
- **CSS**: Styling and animations

## OCR API Logging

The application captures all OCR API requests and responses in a dedicated log file for monitoring and debugging purposes.

### Log Files

- **`logs/django.log`**: General Django application logs
- **`logs/ocr_api.log`**: OCR API request/response logs (detailed)

### OCR Log Format

Each OCR API call generates detailed logs including:

**Request Logs:**
- Request ID for tracking
- Model used (seed-1-6-250615)
- Image data size
- Full request payload (debug level)

**Response Logs:**
- Processing time
- Response length
- API usage statistics (tokens used)
- Success/failure status
- Full response content (debug level)

### Log Levels

- **INFO**: API calls, processing times, success metrics
- **DEBUG**: Full request/response payloads
- **ERROR**: API failures and parsing errors

### Testing OCR Logging

Run the test script to verify logging functionality:

```bash
python test_ocr_logging.py
```

Then check the logs:
```bash
tail -f logs/ocr_api.log
```
