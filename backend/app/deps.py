from fastapi import Request


def client_ip(request: Request) -> str:
    # TODO (Week 7): behind Nginx, trust X-Forwarded-For only from known proxy addresses.
    return request.client.host if request.client else "unknown"
