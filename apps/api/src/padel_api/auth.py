"""Zalogowany użytkownik.

ZAŁOŻENIE (do czasu modułu logowania): prawdziwego logowania jeszcze nie ma. Gdy ustawione jest
`DEV_USER_EMAIL`, każde żądanie działa jako ten użytkownik (tworzony przy pierwszym użyciu).
Bez tej zmiennej API odpowiada 401. Na produkcji `DEV_USER_EMAIL` musi być puste.
Docelowo ta zależność odczyta sesję z ciasteczka httpOnly; endpointy się nie zmienią.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from padel_api.config import Settings, get_settings
from padel_api.db import get_session
from padel_api.models import User


def get_current_user(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    email = settings.dev_user_email
    if not email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="not_authenticated")

    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, name="Dev")
        session.add(user)
        try:
            session.commit()
        except IntegrityError:  # równoległe pierwsze żądania: użytkownik już utworzony
            session.rollback()
            user = session.scalars(select(User).where(User.email == email)).one()
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="user_inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
