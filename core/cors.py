from django.conf import settings
from django.http import HttpResponse


class SimpleCorsMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == 'OPTIONS' and 'HTTP_ACCESS_CONTROL_REQUEST_METHOD' in request.META:
            response = HttpResponse()
        else:
            response = self.get_response(request)

        origin = request.headers.get('Origin')
        allowed = settings.CORS_ALLOWED_ORIGINS
        if origin and ('*' in allowed or origin in allowed):
            response['Access-Control-Allow-Origin'] = origin
            response['Access-Control-Allow-Headers'] = 'Authorization, Content-Type, X-Telegram-Id'
            response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
            response['Vary'] = 'Origin'
        return response
