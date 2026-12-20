"""Task CRUD, always scoped to the authenticated user.

A task that belongs to someone else is indistinguishable from one that
does not exist: both return ``404``, so task ids cannot be probed to
learn about other users' data.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Task, User
from app.schemas import TaskCreate, TaskOut, TaskPage, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _get_owned_task(db: Session, task_id: int, owner: User) -> Task:
    task = db.scalar(
        select(Task).where(Task.id == task_id, Task.owner_id == owner.id)
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )
    return task


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    """Create a task owned by the authenticated user."""
    task = Task(**payload.model_dump(), owner_id=current_user.id)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("", response_model=TaskPage)
def list_tasks(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    completed: bool | None = Query(
        default=None, description="Filter by completion status"
    ),
    search: str | None = Query(
        default=None, max_length=200, description="Match against the title"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskPage:
    """List the authenticated user's tasks, newest first, paginated."""
    conditions = [Task.owner_id == current_user.id]
    if completed is not None:
        conditions.append(Task.completed.is_(completed))
    if search:
        conditions.append(Task.title.ilike(f"%{search}%"))

    total = db.scalar(
        select(func.count()).select_from(Task).where(*conditions)
    )
    items = db.scalars(
        select(Task)
        .where(*conditions)
        .order_by(Task.created_at.desc(), Task.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return TaskPage(
        items=list(items), total=total or 0, limit=limit, offset=offset
    )


@router.get("/{task_id}", response_model=TaskOut)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    """Fetch one of the authenticated user's tasks by id."""
    return _get_owned_task(db, task_id, current_user)


@router.put("/{task_id}", response_model=TaskOut)
def replace_task(
    task_id: int,
    payload: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    """Replace a task entirely (fields omitted from the payload reset)."""
    task = _get_owned_task(db, task_id, current_user)
    for field, value in payload.model_dump().items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    """Update only the fields present in the payload."""
    task = _get_owned_task(db, task_id, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Delete one of the authenticated user's tasks."""
    task = _get_owned_task(db, task_id, current_user)
    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
