"""Why a voice provider refused to answer, for the person: read from the provider's own error codes. Its message may name
the account, so that is never shown or logged."""
from __future__ import annotations

import json
from collections.abc import Mapping

NO_CREDIT, TOO_MANY = "no_credit", "too_many_requests"  # also what the run log says
BAD_KEY, NO_ACCESS = "bad_key", "no_access"
REFUSALS = frozenset({NO_CREDIT, TOO_MANY, BAD_KEY, NO_ACCESS})
TIMED_OUT = "timeout"  # not the provider's word: a slow or lost network, tried again
_WAIT = "is limiting your requests. Wait a minute, then say it again."
_NAMES = {"openai": "OpenAI", "openrouter": "OpenRouter", "qwen": "Alibaba Cloud", "gemini": "Google"}
_NAMES_ZH = {**_NAMES, "qwen": "阿里云"}
_WHY = {
    **{(p, BAD_KEY): f"Your {name} key was refused. Check it, then enter it again." for p, name in _NAMES.items()},
    **{(p, NO_ACCESS): f"{name} refused access. Check that your key may use this voice model." for p, name in _NAMES.items()},
    **{(p, TIMED_OUT): f"{name} did not answer in time. Check your network." for p, name in _NAMES.items()},
    ("qwen", BAD_KEY): "Your DashScope key was refused. Check it, and that it belongs to the region you picked.",
    ("qwen", NO_ACCESS): "Alibaba Cloud refused access. Check the workspace ID, and that your key may use this voice model.",
    ("openai", NO_CREDIT): "Your OpenAI account has no credit left or reached its spending limit. Check Billing on platform.openai.com.",
    ("openai", TOO_MANY): f"OpenAI {_WAIT}",
    ("openrouter", NO_CREDIT): "Your OpenRouter account has no credit left. Add some at openrouter.ai/settings/credits.",
    ("openrouter", TOO_MANY): f"OpenRouter {_WAIT}",
    ("qwen", NO_CREDIT): "Your Alibaba Cloud account has an unpaid balance. Pay it under Expenses and Costs, then wait a few minutes.",
    ("qwen", TOO_MANY): f"Alibaba Cloud {_WAIT}",
    ("gemini", TOO_MANY): "Your Gemini key reached its quota. Wait a minute, or check its quota and billing in Google AI Studio.",
}
_WAIT_ZH = "暂时限制了请求次数。请等一分钟再说一遍。"
_CHINESE = {
    **{_WHY[p, BAD_KEY]: f"你的 {name} 密钥被拒绝。请检查后重新填写。" for p, name in _NAMES.items()},
    **{_WHY[p, NO_ACCESS]: f"{name} 拒绝了访问。请确认你的密钥可以使用这个语音模型。" for p, name in _NAMES.items()},
    **{_WHY[p, TIMED_OUT]: f"{name} 没有及时回应。请检查网络。" for p, name in _NAMES_ZH.items()},
    _WHY["qwen", BAD_KEY]: "你的 DashScope 密钥被拒绝。请检查密钥，并确认它属于你选的地域。",
    _WHY["qwen", NO_ACCESS]: "阿里云拒绝了访问。请检查业务空间 ID，并确认你的密钥可以使用这个语音模型。",
    _WHY["openai", NO_CREDIT]: "你的 OpenAI 账户没有余额了，或已达到消费上限。请在 platform.openai.com 查看 Billing。",
    _WHY["openai", TOO_MANY]: f"OpenAI {_WAIT_ZH}",
    _WHY["openrouter", NO_CREDIT]: "你的 OpenRouter 账户没有余额了。请在 openrouter.ai/settings/credits 充值。",
    _WHY["openrouter", TOO_MANY]: f"OpenRouter {_WAIT_ZH}",
    _WHY["qwen", NO_CREDIT]: "你的阿里云账户已欠费。请在“费用与成本”中付清，等几分钟再试。",
    _WHY["qwen", TOO_MANY]: f"阿里云{_WAIT_ZH}",
    _WHY["gemini", TOO_MANY]: "你的 Gemini 密钥已达到配额。请等一分钟，或在 Google AI Studio 查看配额和账单。",
}
_LIMITED = dict.fromkeys(("rate_limit_exceeded", "slow_down"), TOO_MANY)
# Read 2026-12-23: developers.openai.com/api/docs/guides/error-codes, openrouter.ai/docs/api/reference/errors-and-debugging,
# help.aliyun.com/en/model-studio/error-code-start. OpenAI gives each of its credit and spending codes the type
# ``insufficient_quota``; at Alibaba that code is a request quota.
_CODES: Mapping[str, Mapping[str, str]] = {
    "openai": {**_LIMITED, "insufficient_quota": NO_CREDIT, "invalid_api_key": BAD_KEY, "model_not_found": NO_ACCESS},
    "openrouter": {**_LIMITED, "401": BAD_KEY, "402": NO_CREDIT, "403": NO_ACCESS, "429": TOO_MANY},
    "gemini": {},
    "qwen": {**dict.fromkeys(("Throttling", "Throttling.RateQuota", "Throttling.AllocationQuota", "insufficient_quota"), TOO_MANY),
             "Arrearage": NO_CREDIT, **dict.fromkeys(("InvalidApiKey", "invalid_api_key"), BAD_KEY),
             **dict.fromkeys(("AccessDenied", "access_denied", "AccessDenied.Unpurchased", "Model.AccessDenied",
                              "Workspace.AccessDenied", "ModelNotFound", "model_not_found"), NO_ACCESS)},
}
_STATUS = {401: BAD_KEY, 402: NO_CREDIT, 403: NO_ACCESS, 429: TOO_MANY}


