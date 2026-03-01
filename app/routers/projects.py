from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import User, Project, Task
from app.schemas import ProjectCreate, ProjectResponse, ProjectDetailResponse, TaskResponse
from app.dependencies import get_current_user

router = APIRouter(prefix="/projects", tags=["Projects"])


def check_project_ownership(project: Project, user: User) -> None:
    """Check if the user owns the project."""
    if project.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to access this project"
        )


@router.get("/", response_model=list[ProjectResponse])
def get_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all projects owned by the current user.
    
    Returns projects sorted by created_at (newest first).
    """
    projects = (
        db.query(Project)
        .filter(Project.owner_id == current_user.id)
        .order_by(Project.created_at.desc())
        .all()
    )
    
    # Build response with task counts
    result = []
    for project in projects:
        task_count = db.query(func.count(Task.id)).filter(Task.project_id == project.id).scalar()
        project_data = ProjectResponse(
            id=project.id,
            name=project.name,
            description=project.description,
            owner_id=project.owner_id,
            created_at=project.created_at,
            updated_at=project.updated_at,
            task_count=task_count,
        )
        result.append(project_data)
    
    return result


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    project_data: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new project.
    
    - **name**: Project name (required)
    - **description**: Project description (optional)
    """
    db_project = Project(
        name=project_data.name,
        description=project_data.description,
        owner_id=current_user.id,
    )
    
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    
    return ProjectResponse(
        id=db_project.id,
        name=db_project.name,
        description=db_project.description,
        owner_id=db_project.owner_id,
        created_at=db_project.created_at,
        updated_at=db_project.updated_at,
        task_count=0,
    )


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific project.
    
    Returns project details including all tasks.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check ownership
    check_project_ownership(project, current_user)
    
    # Get all tasks for this project
    tasks = db.query(Task).filter(Task.project_id == project_id).all()
    
    # Build task responses with assignee usernames
    task_responses = []
    for task in tasks:
        assignee_username = None
        if task.assignee_id:
            assignee = db.query(User).filter(User.id == task.assignee_id).first()
            if assignee:
                assignee_username = assignee.username
        
        task_responses.append(TaskResponse(
            id=task.id,
            title=task.title,
            description=task.description,
            status=task.status,
            project_id=task.project_id,
            assignee_id=task.assignee_id,
            assignee_username=assignee_username,
            created_at=task.created_at,
            updated_at=task.updated_at,
        ))
    
    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        owner_id=project.owner_id,
        created_at=project.created_at,
        updated_at=project.updated_at,
        tasks=task_responses,
    )
