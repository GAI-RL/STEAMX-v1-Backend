
import subprocess
from pathlib import Path


SOFFICE_PATH = (
    r"C:\Program Files\LibreOffice\program\soffice.exe"
)


def convert_presentation_to_pdf(
    input_path: str,
    output_dir: str,
) -> Path:
    """
    Convert a PPT or PPTX presentation into a PDF.
    Returns the generated PDF path.
    """

    source = Path(input_path).resolve()
    destination = Path(output_dir).resolve()

    if not source.exists():
        raise FileNotFoundError(
            f"Presentation not found: {source}"
        )

    if source.suffix.lower() not in [".ppt", ".pptx"]:
        raise ValueError(
            "Only PPT and PPTX files can be converted."
        )

    destination.mkdir(parents=True, exist_ok=True)

    command = [
        SOFFICE_PATH,
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(destination),
        str(source),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=120,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"LibreOffice conversion failed: {result.stderr}"
        )

    pdf_path = destination / f"{source.stem}.pdf"

    if not pdf_path.exists():
        raise RuntimeError(
            "PDF conversion failed. Output file was not generated."
        )

    return pdf_path