class Refused(ConnectionError):
    """The provider ended a connection for a reason it named; its text is the kind alone."""


def refusal(provider: str, error: object) -> str:
    """The kind of refusal an ``error`` object names, by its ``code`` or else its ``type``; "" for any other."""
    if not isinstance(error, Mapping):
        return ""
    kinds = _CODES[provider]
    return kinds.get(str(error.get("code"))) or kinds.get(str(error.get("type"))) or ""


def provider_error(provider: str, error: object) -> ConnectionError:
    """What ends a connection whose server sent ``error``."""
    kind = refusal(provider, error)
    return Refused(kind) if kind else ConnectionError("provider error")


def error_in(event: Mapping) -> object:
    """The error a server's message carries, or None. Alibaba also sends the bare error, with no ``type``."""
    if event.get("type") == "error":
        return event.get("error") or event
    return event if "type" not in event and "code" in event else None


def not_connected(provider: str, error: Exception) -> ConnectionError:
    """What a connection that could not be set up ends with: a kind the person can act on, or else the error's class.
    Never its message, which may carry the request, the key or the account."""
    if isinstance(error, Refused):
        return Refused(str(error))
    if isinstance(error, TimeoutError):
        return Refused(TIMED_OUT)
    kind = _answered(provider, getattr(error, "response", None))
    return Refused(kind) if kind else ConnectionError(type(error).__name__)


def _answered(provider: str, response: object) -> str:
    """The kind of refusal in an HTTP answer to the request to connect (websockets' ``InvalidStatus``)."""
    try:
        body = json.loads(getattr(response, "body", None) or b"")
    except (ValueError, TypeError, RecursionError):
        body = None
    if isinstance(body, Mapping):
        kind = refusal(provider, body.get("error")) or refusal(provider, body)
        if kind:
            return kind
    return _STATUS.get(getattr(response, "status_code", None), "")


def failed_reply(provider: str, response: Mapping | None) -> str:
    """The kind of refusal that ended a reply (its ``response.done``); "" for any other end."""
    if response is None or response.get("status") != "failed":
        return ""
    details = response.get("status_details")
    return refusal(provider, details.get("error") if isinstance(details, Mapping) else None)


def closed_because(error: Exception) -> str:
    """What is said of a connection that ended with ``error``: its kind only, the message may name the request."""
    return str(error) if isinstance(error, Refused) else type(error).__name__


def in_chinese(reason: str) -> str:
    """The same reason for a person who speaks Chinese; any other text as it is."""
    return _CHINESE.get(reason, reason)


def why(provider: str, kind: str) -> str:
    """What the person is told; "" when the provider named no reason they can act on."""
    return _WHY.get((provider, kind), "")
