
import os
import uuid
import shutil
import tempfile
from typing import Optional

from fastapi import BackgroundTasks
from app.utils.presentation_converter import (
    convert_presentation_to_pdf,
)

from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    Form,
    HTTPException,
    status
)

from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.dsai_course import DsaiCourse
from app.models.user import User
from app.schemas.dsai_course import (
    DsaiCourseUpdate,
    DsaiCourseResponse
)
from app.middleware.auth import (
    get_current_admin,
    get_current_user
)


router = APIRouter(
    prefix="/dsai-courses",
    tags=["DSAI Courses"]
)


UPLOAD_DIR = os.path.join("uploads", "dsai_courses")

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

ALLOWED_EXTENSIONS = {".ppt", ".pptx", ".pdf"}


# --------------------------------------------------
# File validation
# --------------------------------------------------

def validate_presentation_file(
    filename: str,
    file_content: bytes
):
    """Validate presentation extension and basic file signature."""

    extension = os.path.splitext(filename)[1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PPT, PPTX, and PDF files are allowed"
        )

    if extension == ".pdf":
        if not file_content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file"
            )

    elif extension == ".ppt":
        if not file_content.startswith(
            bytes.fromhex("D0CF11E0A1B11AE1")
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid PPT file"
            )

    elif extension == ".pptx":
        if not file_content.startswith(b"PK"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PPTX file"
            )


# --------------------------------------------------
# Get all active courses
# --------------------------------------------------

@router.get(
    "/",
    response_model=list[DsaiCourseResponse]
)
async def get_dsai_courses(
    level_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get all active DSAI courses, optionally filtered by level."""

    query = db.query(DsaiCourse).filter(
        DsaiCourse.is_active == True
    )

    if level_id is not None:
        query = query.filter(
            DsaiCourse.level_id == level_id
        )

    courses = query.order_by(
        DsaiCourse.created_at.desc()
    ).all()

    return courses


# --------------------------------------------------
# Upload a course presentation
# --------------------------------------------------

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED
)
async def upload_dsai_course(
    title: str = Form(...),
    description: str = Form(""),
    level_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    """Upload a DSAI course presentation. Admin access required."""

    if not title.strip():
        raise HTTPException(
            status_code=400,
            detail="Course title cannot be empty"
        )

    if level_id not in [1, 2, 3, 4]:
        raise HTTPException(
            status_code=400,
            detail="Level must be between 1 and 4"
        )

    original_filename = os.path.basename(
        file.filename or ""
    )

    extension = os.path.splitext(
        original_filename
    )[1].lower()

    file_content = await file.read(
        MAX_FILE_SIZE + 1
    )

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size cannot exceed 50 MB"
        )

    if not file_content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    validate_presentation_file(
        original_filename,
        file_content
    )

    os.makedirs(
        UPLOAD_DIR,
        exist_ok=True
    )

    unique_filename = f"{uuid.uuid4()}{extension}"

    storage_path = os.path.join(
        UPLOAD_DIR,
        unique_filename
    )

    database_committed = False

    try:
        with open(storage_path, "wb") as uploaded_file:
            uploaded_file.write(file_content)

        course = DsaiCourse(
            title=title.strip(),
            description=description,
            level_id=level_id,
            filename=original_filename,
            storage_path=storage_path,
            mime_type=file.content_type or "application/octet-stream",
            size_bytes=len(file_content),
            created_by=current_admin.id
        )

        db.add(course)
        db.commit()

        database_committed = True

        db.refresh(course)

        return {
            "message": "DSAI course uploaded successfully",
            "course": DsaiCourseResponse.model_validate(course)
        }

    except Exception:
        db.rollback()

        # Do not delete the file if its database record
        # was already committed successfully.
        if not database_committed and os.path.exists(storage_path):
            os.remove(storage_path)

        raise HTTPException(
            status_code=500,
            detail="Failed to upload DSAI course"
        )

    finally:
        await file.close()


# --------------------------------------------------
# Get one active course
# --------------------------------------------------

@router.get(
    "/{course_id}",
    response_model=DsaiCourseResponse
)
async def get_dsai_course(
    course_id: uuid.UUID,
    db: Session = Depends(get_db)
):
    """Get one active DSAI course by ID."""

    course = db.query(DsaiCourse).filter(
        DsaiCourse.id == course_id,
        DsaiCourse.is_active == True
    ).first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="DSAI course not found"
        )

    return course


# --------------------------------------------------
# Update course details
# --------------------------------------------------

@router.patch(
    "/{course_id}",
    response_model=DsaiCourseResponse
)
async def update_dsai_course(
    course_id: uuid.UUID,
    title: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    level_id: Optional[int] = Form(None),
    is_active: Optional[bool] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    """Update DSAI course details and optionally its presentation file. Admin access required."""

    course = db.query(DsaiCourse).filter(
        DsaiCourse.id == course_id
    ).first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="DSAI course not found"
        )

    if title is not None:
        if not title.strip():
            raise HTTPException(
                status_code=400,
                detail="Course title cannot be empty"
            )
        course.title = title.strip()

    if description is not None:
        course.description = description

    if level_id is not None:
        if level_id not in [1, 2, 3, 4]:
            raise HTTPException(
                status_code=400,
                detail="Level must be between 1 and 4"
            )
        course.level_id = level_id

    if is_active is not None:
        course.is_active = is_active

    new_storage_path = None
    database_committed = False

    try:
        if file is not None and file.filename:
            original_filename = os.path.basename(
                file.filename or ""
            )

            extension = os.path.splitext(
                original_filename
            )[1].lower()

            file_content = await file.read(
                MAX_FILE_SIZE + 1
            )

            if len(file_content) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="File size cannot exceed 50 MB"
                )

            if not file_content:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty"
                )

            validate_presentation_file(
                original_filename,
                file_content
            )

            os.makedirs(
                UPLOAD_DIR,
                exist_ok=True
            )

            unique_filename = f"{uuid.uuid4()}{extension}"

            new_storage_path = os.path.join(
                UPLOAD_DIR,
                unique_filename
            )

            with open(new_storage_path, "wb") as uploaded_file:
                uploaded_file.write(file_content)

            course.filename = original_filename
            course.storage_path = new_storage_path
            course.mime_type = file.content_type or "application/octet-stream"
            course.size_bytes = len(file_content)

        db.commit()
        database_committed = True
        db.refresh(course)

        return course

    except HTTPException:
        db.rollback()
        if not database_committed and new_storage_path and os.path.exists(new_storage_path):
            try:
                os.remove(new_storage_path)
            except Exception:
                pass
        raise

    except Exception:
        db.rollback()
        if not database_committed and new_storage_path and os.path.exists(new_storage_path):
            try:
                os.remove(new_storage_path)
            except Exception:
                pass

        raise HTTPException(
            status_code=500,
            detail="Failed to update DSAI course"
        )

    finally:
        if file is not None:
            await file.close()


# --------------------------------------------------
# Soft-delete a course
# --------------------------------------------------

@router.delete(
    "/{course_id}"
)
async def delete_dsai_course(
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    """Deactivate a DSAI course. Admin access required."""

    course = db.query(DsaiCourse).filter(
        DsaiCourse.id == course_id
    ).first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="DSAI course not found"
        )

    if not course.is_active:
        raise HTTPException(
            status_code=400,
            detail="Course is already inactive"
        )

    try:
        course.is_active = False

        db.commit()

        return {
            "message": "DSAI course deactivated successfully",
            "course_id": str(course.id)
        }

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to deactivate DSAI course"
        )


# --------------------------------------------------
# Activate a course
# --------------------------------------------------

@router.patch(
    "/{course_id}/activate"
)
async def activate_dsai_course(
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    """Reactivate a DSAI course. Admin access required."""

    course = db.query(DsaiCourse).filter(
        DsaiCourse.id == course_id
    ).first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="DSAI course not found"
        )

    if course.is_active:
        raise HTTPException(
            status_code=400,
            detail="Course is already active"
        )

    try:
        course.is_active = True

        db.commit()
        db.refresh(course)

        return {
            "message": "DSAI course activated successfully",
            "course": DsaiCourseResponse.model_validate(course)
        }

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to activate DSAI course"
        )


# --------------------------------------------------
# Download a course presentation
# --------------------------------------------------

@router.get(
    "/{course_id}/download"
)
async def download_dsai_course(
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Download an active DSAI course presentation. Login required."""

    course = db.query(DsaiCourse).filter(
        DsaiCourse.id == course_id,
        DsaiCourse.is_active == True
    ).first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="DSAI course not found"
        )

    if not os.path.isfile(course.storage_path):
        raise HTTPException(
            status_code=404,
            detail="Presentation file not found"
        )

    return FileResponse(
        path=course.storage_path,
        filename=course.filename,
        media_type=course.mime_type
    )

