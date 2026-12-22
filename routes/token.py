from fastapi import APIRouter, HTTPException, status
from datetime import timedelta
from dotenv import load_dotenv
load_dotenv()

import os

from models.token import TelegramAuthRequest, Token
from funcs.telegram_auth import TelegramAuthError, validate_telegram_init_data
from funcs.users import get_user
from funcs.token import create_access_token

TokenAPI = APIRouter()

SECRET_KEY = os.getenv('SECRET_KEY')
ALGORITHM = os.getenv('ALGORITHM')
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES'))

@TokenAPI.post("/token")
async def login_for_access_token(
    payload: TelegramAuthRequest,
) -> Token:
    try:
        auth_data = validate_telegram_init_data(payload.init_data)
    except TelegramAuthError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = await get_user(auth_data["user_id"])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usted no se encuentra registrado",  # Mensaje de error si el usuario no existe
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)  # Calcula la expiración del token
    access_token = create_access_token(
        data={"sub": str(user.user_id), "scopes": user.role},  # Incluimos scopes en el token
        expires_delta=access_token_expires
    )
    return Token(access_token=access_token, token_type="bearer")  # Retorna el token de acceso