import hmac
import hashlib
import json
from urllib.parse import parse_qsl
from django.conf import settings
from rest_framework import authentication, exceptions
from .models import User


def validate_telegram_init_data(init_data_raw: str, bot_token: str) -> dict:
    """
    Проверяет криптографическую подпись initData от Telegram Mini App.
    Возвращает словарь с данными пользователя в случае успеха.
    """
    parsed_data = dict(parse_qsl(init_data_raw, keep_blank_values=True))
    if 'hash' not in parsed_data:
        raise exceptions.AuthenticationFailed("Отсутствует параметр hash в initData.")

    received_hash = parsed_data.pop('hash')

    # Сортируем ключи по алфавиту и формируем data-check-string
    data_check_arr = [f"{k}={v}" for k, v in sorted(parsed_data.items())]
    data_check_string = "\n".join(data_check_arr)

    # Создаем секретный ключ: HMAC_SHA256("WebAppData", bot_token)
    secret_key = hmac.new(
        key=b"WebAppData",
        msg=bot_token.encode('utf-8'),
        digestmod=hashlib.sha256
    ).digest()

    # Вычисляем контрольный хеш
    calculated_hash = hmac.new(
        key=secret_key,
        msg=data_check_string.encode('utf-8'),
        digestmod=hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise exceptions.AuthenticationFailed("Неверная подпись initData (HMAC validation failed).")

    user_json = parsed_data.get('user')
    if not user_json:
        raise exceptions.AuthenticationFailed("Данные пользователя отсутствуют в initData.")

    return json.loads(user_json)


class TelegramMiniAppAuthentication(authentication.BaseAuthentication):
    """
    Кастомный класс аутентификации DRF.
    Поддерживает заголовок `Authorization: tma <initData>`
    и тестовый заголовок `X-Telegram-Id` для локальной отладки через Postman/Swagger.
    """
    def authenticate_header(self, request):
        # Нужно, чтобы без авторизации сервер отвечал 401, а не 403
        return 'tma'

    def authenticate(self, request):
        # 1. Режим отладки для разработки и снятия скриншотов в курсовой
        debug_tg_id = request.headers.get('X-Telegram-Id')
        if settings.DEBUG and debug_tg_id:
            user, _ = User.objects.get_or_create(
                telegram_id=int(debug_tg_id),
                defaults={'username': f'user_{debug_tg_id}', 'first_name': 'Тестовый Студент'}
            )
            return (user, None)

        # 2. Боевая проверка заголовка Authorization: tma <initData>
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('tma '):
            return None

        init_data_raw = auth_header.split(' ', 1)[1]
        if not init_data_raw:
            raise exceptions.AuthenticationFailed("Пустой initData: Mini App нужно открывать через кнопку бота.")
        if not settings.TELEGRAM_BOT_TOKEN:
            raise exceptions.AuthenticationFailed("На сервере не задан TELEGRAM_BOT_TOKEN.")
        tg_user_data = validate_telegram_init_data(init_data_raw, settings.TELEGRAM_BOT_TOKEN)

        user, _ = User.objects.update_or_create(
            telegram_id=tg_user_data['id'],
            defaults={
                'username': tg_user_data.get('username'),
                'first_name': tg_user_data.get('first_name'),
            }
        )
        return (user, None)