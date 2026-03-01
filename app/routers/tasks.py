from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Project, Task
from app.schemas import TaskCreate, TaskUpdate, TaskResponse
from app.dependencies import get_current_user

router = APIRouter(tags=["Tasks"])


def check_project_ownership(project: Project, user: User) -> None:
    """Check if the user owns the project."""
    if project.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to access tasks in this project"
        )


def get_assignee_username(db: Session, assignee_id: int | None) -> str | None:
    """Get username for an assignee ID."""
    if assignee_id is None:
        return None
    assignee = db.query(User).filter(User.id == assignee_id).first()
    return assignee.username if assignee else None


@router.get("/projects/{project_id}/tasks/", response_model=list[TaskResponse])
def get_tasks(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all tasks in a specific project.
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
    
    # Build response with assignee usernames
    result = []
    for task in tasks:
        task_response = TaskResponse(
            id=task.id,
            title=task.title,
            description=task.description,
            status=task.status,
            project_id=task.project_id,
            assignee_id=task.assignee_id,
            assignee_username=get_assignee_username(db, task.assignee_id),
            created_at=task.created_at,
            updated_at=task.updated_at,
        )
        result.append(task_response)
    
    return result


@router.post("/projects/{project_id}/tasks/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: int,
    task_data: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new task in a project.
    
    - **title**: Task title (required)
    - **description**: Task description (optional)
    - **assignee_id**: ID of user to assign the task to (optional)
    
    New tasks have status "todo" by default.
    """
    # Check if project exists and user owns it
    project = db.query(Project).filter(Project.id == project_id).first()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    check_project_ownership(project, current_user)
    
    # Validate assignee_id if provided
    if task_data.assignee_id is not None:
        assignee = db.query(User).filter(User.id == task_data.assignee_id).first()
        if not assignee:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee user not found"
            )
    
    # Create task
    db_task = Task(
        title=task_data.title,
        description=task_data.description,
        status="todo",
        project_id=project_id,
        assignee_id=task_data.assignee_id,
    )
    
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    
    return TaskResponse(
        id=db_task.id,
        title=db_task.title,
        description=db_task.description,
        status=db_task.status,
        project_id=db_task.project_id,
        assignee_id=db_task.assignee_id,
        assignee_username=get_assignee_username(db, db_task.assignee_id),
        created_at=db_task.created_at,
        updated_at=db_task.updated_at,
    )


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_data: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a task (partial update).
    
    Can update: title, description, status, assignee_id
    """
    # Get task
    task = db.query(Task).filter(Task.id == task_id).first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    # Check if user owns the project
    project = db.query(Project).filter(Project.id == task.project_id).first()
    check_project_ownership(project, current_user)
    
    # Validate assignee_id if provided
    if task_data.assignee_id is not None:
        assignee = db.query(User).filter(User.id == task_data.assignee_id).first()
        if not assignee:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee user not found"
            )
    
    # Update fields
    update_data = task_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(task, field, value)
    
    db.commit()
    db.refresh(task)
    
    return TaskResponse(
        id=task.id,
        title=task.title,
        description=task.description,
        status=task.status,
        project_id=task.project_id,
        assignee_id=task.assignee_id,
        assignee_username=get_assignee_username(db, task.assignee_id),
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a task.
    """
    # Get task
    task = db.query(Task).filter(Task.id == task_id).first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    # Check if user owns the project
    project = db.query(Project).filter(Project.id == task.project_id).first()
    check_project_ownership(project, current_user)
    
    # Delete task
    db.delete(task)
    db.commit()
    
    return None
