"""
Retry with exponential backoff — tự động thử lại khi function fail.

WHY retry?
→ Nhiều lỗi là TRANSIENT (tạm thời): network hiccup, server quá tải,
  database lock timeout. Retry sau vài giây → thường thành công.

WHY exponential backoff thay vì retry ngay?
→ Nếu server đang quá tải mà bạn retry ngay → server càng quá tải hơn.
  Backoff cho server thời gian phục hồi:
  Lần 1: chờ 1s, Lần 2: chờ 2s, Lần 3: chờ 4s

WHY jitter?
→ Nếu 100 clients cùng fail lúc 10:00:00, tất cả retry lúc 10:00:01
  → server lại quá tải (thundering herd).
  Jitter = thêm random delay → 100 clients retry rải đều trong 1-2 giây.

PHỎNG VẤN: "Retry strategy nào bạn dùng?"
→ Exponential backoff with jitter.
  - Base delay: 1s
  - Multiplier: 2x mỗi lần
  - Max delay: 30s (cap để không chờ quá lâu)
  - Jitter: +-25% (tránh thundering herd)
  - Max retries: 3 (fail 4 lần = lỗi thật, không phải transient)

PHỎNG VẤN: "Khi nào KHÔNG nên retry?"
→ 1. Lỗi 4xx (client error) — request sai, retry cũng sai.
   2. Lỗi business logic — ví dụ: permission denied, validation error.
   3. Non-idempotent operations — retry tạo order → tạo 2 orders.
   Chỉ retry lỗi TRANSIENT + idempotent operations.
"""

import asyncio
import random
from functools import wraps
from typing import Any, Callable, Optional, Type


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    jitter: bool = True,
    retryable_exceptions: Optional[tuple[Type[Exception], ...]] = None,
):
    """
    Decorator: tự động retry async function khi fail.

    Parameters:
        max_retries: số lần retry tối đa (không tính lần đầu)
        base_delay: delay ban đầu (giây)
        max_delay: delay tối đa (giây) — cap exponential growth
        jitter: thêm random delay để tránh thundering herd
        retryable_exceptions: chỉ retry khi gặp exception trong tuple này.
            Nếu None → retry mọi Exception.

    Usage:
        @retry_with_backoff(max_retries=3, base_delay=1.0)
        async def call_external_api():
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception: Optional[Exception] = None

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    # Nếu chỉ retry certain exceptions, check type
                    if retryable_exceptions and not isinstance(e, retryable_exceptions):
                        raise

                    last_exception = e

                    # Nếu đã dùng hết retry → raise
                    if attempt >= max_retries:
                        break

                    # Tính delay: exponential backoff
                    delay = min(base_delay * (2 ** attempt), max_delay)

                    # Thêm jitter: +-25% để tránh thundering herd
                    if jitter:
                        delay = delay * (0.75 + random.random() * 0.5)

                    await asyncio.sleep(delay)

            # Đã retry hết mà vẫn fail → raise exception cuối cùng
            raise last_exception  # type: ignore[misc]

        # Gắn metadata để monitoring/debug biết function có retry
        wrapper._retry_config = {  # type: ignore[attr-defined]
            "max_retries": max_retries,
            "base_delay": base_delay,
            "max_delay": max_delay,
        }
        return wrapper

    return decorator


def retry_sync_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
):
    """
    Synchronous version of retry_with_backoff.
    Dùng cho non-async functions (ví dụ: database writes).
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            import time

            last_exception: Optional[Exception] = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt >= max_retries:
                        break
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    delay = delay * (0.75 + random.random() * 0.5)
                    time.sleep(delay)

            raise last_exception  # type: ignore[misc]

        return wrapper

    return decorator
