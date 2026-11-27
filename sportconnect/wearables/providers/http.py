"""Shared HTTP helpers for wearable provider clients.

``request_with_backoff`` wraps ``requests.request`` with rate-limit
(``429`` + ``Retry-After``) and transient-failure (``5xx``, network)
retries using capped exponential backoff. Provider clients call it instead
of ``requests.request`` directly so every integration gets the same
politeness rules.
"""

import logging
import time

import requests

logger = logging.getLogger("sportconnect.wearables")

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _retry_delay(response, attempt, backoff_base):
    retry_after = response.headers.get("Retry-After", "")
    try:
        return float(retry_after)
    except (TypeError, ValueError):
        return backoff_base * (2 ** attempt)


def request_with_backoff(
    method,
    url,
    *,
    max_retries=3,
    backoff_base=0.5,
    max_delay=30.0,
    sleep=time.sleep,
    **kwargs,
):
    """``requests.request`` with retries for 429/5xx and network errors.

    Returns the final ``requests.Response`` (callers still
    ``raise_for_status``); re-raises the last network exception once
    retries are exhausted.
    """
    for attempt in range(max_retries + 1):
        try:
            response = requests.request(method, url, **kwargs)
        except requests.RequestException:
            if attempt == max_retries:
                raise
            sleep(min(max_delay, backoff_base * (2 ** attempt)))
            continue
        if response.status_code in RETRYABLE_STATUS and attempt < max_retries:
            delay = min(
                max_delay, _retry_delay(response, attempt, backoff_base)
            )
            logger.info(
                "provider request %s %s -> %s; retrying in %.1fs",
                method, url, response.status_code, delay,
            )
            sleep(delay)
            continue
        return response
    raise AssertionError("unreachable")