# --------------------------------------------------
# Preview a course presentation inside STEAMX
# --------------------------------------------------

@router.get("/{course_id}/preview")
async def preview_dsai_course(
    background_tasks: BackgroundTasks,
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Preview a course presentation. Login required."""

    course = db.query(DsaiCourse).filter(
        DsaiCourse.id == course_id,
        DsaiCourse.is_active == True
    ).first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="DSAI course not found"
        )

    if not os.path.isfile(course.storage_path):
        raise HTTPException(
            status_code=404,
            detail="Presentation file not found"
        )

    extension = os.path.splitext(course.filename)[1].lower()

    # PDF files can be previewed directly.
    if extension == ".pdf":
        return FileResponse(
            path=course.storage_path,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "inline"
            }
        )

    # Convert PPT/PPTX to PDF in a temporary directory.
    if extension in [".ppt", ".pptx"]:
        temp_dir = tempfile.mkdtemp(
            prefix="dsai_preview_"
        )

        try:
            pdf_path = convert_presentation_to_pdf(
                input_path=course.storage_path,
                output_dir=temp_dir
            )

            background_tasks.add_task(
                shutil.rmtree,
                temp_dir,
                ignore_errors=True
            )

            return FileResponse(
    path=str(pdf_path),
    media_type="application/pdf",
    headers={
        "Content-Disposition": "inline"
    },
    background=background_tasks
            )
        except Exception as error:
            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )

            raise HTTPException(
                status_code=500,
                detail=f"Presentation conversion failed: {str(error)}"
            )

    raise HTTPException(
        status_code=400,
        detail="Unsupported presentation format"
    )
