
import os
import logging
import asyncio
import sys
from pathlib import Path
from typing import List, Optional
from langchain.tools import tool

# --- Import Dependencies --
try:
    import pypdf
    from pypdf import PdfReader, PdfWriter, PdfMerger
except ImportError:
    pypdf = None

try:
    import fitz  # pymupdf
except ImportError:
    fitz = None

try:
    import docx
    import mammoth
except ImportError:
    docx = None
    mammoth = None

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

try:
    from docx2pdf import convert as docx_convert
except ImportError:
    docx_convert = None

try:
    import img2pdf
except ImportError:
    img2pdf = None

# Logger setup
logger = logging.getLogger(__name__)

# --- Helper: Resolve Path ---
BASE_PATH = Path.home() / "Documents"

def resolve_path(path_str: str) -> Path:
    """Resolves path, using BASE_PATH if not absolute."""
    path = Path(path_str)
    if path.is_absolute():
        return path
    return BASE_PATH / path.name

# --- 1. Document Readers ---

async def read_pdf(path: Path) -> str:
    """Extracts text from a PDF file."""
    if not pypdf: return "❌ pypdf not installed."
    try:
        def _read():
            reader = PdfReader(str(path))
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            return text
        return await asyncio.to_thread(_read)
    except Exception as e:
        return f"❌ Error reading PDF: {e}"

async def read_docx(path: Path) -> str:
    """Extracts text from a DOCX file."""
    if not docx: return "❌ python-docx not installed."
    try:
        def _read():
            doc = docx.Document(str(path))
            return "\n".join([para.text for para in doc.paragraphs])
        return await asyncio.to_thread(_read)
    except Exception as e:
        return f"❌ Error reading DOCX: {e}"

async def read_pptx(path: Path) -> str:
    """Extracts text from a PPTX file."""
    if not Presentation: return "❌ python-pptx not installed."
    try:
        def _read():
            prs = Presentation(str(path))
            text = []
            for slide in prs.slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        text.append(shape.text)
            return "\n".join(text)
        return await asyncio.to_thread(_read)
    except Exception as e:
        return f"❌ Error reading PPTX: {e}"

@tool
async def read_document(file_path: str) -> str:
    """
    Reads a document (PDF, DOCX, PPTX) and returns its text content.
    Supports absolute paths or filenames in Documents folder.
    Use this to 'read', 'scan', or 'extract text' from documents.
    """
    path = resolve_path(file_path)
    if not path.exists():
        return f"❌ File not found: {path}"
    
    ext = path.suffix.lower()
    
    if ext == ".pdf":
        return await read_pdf(path)
    elif ext == ".docx":
        return await read_docx(path)
    elif ext == ".pptx":
        return await read_pptx(path)
    elif ext == ".txt":
        try:
            return path.read_text(encoding="utf-8")
        except Exception as e:
            return f"❌ Error reading text file: {e}"
    else:
        return f"❌ Unsupported file format: {ext}"

# --- 2. Converters ---

@tool
async def convert_document(source_path: str, target_format: str) -> str:
    """
    Converts a document to another format.
    Supported:
    - DOCX -> PDF
    - PDF -> Images (creates a folder)
    - Images -> PDF
    
    Example: "Convert resume.docx to PDF", "Convert report.pdf to images"
    """
    source = resolve_path(source_path)
    target_format = target_format.lower().strip().replace(".", "")
    
    if not source.exists():
        return f"❌ Source file not found: {source}"

    # DOCX -> PDF
    if source.suffix.lower() == ".docx" and target_format == "pdf":
        if not docx_convert: return "❌ docx2pdf not installed."
        output_path = source.with_suffix(".pdf")
        try:
            # docx2pdf may open Word, so run carefully
            await asyncio.to_thread(docx_convert, str(source), str(output_path))
            return f"✅ Converted DOCX to PDF: {output_path}"
        except Exception as e:
            return f"❌ Conversion failed: {e}"

    # PDF -> Images
    elif source.suffix.lower() == ".pdf" and target_format in ["jpg", "png", "image", "images"]:
        if not fitz: return "❌ pymupdf not installed."
        output_dir = source.parent / f"{source.stem}_images"
        output_dir.mkdir(exist_ok=True)
        
        try:
            def _pdf_to_img():
                doc = fitz.open(source)
                saved_files = []
                for i, page in enumerate(doc):
                    pix = page.get_pixmap()
                    img_path = output_dir / f"page_{i+1}.png"
                    pix.save(img_path)
                    saved_files.append(str(img_path))
                return len(saved_files)

            count = await asyncio.to_thread(_pdf_to_img)
            return f"✅ Extracted {count} images to folder: {output_dir}"
        except Exception as e:
            return f"❌ Extraction failed: {e}"

    else:
        return f"❌ Conversion from {source.suffix} to {target_format} not currently supported."

@tool
async def images_to_pdf(folder_path: str, output_name: str) -> str:
    """
    Converts all images in a folder to a single PDF.
    """
    if not img2pdf: return "❌ img2pdf not installed."
    
    folder = resolve_path(folder_path)
    if not folder.is_dir():
        return f"❌ Folder not found: {folder}"
        
    output_pdf = folder / output_name if not output_name.endswith(".pdf") else folder / output_name
    
    try:
        def _convert():
            images = [str(folder / f) for f in os.listdir(folder) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
            if not images:
                return 0
            
            with open(output_pdf, "wb") as f:
                f.write(img2pdf.convert(images))
            return len(images)
            
        count = await asyncio.to_thread(_convert)
        if count == 0:
            return "❌ No images found in folder."
        return f"✅ Created PDF '{output_pdf.name}' from {count} images."
    except Exception as e:
        return f"❌ Error creating PDF: {e}"

# --- 3. Merging ---

@tool
async def merge_pdfs(file_list: List[str], output_filename: str) -> str:
    """
    Merges multiple PDF files into one.
    file_list: List of filenames or paths (e.g. ["a.pdf", "b.pdf"])
    output_filename: Name of the result file.
    """
    if not pypdf: return "❌ pypdf not installed."
    
    try:
        def _merge():
            merger = PdfMerger()
            resolved_files = []
            
            for f in file_list:
                path = resolve_path(f)
                if path.exists() and path.suffix.lower() == ".pdf":
                    merger.append(str(path))
                    resolved_files.append(path.name)
                else:
                    logger.warning(f"Skipping invalid/missing file: {f}")

            if not resolved_files:
                return "No valid PDFs found to merge."

            # Determine output path (use parent of first file)
            first_parent = resolve_path(file_list[0]).parent
            output_path = first_parent / output_filename
            
            merger.write(str(output_path))
            merger.close()
            return f"Merged {len(resolved_files)} files into {output_path}"

        return await asyncio.to_thread(_merge)
    except Exception as e:
        return f"❌ Merge failed: {e}"
