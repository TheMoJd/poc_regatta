"""
Mistral OCR Client for Financial Document Extraction

This module provides a high-level interface to the Mistral OCR API
for extracting structured content (text + tables) from financial PDF documents.
"""

import io
import os
from pathlib import Path
from typing import Dict, Any, Optional, List

import fitz  # PyMuPDF
from PIL import Image, ImageEnhance
from mistralai import Mistral
import json


class MistralOCRClient:
    """
    Client for extracting content from PDF documents using Mistral OCR API.

    Attributes:
        client: Mistral API client instance
        model: OCR model to use (default: "mistral-ocr-latest")
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Mistral OCR client.

        Args:
            api_key: Mistral API key. If None, reads from MISTRAL_API_KEY env var.

        Raises:
            ValueError: If no API key is provided or found in environment.
        """
        self.api_key = api_key or os.getenv("MISTRAL_API_KEY")
        if not self.api_key:
            raise ValueError(
                "MISTRAL_API_KEY not found. "
                "Please set it in your .env file or pass it to the constructor."
            )

        self.client = Mistral(api_key=self.api_key)
        self.model = "mistral-ocr-latest"

    def extract_from_file(
        self,
        pdf_path: str,
        table_format: str = "markdown",
        extract_header: bool = False,
        extract_footer: bool = False,
        include_images: bool = True,
        preprocess: bool = False
    ) -> Dict[str, Any]:
        """
        Extract content from a local PDF file.

        Args:
            pdf_path: Path to the PDF file
            table_format: Format for tables ("markdown", "html", or None)
            extract_header: Whether to extract headers separately
            extract_footer: Whether to extract footers separately
            include_images: Whether to include image base64 data
            preprocess: If True, convert pages to grayscale + high contrast
                        before OCR to improve reading on colored backgrounds

        Returns:
            Dictionary containing:
                - status: "success" or "error"
                - pages: List of page contents (markdown)
                - tables: Extracted tables
                - metadata: Document metadata
                - error: Error message (if status is "error")

        Raises:
            FileNotFoundError: If the PDF file doesn't exist
        """
        pdf_path_obj = Path(pdf_path)
        if not pdf_path_obj.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        if preprocess:
            preprocessed_bytes = self._preprocess_pdf(pdf_path_obj)
            return self._upload_and_process(
                file_name=pdf_path_obj.name,
                content=preprocessed_bytes,
                table_format=table_format,
                extract_header=extract_header,
                extract_footer=extract_footer,
                include_images=include_images
            )

        # Open the file and delegate to the shared upload+process method
        with open(pdf_path_obj, "rb") as pdf_file:
            return self._upload_and_process(
                file_name=pdf_path_obj.name,
                content=pdf_file,
                table_format=table_format,
                extract_header=extract_header,
                extract_footer=extract_footer,
                include_images=include_images
            )

    def extract_from_bytes(
        self,
        file_bytes: bytes,
        filename: str,
        table_format: str = "markdown",
        extract_header: bool = False,
        extract_footer: bool = False,
        include_images: bool = True,
        preprocess: bool = False
    ) -> Dict[str, Any]:
        """
        Extract content from PDF bytes (for uploaded files).

        Args:
            file_bytes: Raw PDF file bytes
            filename: Original filename (for display)
            table_format: Format for tables ("markdown", "html", or None)
            extract_header: Whether to extract headers separately
            extract_footer: Whether to extract footers separately
            include_images: Whether to include image base64 data
            preprocess: If True, convert pages to grayscale + high contrast
                        before OCR to improve reading on colored backgrounds

        Returns:
            Dictionary containing extraction results (same format as extract_from_file)
        """
        content = file_bytes
        if preprocess:
            content = self._preprocess_pdf(file_bytes)

        return self._upload_and_process(
            file_name=filename,
            content=content,
            table_format=table_format,
            extract_header=extract_header,
            extract_footer=extract_footer,
            include_images=include_images
        )

    def extract_from_url(
        self,
        pdf_url: str,
        table_format: str = "markdown",
        extract_header: bool = False,
        extract_footer: bool = False,
        include_images: bool = True
    ) -> Dict[str, Any]:
        """
        Extract content from a PDF URL.

        Args:
            pdf_url: Public URL to the PDF file
            table_format: Format for tables ("markdown", "html", or None)
            extract_header: Whether to extract headers separately
            extract_footer: Whether to extract footers separately
            include_images: Whether to include image base64 data

        Returns:
            Dictionary containing extraction results (same format as extract_from_file)
        """
        return self._run_ocr(
            document={"type": "document_url", "document_url": pdf_url},
            table_format=table_format,
            extract_header=extract_header,
            extract_footer=extract_footer,
            include_images=include_images
        )

    def _preprocess_pdf(
        self,
        pdf_data,
        dpi: int = 300,
        contrast_factor: float = 2.0
    ) -> bytes:
        """
        Preprocess a PDF for better OCR: grayscale + high contrast.

        Converts each page to a high-resolution image, applies grayscale
        conversion, then boosts contrast to eliminate colored/gray backgrounds
        that degrade OCR accuracy.

        Args:
            pdf_data: File path (str/Path) or raw PDF bytes
            dpi: Rendering resolution (default: 300)
            contrast_factor: Contrast multiplier (default: 2.0)

        Returns:
            bytes: Preprocessed PDF as bytes, ready for Mistral upload
        """
        if isinstance(pdf_data, (str, Path)):
            doc = fitz.open(pdf_data)
        else:
            doc = fitz.open(stream=pdf_data, filetype="pdf")

        new_doc = fitz.Document()

        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            pix = page.get_pixmap(dpi=dpi)

            # Convert pixmap to PIL Image
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

            # Grayscale conversion (kills colored backgrounds)
            img = img.convert("L")

            # Boost contrast (makes text pop against any remaining gray)
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(contrast_factor)

            # Back to RGB for PDF insertion
            img = img.convert("RGB")

            # Encode as PNG bytes
            img_buffer = io.BytesIO()
            img.save(img_buffer, format="PNG")
            img_buffer.seek(0)

            # Insert enhanced image into a new PDF page
            new_page = new_doc.new_page(width=pix.width, height=pix.height)
            new_page.insert_image(
                fitz.Rect(0, 0, pix.width, pix.height),
                stream=img_buffer.read()
            )

        # Export the preprocessed PDF as bytes
        output = io.BytesIO()
        new_doc.save(output)
        new_doc.close()
        doc.close()

        return output.getvalue()

    def _upload_and_process(
        self,
        file_name: str,
        content: Any,
        table_format: Optional[str],
        extract_header: bool,
        extract_footer: bool,
        include_images: bool
    ) -> Dict[str, Any]:
        """
        Upload a file (path or bytes) to Mistral then run OCR.

        Args:
            file_name: Name of the file for the upload
            content: File-like object (open file handle) or raw bytes
            table_format: Format for tables
            extract_header: Whether to extract headers
            extract_footer: Whether to extract footers
            include_images: Whether to include images

        Returns:
            Structured extraction results
        """
        try:
            uploaded_file = self.client.files.upload(
                file={"file_name": file_name, "content": content},
                purpose="ocr"
            )
            return self._run_ocr(
                document={"type": "file", "file_id": uploaded_file.id},
                table_format=table_format,
                extract_header=extract_header,
                extract_footer=extract_footer,
                include_images=include_images
            )
        except Exception as e:
            return self._error_result(e)

    def _run_ocr(
        self,
        document: Dict[str, str],
        table_format: Optional[str],
        extract_header: bool,
        extract_footer: bool,
        include_images: bool
    ) -> Dict[str, Any]:
        """
        Call Mistral OCR API with a prepared document payload.

        Args:
            document: Document dict (file_id or URL) for the OCR API
            table_format: Format for tables
            extract_header: Whether to extract headers
            extract_footer: Whether to extract footers
            include_images: Whether to include images

        Returns:
            Structured extraction results
        """
        try:
            ocr_response = self.client.ocr.process(
                model=self.model,
                document=document,
                table_format=table_format,
                extract_header=extract_header,
                extract_footer=extract_footer,
                include_image_base64=include_images
            )
            return self._parse_response(ocr_response)
        except Exception as e:
            return self._error_result(e)

    @staticmethod
    def _error_result(e: Exception) -> Dict[str, Any]:
        """Return a standardized error dict."""
        return {
            "status": "error",
            "error": str(e),
            "pages": [],
            "tables": [],
            "metadata": {}
        }

    def _parse_response(self, ocr_response: Any) -> Dict[str, Any]:
        """
        Parse the Mistral OCR API response into a structured format.

        Args:
            ocr_response: Raw response from Mistral OCR API

        Returns:
            Structured dictionary with pages, tables, and metadata
        """
        result = {
            "status": "success",
            "pages": [],
            "tables": [],
            "images": [],
            "metadata": {
                "total_pages": 0,
                "model": self.model
            }
        }

        # Extract pages content
        if hasattr(ocr_response, "pages"):
            result["metadata"]["total_pages"] = len(ocr_response.pages)

            for page_idx, page in enumerate(ocr_response.pages, start=1):
                page_data = {
                    "page_number": page_idx,
                    "content": "",
                    "header": None,
                    "footer": None,
                    "tables": []
                }

                # Extract main content (markdown field contains the text + table placeholders)
                if hasattr(page, "markdown"):
                    page_data["content"] = page.markdown

                # Extract header if available
                if hasattr(page, "header") and page.header:
                    page_data["header"] = page.header

                # Extract footer if available
                if hasattr(page, "footer") and page.footer:
                    page_data["footer"] = page.footer

                # Extract tables if available
                if hasattr(page, "tables") and page.tables:
                    for table_idx, table in enumerate(page.tables, start=1):
                        table_data = {
                            "table_id": f"page{page_idx}_table{table_idx}",
                            "content": table if isinstance(table, str) else str(table)
                        }
                        page_data["tables"].append(table_data)
                        result["tables"].append(table_data)

                # Extract images if available
                if hasattr(page, "images") and page.images:
                    for img_idx, img in enumerate(page.images, start=1):
                        # Convert OCRImageObject to dict for JSON serialization
                        img_dict = {
                            "image_id": f"page{page_idx}_img{img_idx}",
                            "page": page_idx,
                        }
                        # Extract fields from OCRImageObject
                        if hasattr(img, 'url'):
                            img_dict["url"] = img.url
                        if hasattr(img, 'base64'):
                            img_dict["base64"] = img.base64
                        if hasattr(img, 'bbox'):
                            img_dict["bbox"] = img.bbox if isinstance(img.bbox, (dict, list)) else str(img.bbox)

                        result["images"].append(img_dict)

                result["pages"].append(page_data)

        return result

    def save_to_file(
        self,
        extraction_result: Dict[str, Any],
        output_path: str,
        output_format: str = "json"
    ) -> None:
        """
        Save extraction results to a file.

        Args:
            extraction_result: Result from extract_from_file or extract_from_url
            output_path: Path where to save the results
            output_format: Output format ("json" or "markdown")
        """
        output_path_obj = Path(output_path)
        output_path_obj.parent.mkdir(parents=True, exist_ok=True)

        if output_format == "json":
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(extraction_result, f, indent=2, ensure_ascii=False)

        elif output_format == "markdown":
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(self.to_markdown(extraction_result))

    def to_markdown(self, extraction_result: Dict[str, Any]) -> str:
        """
        Convert extraction results to markdown string.

        Args:
            extraction_result: Result from extract_from_file, extract_from_url, or extract_from_bytes

        Returns:
            Markdown formatted string
        """
        lines = []
        lines.append("# OCR Extraction Results\n")
        lines.append(f"**Status:** {extraction_result['status']}\n")
        lines.append(f"**Total Pages:** {extraction_result['metadata'].get('total_pages', 0)}\n\n")

        if extraction_result["status"] == "error":
            lines.append(f"**Error:** {extraction_result.get('error', 'Unknown error')}\n")
            return "\n".join(lines)

        for page in extraction_result["pages"]:
            lines.append(f"## Page {page['page_number']}\n")

            if page.get("header"):
                lines.append(f"**Header:**\n{page['header']}\n")

            lines.append(f"{page['content']}\n")

            if page.get("footer"):
                lines.append(f"**Footer:**\n{page['footer']}\n")

            if page.get("tables"):
                lines.append(f"### Tables on Page {page['page_number']}\n")
                for table in page["tables"]:
                    lines.append(f"{table['content']}\n")

            lines.append("---\n")

        return "\n".join(lines)
