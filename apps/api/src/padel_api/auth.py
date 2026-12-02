"""Zalogowany użytkownik.

Tymczasowy stub do czasu modułu logowania (sesja w ciasteczku httpOnly). Bez logowania każde
żądanie dostaje 401. Lokalnie można ustawić `DEV_USER_EMAIL`, wtedy wszystkie żądania działają
jako ten użytkownik (tworzony przy pierwszym użyciu). Nigdy nie ustawiaj tego na produkcji.
"""

from typing import Annotated

from fastapi import Depends, HTTPException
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
    # TODO(auth): odczyt sesji z ciasteczka, gdy powstanie moduł logowania.
    if not settings.dev_user_email:
        raise HTTPException(status_code=401, detail="not_authenticated")
    user = session.scalar(select(User).where(User.email == settings.dev_user_email))
    if user is None:
        user = User(email=settings.dev_user_email, name="Dev")
        session.add(user)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()  # równoległe żądanie utworzyło go pierwsze
            user = session.scalars(select(User).where(User.email == settings.dev_user_email)).one()
    if not user.is_active:
        raise HTTPException(status_code=403, detail="user_inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
