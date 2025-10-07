import base64
import os
import logging
import json
import time
from typing import Dict, List, Tuple, Any
import pdfplumber
from byteplussdkarkruntime import Ark
from django.conf import settings
from PIL import Image
from docx import Document
import pandas as pd
from io import BytesIO

logger = logging.getLogger(__name__)
# Create a separate logger for extraction operations
extraction_logger = logging.getLogger('extraction_api')

class TextExtractionService:
    """Text Extraction Service using pdfplumber for PDFs and ModelArk for images"""

    def __init__(self):
        self.client = Ark(
            api_key=settings.ARK_API_KEY,
        )
        self.model = "seed-1-6-flash-250715"

    def extract_text(self, file_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Extract text from a file (PDF, image, Word, Excel, or text file)

        Args:
            file_path: Path to the file to process

        Returns:
            Tuple of (full_text, structured_text, processing_time)
        """
        file_extension = os.path.splitext(file_path)[1].lower()

        if file_extension == '.pdf':
            return self._process_pdf(file_path)
        elif file_extension in ['.jpg', '.jpeg', '.png']:
            return self._process_image(file_path)
        elif file_extension in ['.docx', '.doc']:
            return self._process_word(file_path)
        elif file_extension in ['.xlsx', '.xls']:
            return self._process_excel(file_path)
        elif file_extension == '.csv':
            return self._process_csv(file_path)
        elif file_extension == '.txt':
            return self._process_text(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_extension}")

    def _process_pdf(self, pdf_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Process PDF using pdfplumber for native text extraction.
        If no text is found (scanned PDF), use OCR.
        
        Returns:
            Tuple of (full_text, structured_text, processing_time)
        """
        extraction_logger.info(f"Starting PDF text extraction: {pdf_path}")
        start_time = time.time()
        
        pages_data = []
        full_text = ""
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                extraction_logger.info(f"PDF opened successfully, total pages: {len(pdf.pages)}")
                
                # Check if PDF has extractable text
                has_text = False
                for page in pdf.pages[:3]:  # Check first 3 pages
                    if page.extract_text() and page.extract_text().strip():
                        has_text = True
                        break
                
                # If no text found, treat as scanned PDF
                if not has_text:
                    extraction_logger.info("No extractable text found, treating as scanned PDF")
                    return self._process_scanned_pdf(pdf_path)
                
                # Extract text from digital PDF
                for page_num, page in enumerate(pdf.pages, start=1):
                    extraction_logger.debug(f"Processing page {page_num}/{len(pdf.pages)}")
                    
                    # Extract text directly from PDF
                    page_text = page.extract_text() or ""
                    
                    # Structure paragraphs (split by double newlines)
                    paragraphs = []
                    for i, para in enumerate(page_text.split('\n\n'), start=1):
                        if para.strip():
                            paragraphs.append({
                                "paragraph_id": f"p{page_num}_{i}",
                                "text": para.strip()
                            })
                    
                    pages_data.append({
                        "page_number": page_num,
                        "paragraphs": paragraphs
                    })
                    
                    full_text += page_text + "\n\n"
                    
                    extraction_logger.debug(
                        f"Page {page_num}: extracted {len(page_text)} chars, "
                        f"{len(paragraphs)} paragraphs"
                    )
        
        except Exception as e:
            extraction_logger.error(f"PDF extraction failed: {str(e)}")
            raise
        
        processing_time = time.time() - start_time
        
        structured_text = {
            "pages": pages_data
        }
        
        extraction_logger.info(
            f"PDF extraction completed: {len(pages_data)} pages, "
            f"{len(full_text)} chars, {processing_time:.2f}s"
        )
        
        # Save extraction data for debugging
        self._save_extraction_data(pdf_path, full_text.strip(), structured_text, processing_time)
        
        return full_text.strip(), structured_text, processing_time

    def _process_image(self, image_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Process image via OCR using ModelArk API with intelligent content detection
        
        Returns:
            Tuple of (text, structured_text, processing_time)
        """
        extraction_logger.info(f"Starting image analysis and processing: {image_path}")
        start_time = time.time()
        
        try:
            # Get image format from file extension
            file_extension = os.path.splitext(image_path)[1].lower().lstrip('.')
            image_format = file_extension if file_extension in ['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp'] else 'png'
            
            # Encode image to base64
            img_data = self.encode_image(image_path)
            extraction_logger.debug(f"Image encoded, size: {len(img_data)} chars, format: {image_format}")
            
            # Intelligent prompt that first identifies image type, then processes accordingly
            image_prompt = """Analisis gambar ini dan berikan respons berdasarkan apa yang Anda lihat:

LANGKAH 1 - IDENTIFIKASI JENIS GAMBAR:
Tentukan terlebih dahulu jenis gambar ini:
- Dokumen/Formulir (berisi konten teks seperti formulir, sertifikat, surat, faktur, kwitansi)
- Diagram/Bagan (topologi jaringan, flowchart, bagan organisasi, diagram teknis)
- Foto Ruangan Fisik (ruang server, kantor, pintu, ruangan, gedung)
- Foto Peralatan (server, perangkat jaringan, komputer, mesin)
- Screenshot (antarmuka aplikasi, website, kode, terminal)
- Konten visual lainnya

LANGKAH 2 - BERIKAN RESPONS YANG SESUAI:

JIKA INI ADALAH DOKUMEN/FORMULIR DENGAN TEKS:
- Ekstrak SEMUA teks yang terlihat dengan mempertahankan tata letak dan struktur
- Sertakan label field dan nilai untuk formulir
- Pertahankan struktur tabel dengan spasi yang tepat
- Sertakan header, footer, dan watermark apapun
- Pertahankan pemisahan paragraf dan urutan pembacaan

JIKA INI ADALAH DIAGRAM/BAGAN:
- Jelaskan jenis diagram (misalnya: "Diagram Topologi Jaringan")
- Daftarkan semua komponen/node yang terlabel
- Jelaskan koneksi dan hubungan
- Ekstrak semua label teks, anotasi, atau legenda
- Catat detail teknis penting

JIKA INI ADALAH FOTO (ruangan/peralatan/perangkat):
- Jelaskan apa yang ditampilkan dalam foto
- Daftarkan peralatan, perangkat, atau fitur yang dapat diidentifikasi
- Ekstrak label, nomor model, atau teks yang terlihat
- Catat konteks/lingkungan
- Sebutkan detail teknis yang relevan

FORMAT RESPONS ANDA:
[Jenis Gambar: <jenis>]
[Konten:]
<teks yang diekstrak atau deskripsi>

CATATAN PENTING: Berikan SEMUA respons dalam Bahasa Indonesia."""
            
            # Process the image with intelligent detection
            text = self._ocr_via_modelark(
                img_data, 
                prompt=image_prompt,
                context={'document_type': 'gambar dengan deteksi konten cerdas'},
                image_format=image_format
            )
            
            # Structure as single page
            structured_text = {
                "pages": [{
                    "page_number": 1,
                    "paragraphs": [{
                        "paragraph_id": "p1_1",
                        "text": text
                    }]
                }]
            }
            
        except Exception as e:
            extraction_logger.error(f"Image OCR failed: {str(e)}")
            raise
        
        processing_time = time.time() - start_time
        
        extraction_logger.info(
            f"Image OCR completed: {len(text)} chars, {processing_time:.2f}s"
        )
        
        # Save extraction data for debugging
        self._save_extraction_data(image_path, text, structured_text, processing_time)
        
        return text, structured_text, processing_time

    def encode_image(self, image_path: str) -> str:
        """Convert an image at the specified path to Base64 encoding"""
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    def _ocr_via_modelark(self, image_data: str, prompt: str = None, context: dict = None, image_format: str = 'png') -> str:
        """
        OCR image using ModelArk API - returns text only (no coordinates)
        
        Args:
            image_data: Base64 encoded image data
            prompt: Custom OCR prompt (optional, uses default if not provided)
            context: Additional context like page number, total pages, document type
            image_format: Image format (png, jpeg, jpg, etc.) for proper MIME type
            
        Returns:
            Extracted text as string
        """
        request_id = f"ocr_{int(time.time() * 1000)}_{hash(image_data) % 10000}"
        
        # Default prompt if not provided
        if prompt is None:
            prompt = "Ekstrak semua teks yang terlihat dari gambar ini. Kembalikan hanya konten teks yang diekstrak, pertahankan tata letak dan struktur sebisa mungkin. Sertakan pemisah baris yang sesuai. PENTING: Berikan respons dalam Bahasa Indonesia."
        
        # Add context to prompt if provided
        if context:
            context_parts = []
            if 'page_number' in context and 'total_pages' in context:
                context_parts.append(f"Ini adalah halaman {context['page_number']} dari {context['total_pages']} dalam dokumen multi-halaman.")
            if 'document_type' in context:
                context_parts.append(f"Jenis dokumen: {context['document_type']}.")
            
            if context_parts:
                prompt = " ".join(context_parts) + " " + prompt
        
        # Map image format to proper MIME type
        # jpg -> jpeg for proper MIME type
        mime_format = 'jpeg' if image_format.lower() in ['jpg', 'jpeg'] else image_format.lower()
        
        extraction_logger.info(f"Sending OCR request to ModelArk API, request_id: {request_id}, format: {mime_format}")
        extraction_logger.debug(f"OCR Prompt: {prompt[:100]}...")
        
        try:
            api_start_time = time.time()
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/{mime_format};base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=10000,
                timeout=300
            )
            
            api_time = time.time() - api_start_time
            
            # Extract text from response
            extracted_text = response.choices[0].message.content.strip()
            
            extraction_logger.info(
                f"OCR API response received: {len(extracted_text)} chars, "
                f"API time: {api_time:.2f}s"
            )
            
            # Log API usage if available
            if hasattr(response, 'usage'):
                usage_info = {
                    "prompt_tokens": getattr(response.usage, 'prompt_tokens', None),
                    "completion_tokens": getattr(response.usage, 'completion_tokens', None),
                    "total_tokens": getattr(response.usage, 'total_tokens', None)
                }
                extraction_logger.debug(f"API Usage: {json.dumps(usage_info)}")
            
            return extracted_text
            
        except Exception as e:
            extraction_logger.error(f"OCR API error: {str(e)}")
            raise

    def _save_extraction_data(self, file_path: str, full_text: str, structured_text: Dict[str, Any], processing_time: float):
        """
        Save extraction data to JSON file for debugging
        
        Args:
            file_path: Path to the original file
            full_text: Extracted full text
            structured_text: Structured text with pages and paragraphs
            processing_time: Time taken to process in seconds
        """
        try:
            # Create extraction_data directory if it doesn't exist
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            extraction_data_dir = os.path.join(base_dir, 'logs', 'extraction_data')
            os.makedirs(extraction_data_dir, exist_ok=True)
            
            # Create extraction info structure
            extraction_info = {
                "original_file": os.path.basename(file_path),
                "file_path": file_path,
                "timestamp": time.time(),
                "model": self.model,
                "total_pages": len(structured_text.get('pages', [])),
                "total_text_length": len(full_text),
                "processing_time": processing_time,
                "full_text": full_text,
                "structured_text": structured_text
            }
            
            # Save to JSON file
            filename = f"{int(time.time())}_{os.path.basename(file_path)}.json"
            filepath = os.path.join(extraction_data_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(extraction_info, f, ensure_ascii=False, indent=2)
            
            extraction_logger.debug(f"Extraction data saved to: {filepath}")
            
        except Exception as e:
            extraction_logger.error(f"Failed to save extraction data: {str(e)}")

    def _process_scanned_pdf(self, pdf_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Process scanned PDF by converting pages to images and OCR each page
        
        Returns:
            Tuple of (full_text, structured_text, processing_time)
        """
        extraction_logger.info(f"Starting scanned PDF OCR: {pdf_path}")
        start_time = time.time()
        
        pages_data = []
        full_text = ""
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                total_pages = len(pdf.pages)
                extraction_logger.info(f"Scanned PDF opened, total pages: {total_pages}")
                
                for page_num, page in enumerate(pdf.pages, start=1):
                    extraction_logger.debug(f"OCR processing page {page_num}/{total_pages}")
                    
                    # Convert page to image
                    img = page.to_image(resolution=300)
                    
                    # Save temporary image
                    temp_img_path = f"/tmp/temp_page_{page_num}.png"
                    img.save(temp_img_path)
                    
                    # Encode image
                    img_data = self.encode_image(temp_img_path)
                    
                    # Custom prompt for PDF page with context
                    pdf_page_prompt = """Ekstrak semua teks yang terlihat dari halaman dokumen PDF yang dipindai ini.

Instruksi:
- Kembalikan hanya konten teks yang diekstrak dari halaman ini
- Pertahankan tata letak asli, pemisahan paragraf, dan struktur
- Sertakan pemisah baris yang sesuai untuk menjaga keterbacaan
- Jika ada header atau footer, sertakan
- Jika ada tabel, pertahankan struktur tabel dengan spasi yang tepat
- Pertahankan urutan pembacaan (atas ke bawah, kiri ke kanan)
- Jangan tambahkan komentar atau metadata, hanya teks yang diekstrak

CATATAN PENTING: Berikan SEMUA teks dalam Bahasa Indonesia (jika teks asli dalam bahasa Indonesia) atau pertahankan bahasa asli untuk teks non-Indonesia."""
                    
                    # OCR with page context (scanned PDF pages are saved as PNG)
                    page_text = self._ocr_via_modelark(
                        img_data,
                        prompt=pdf_page_prompt,
                        context={
                            'page_number': page_num,
                            'total_pages': total_pages,
                            'document_type': 'dokumen PDF hasil scan'
                        },
                        image_format='png'
                    )
                    
                    # Clean up temporary file
                    if os.path.exists(temp_img_path):
                        os.remove(temp_img_path)
                    
                    # Structure as single paragraph per page
                    paragraphs = [{
                        "paragraph_id": f"p{page_num}_1",
                        "text": page_text
                    }]
                    
                    pages_data.append({
                        "page_number": page_num,
                        "paragraphs": paragraphs
                    })
                    
                    full_text += page_text + "\n\n"
                    
                    extraction_logger.debug(
                        f"Page {page_num}: OCR extracted {len(page_text)} chars"
                    )
        
        except Exception as e:
            extraction_logger.error(f"Scanned PDF OCR failed: {str(e)}")
            raise
        
        processing_time = time.time() - start_time
        
        structured_text = {
            "pages": pages_data
        }
        
        extraction_logger.info(
            f"Scanned PDF OCR completed: {len(pages_data)} pages, "
            f"{len(full_text)} chars, {processing_time:.2f}s"
        )
        
        # Save extraction data for debugging
        self._save_extraction_data(pdf_path, full_text.strip(), structured_text, processing_time)
        
        return full_text.strip(), structured_text, processing_time

    def _process_word(self, word_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Process Word document (.docx, .doc) using python-docx
        
        Returns:
            Tuple of (full_text, structured_text, processing_time)
        """
        extraction_logger.info(f"Starting Word document extraction: {word_path}")
        start_time = time.time()
        
        pages_data = []
        full_text = ""
        paragraph_counter = 0
        
        try:
            doc = Document(word_path)
            extraction_logger.info(f"Word document opened, total paragraphs: {len(doc.paragraphs)}")
            
            # Process paragraphs (treat every 10 paragraphs as a "page" for structure)
            current_page_paragraphs = []
            page_num = 1
            
            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    paragraph_counter += 1
                    current_page_paragraphs.append({
                        "paragraph_id": f"p{page_num}_{len(current_page_paragraphs) + 1}",
                        "text": text
                    })
                    full_text += text + "\n\n"
                    
                    # Create a new "page" every 10 paragraphs
                    if len(current_page_paragraphs) >= 10:
                        pages_data.append({
                            "page_number": page_num,
                            "paragraphs": current_page_paragraphs
                        })
                        current_page_paragraphs = []
                        page_num += 1
            
            # Add remaining paragraphs as last page
            if current_page_paragraphs:
                pages_data.append({
                    "page_number": page_num,
                    "paragraphs": current_page_paragraphs
                })
            
            # Process tables
            if doc.tables:
                extraction_logger.debug(f"Processing {len(doc.tables)} tables")
                for table_idx, table in enumerate(doc.tables, start=1):
                    table_text = f"\n[Table {table_idx}]\n"
                    for row in table.rows:
                        row_text = " | ".join(cell.text.strip() for cell in row.cells)
                        table_text += row_text + "\n"
                    
                    full_text += table_text + "\n"
                    
                    # Add table as a separate page
                    page_num += 1
                    pages_data.append({
                        "page_number": page_num,
                        "paragraphs": [{
                            "paragraph_id": f"p{page_num}_table_{table_idx}",
                            "text": table_text
                        }]
                    })
        
        except Exception as e:
            extraction_logger.error(f"Word document extraction failed: {str(e)}")
            raise
        
        processing_time = time.time() - start_time
        
        structured_text = {
            "pages": pages_data
        }
        
        extraction_logger.info(
            f"Word extraction completed: {len(pages_data)} pages, "
            f"{paragraph_counter} paragraphs, {len(full_text)} chars, {processing_time:.2f}s"
        )
        
        # Save extraction data for debugging
        self._save_extraction_data(word_path, full_text.strip(), structured_text, processing_time)
        
        return full_text.strip(), structured_text, processing_time

    def _process_excel(self, excel_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Process Excel file (.xlsx, .xls) using pandas
        
        Returns:
            Tuple of (full_text, structured_text, processing_time)
        """
        extraction_logger.info(f"Starting Excel file extraction: {excel_path}")
        start_time = time.time()
        
        pages_data = []
        full_text = ""
        
        try:
            # Read all sheets
            excel_file = pd.ExcelFile(excel_path, engine='openpyxl')
            extraction_logger.info(f"Excel file opened, sheets: {excel_file.sheet_names}")
            
            for page_num, sheet_name in enumerate(excel_file.sheet_names, start=1):
                extraction_logger.debug(f"Processing sheet {page_num}/{len(excel_file.sheet_names)}: {sheet_name}")
                
                df = pd.read_excel(excel_file, sheet_name=sheet_name)
                
                # Convert DataFrame to text representation
                sheet_text = f"Sheet: {sheet_name}\n\n"
                
                # Add headers
                headers = " | ".join(str(col) for col in df.columns)
                sheet_text += headers + "\n"
                sheet_text += "-" * len(headers) + "\n"
                
                # Add rows
                for idx, row in df.iterrows():
                    row_text = " | ".join(str(val) if pd.notna(val) else "" for val in row)
                    sheet_text += row_text + "\n"
                
                full_text += sheet_text + "\n\n"
                
                # Structure as single paragraph per sheet
                pages_data.append({
                    "page_number": page_num,
                    "sheet_name": sheet_name,
                    "paragraphs": [{
                        "paragraph_id": f"p{page_num}_1",
                        "text": sheet_text,
                        "metadata": {
                            "rows": len(df),
                            "columns": len(df.columns),
                            "column_names": list(df.columns)
                        }
                    }]
                })
                
                extraction_logger.debug(
                    f"Sheet {sheet_name}: {len(df)} rows, {len(df.columns)} columns"
                )
        
        except Exception as e:
            extraction_logger.error(f"Excel extraction failed: {str(e)}")
            raise
        
        processing_time = time.time() - start_time
        
        structured_text = {
            "pages": pages_data
        }
        
        extraction_logger.info(
            f"Excel extraction completed: {len(pages_data)} sheets, "
            f"{len(full_text)} chars, {processing_time:.2f}s"
        )
        
        # Save extraction data for debugging
        self._save_extraction_data(excel_path, full_text.strip(), structured_text, processing_time)
        
        return full_text.strip(), structured_text, processing_time

    def _process_csv(self, csv_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Process CSV file using pandas
        
        Returns:
            Tuple of (full_text, structured_text, processing_time)
        """
        extraction_logger.info(f"Starting CSV file extraction: {csv_path}")
        start_time = time.time()
        
        try:
            # Read CSV
            df = pd.read_csv(csv_path)
            extraction_logger.info(f"CSV file opened: {len(df)} rows, {len(df.columns)} columns")
            
            # Convert DataFrame to text representation
            csv_text = ""
            
            # Add headers
            headers = " | ".join(str(col) for col in df.columns)
            csv_text += headers + "\n"
            csv_text += "-" * len(headers) + "\n"
            
            # Add rows
            for idx, row in df.iterrows():
                row_text = " | ".join(str(val) if pd.notna(val) else "" for val in row)
                csv_text += row_text + "\n"
            
            # Structure as single page
            pages_data = [{
                "page_number": 1,
                "paragraphs": [{
                    "paragraph_id": "p1_1",
                    "text": csv_text,
                    "metadata": {
                        "rows": len(df),
                        "columns": len(df.columns),
                        "column_names": list(df.columns)
                    }
                }]
            }]
        
        except Exception as e:
            extraction_logger.error(f"CSV extraction failed: {str(e)}")
            raise
        
        processing_time = time.time() - start_time
        
        structured_text = {
            "pages": pages_data
        }
        
        extraction_logger.info(
            f"CSV extraction completed: {len(df)} rows, "
            f"{len(csv_text)} chars, {processing_time:.2f}s"
        )
        
        # Save extraction data for debugging
        self._save_extraction_data(csv_path, csv_text.strip(), structured_text, processing_time)
        
        return csv_text.strip(), structured_text, processing_time

    def _process_text(self, text_path: str) -> Tuple[str, Dict[str, Any], float]:
        """
        Process plain text file (.txt)
        
        Returns:
            Tuple of (full_text, structured_text, processing_time)
        """
        extraction_logger.info(f"Starting text file extraction: {text_path}")
        start_time = time.time()
        
        try:
            # Read text file
            with open(text_path, 'r', encoding='utf-8') as f:
                text_content = f.read()
            
            extraction_logger.info(f"Text file read: {len(text_content)} chars")
            
            # Split into paragraphs (by double newlines or single newlines)
            paragraphs = []
            for i, para in enumerate(text_content.split('\n\n'), start=1):
                if para.strip():
                    paragraphs.append({
                        "paragraph_id": f"p1_{i}",
                        "text": para.strip()
                    })
            
            # If no double newlines, treat each line as a paragraph
            if len(paragraphs) == 1 and '\n' in text_content:
                paragraphs = []
                for i, line in enumerate(text_content.split('\n'), start=1):
                    if line.strip():
                        paragraphs.append({
                            "paragraph_id": f"p1_{i}",
                            "text": line.strip()
                        })
            
            # Structure as single page
            pages_data = [{
                "page_number": 1,
                "paragraphs": paragraphs if paragraphs else [{
                    "paragraph_id": "p1_1",
                    "text": text_content
                }]
            }]
        
        except Exception as e:
            extraction_logger.error(f"Text file extraction failed: {str(e)}")
            raise
        
        processing_time = time.time() - start_time
        
        structured_text = {
            "pages": pages_data
        }
        
        extraction_logger.info(
            f"Text extraction completed: {len(paragraphs)} paragraphs, "
            f"{len(text_content)} chars, {processing_time:.2f}s"
        )
        
        # Save extraction data for debugging
        self._save_extraction_data(text_path, text_content.strip(), structured_text, processing_time)
        
        return text_content.strip(), structured_text, processing_time
