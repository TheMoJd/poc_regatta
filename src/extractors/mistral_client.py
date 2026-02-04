"""
Mistral OCR Client for Financial Document Extraction

This module provides a high-level interface to the Mistral OCR API
for extracting structured content (text + tables) from financial PDF documents.
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional, List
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
        include_images: bool = True
    ) -> Dict[str, Any]:
        """
        Extract content from a local PDF file.

        Args:
            pdf_path: Path to the PDF file
            table_format: Format for tables ("markdown", "html", or None)
            extract_header: Whether to extract headers separately
            extract_footer: Whether to extract footers separately
            include_images: Whether to include image base64 data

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

        # Pass the file path directly - the SDK will handle the upload
        return self._process_ocr_file(
            pdf_path=pdf_path_obj,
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
        include_images: bool = True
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

        Returns:
            Dictionary containing extraction results (same format as extract_from_file)
        """
        return self._process_ocr_bytes(
            file_bytes=file_bytes,
            filename=filename,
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
        return self._process_ocr(
            document_data=pdf_url,
            document_type="document_url",
            table_format=table_format,
            extract_header=extract_header,
            extract_footer=extract_footer,
            include_images=include_images
        )

    def _process_ocr_file(
        self,
        pdf_path: Path,
        table_format: Optional[str],
        extract_header: bool,
        extract_footer: bool,
        include_images: bool
    ) -> Dict[str, Any]:
        """
        Internal method to process OCR request from a file.

        Args:
            pdf_path: Path to the PDF file
            table_format: Format for tables
            extract_header: Whether to extract headers
            extract_footer: Whether to extract footers
            include_images: Whether to include images

        Returns:
            Structured extraction results
        """
        try:
            # Step 1: Upload the file to Mistral with purpose='ocr'
            with open(pdf_path, "rb") as pdf_file:
                uploaded_file = self.client.files.upload(
                    file={
                        "file_name": pdf_path.name,
                        "content": pdf_file
                    },
                    purpose="ocr"
                )

            # Step 2: Process OCR with the file_id
            ocr_response = self.client.ocr.process(
                model=self.model,
                document={
                    "type": "file",
                    "file_id": uploaded_file.id
                },
                table_format=table_format,
                extract_header=extract_header,
                extract_footer=extract_footer,
                include_image_base64=include_images
            )

            # Parse and structure the response
            return self._parse_response(ocr_response)

        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "pages": [],
                "tables": [],
                "metadata": {}
            }

    def _process_ocr_bytes(
        self,
        file_bytes: bytes,
        filename: str,
        table_format: Optional[str],
        extract_header: bool,
        extract_footer: bool,
        include_images: bool
    ) -> Dict[str, Any]:
        """
        Internal method to process OCR request from bytes (uploaded file).

        Args:
            file_bytes: Raw PDF bytes
            filename: Original filename
            table_format: Format for tables
            extract_header: Whether to extract headers
            extract_footer: Whether to extract footers
            include_images: Whether to include images

        Returns:
            Structured extraction results
        """
        try:
            # Step 1: Upload the bytes to Mistral with purpose='ocr'
            uploaded_file = self.client.files.upload(
                file={
                    "file_name": filename,
                    "content": file_bytes
                },
                purpose="ocr"
            )

            # Step 2: Process OCR with the file_id
            ocr_response = self.client.ocr.process(
                model=self.model,
                document={
                    "type": "file",
                    "file_id": uploaded_file.id
                },
                table_format=table_format,
                extract_header=extract_header,
                extract_footer=extract_footer,
                include_image_base64=include_images
            )

            # Parse and structure the response
            return self._parse_response(ocr_response)

        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "pages": [],
                "tables": [],
                "metadata": {}
            }

    def _process_ocr(
        self,
        document_data: str,
        document_type: str,
        table_format: Optional[str],
        extract_header: bool,
        extract_footer: bool,
        include_images: bool
    ) -> Dict[str, Any]:
        """
        Internal method to process OCR request from URL.

        Args:
            document_data: URL to the document
            document_type: "document_url"
            table_format: Format for tables
            extract_header: Whether to extract headers
            extract_footer: Whether to extract footers
            include_images: Whether to include images

        Returns:
            Structured extraction results
        """
        try:
            # Prepare document payload for URL
            document = {
                "type": document_type,
                "document_url": document_data
            }

            # Call Mistral OCR API
            ocr_response = self.client.ocr.process(
                model=self.model,
                document=document,
                table_format=table_format,
                extract_header=extract_header,
                extract_footer=extract_footer,
                include_image_base64=include_images
            )

            # Parse and structure the response
            return self._parse_response(ocr_response)

        except Exception as e:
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
        format: str = "json"
    ) -> None:
        """
        Save extraction results to a file.

        Args:
            extraction_result: Result from extract_from_file or extract_from_url
            output_path: Path where to save the results
            format: Output format ("json" or "markdown")
        """
        output_path_obj = Path(output_path)
        output_path_obj.parent.mkdir(parents=True, exist_ok=True)

        if format == "json":
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(extraction_result, f, indent=2, ensure_ascii=False)

        elif format == "markdown":
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(f"# OCR Extraction Results\n\n")
                f.write(f"**Status:** {extraction_result['status']}\n")
                f.write(f"**Total Pages:** {extraction_result['metadata'].get('total_pages', 0)}\n\n")

                if extraction_result["status"] == "error":
                    f.write(f"**Error:** {extraction_result.get('error', 'Unknown error')}\n")
                    return

                for page in extraction_result["pages"]:
                    f.write(f"## Page {page['page_number']}\n\n")

                    if page.get("header"):
                        f.write(f"**Header:**\n{page['header']}\n\n")

                    f.write(f"{page['content']}\n\n")

                    if page.get("footer"):
                        f.write(f"**Footer:**\n{page['footer']}\n\n")

                    if page.get("tables"):
                        f.write(f"### Tables on Page {page['page_number']}\n\n")
                        for table in page["tables"]:
                            f.write(f"{table['content']}\n\n")

                    f.write("---\n\n")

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
