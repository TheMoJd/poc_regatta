"""
Main entry point for the Financial Audit POC

This script demonstrates the PDF extraction pipeline using Mistral OCR.
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Fix Windows console encoding for emoji support
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from extractors.mistral_client import MistralOCRClient


def main():
    """
    Main execution function for PDF extraction demo.
    """
    # Load environment variables from .env
    load_dotenv()

    print("=" * 80)
    print("🛡️  FINANCIAL AUDIT POC - Mistral OCR Extraction Demo")
    print("=" * 80)
    print()

    # Configuration
    input_dir = Path(__file__).parent.parent / "input"
    output_dir = Path(__file__).parent.parent / "output"
    pdf_filename = "Slides de tests.pdf"
    pdf_path = input_dir / pdf_filename

    # Check if PDF exists
    if not pdf_path.exists():
        print(f"❌ Error: PDF file not found at {pdf_path}")
        print(f"   Please ensure '{pdf_filename}' is in the 'input/' folder.")
        return 1

    print(f"📄 Input PDF: {pdf_path}")
    print(f"📁 Output Directory: {output_dir}")
    print()

    # Initialize Mistral OCR Client
    try:
        print("🔧 Initializing Mistral OCR Client...")
        ocr_client = MistralOCRClient()
        print("✅ Client initialized successfully")
        print()
    except ValueError as e:
        print(f"❌ Error: {e}")
        print("   Please set MISTRAL_API_KEY in your .env file")
        return 1

    # Extract content from PDF
    print("🚀 Starting OCR extraction...")
    print(f"   Model: {ocr_client.model}")
    print(f"   Table Format: markdown")
    print()

    try:
        extraction_result = ocr_client.extract_from_file(
            pdf_path=str(pdf_path),
            table_format="markdown",
            extract_header=False,
            extract_footer=False,
            include_images=True
        )

        if extraction_result["status"] == "error":
            print(f"❌ Extraction failed: {extraction_result.get('error', 'Unknown error')}")
            return 1

        print("✅ OCR extraction completed successfully!")
        print()

        # Display extraction summary
        metadata = extraction_result["metadata"]
        print("📊 Extraction Summary:")
        print(f"   - Total Pages: {metadata.get('total_pages', 0)}")
        print(f"   - Tables Found: {len(extraction_result['tables'])}")
        print(f"   - Images Found: {len(extraction_result['images'])}")
        print()

        # Save results to output folder
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_basename = pdf_filename.replace(".pdf", "")

        # Save as Markdown only
        md_output_path = output_dir / f"{output_basename}_extraction_{timestamp}.md"
        print(f"💾 Saving Markdown output to: {md_output_path}")
        ocr_client.save_to_file(extraction_result, str(md_output_path), output_format="markdown")
        print("   ✅ Markdown saved")

        print()
        print("=" * 80)
        print("🎉 Extraction pipeline completed successfully!")
        print("=" * 80)
        print()
        print("📄 Output file:")
        print(f"   - {md_output_path.name}")
        print()

        # Display preview of first page
        if extraction_result["pages"]:
            first_page = extraction_result["pages"][0]
            content_preview = first_page["content"][:500]
            print("📝 Preview of Page 1:")
            print("-" * 80)
            print(content_preview)
            if len(first_page["content"]) > 500:
                print("...")
            print("-" * 80)

        return 0

    except Exception as e:
        print(f"❌ Unexpected error during extraction: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
