from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.dependencies.auth import AuthDep
from app.models.user import User


async def is_graduate_dep(user: AuthDep) -> User:
    if user.role != "graduate":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="You are not authorized to access this page",
        )
    return user


GraduateDep = Annotated[User, Depends(is_graduate_dep)]


async def is_employer_dep(user: AuthDep) -> User:
    if user.role != "employer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="You are not authorized to access this page",
        )
    return user


EmployerDep = Annotated[User, Depends(is_employer_dep)]
