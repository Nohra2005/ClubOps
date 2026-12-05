"""One client for any OpenAI-compatible provider (D-01): Gemini, Groq, OpenAI, a university gateway...

What a call does, in order:

1. Build the recording key from the model, prompt version, messages and output schema.
2. **Replay mode** (default): return the saved answer, or fail if there is none. Never touches the network.
3. **Record / live mode**: check the budget, call ``{base_url}/chat/completions``, count tokens and cost.
4. Validate the answer against the output schema (a pydantic model). Bad JSON or a wrong shape
   raises ``MALFORMED_MODEL_OUTPUT`` with the cost attached, so the runner retries and the
   spend is still counted (F-40).
5. Record mode saves valid answers only, so a replay always gives a usable answer.

Errors are mapped to the shared ``ErrorCode`` set, so the runner decides retry / fallback / fail.
Every call, successful or not, replayed or paid, writes one metadata-only trace line (J-37).
The API key is never logged, traced or written to a recording.
"""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from clubops import debuglog
from clubops.capabilities import registry
from clubops.capabilities.runner import CapabilityError, Usage, explain
from clubops.config import ModelMode, Settings
from clubops.contracts.common import ErrorCode, Status, TraceMeta
from clubops.model import trace
from clubops.model.budget import Budget
from clubops.model.recordings import Recording, RecordingStore, recording_key

T = TypeVar("T", bound=BaseModel)

LOG = logging.getLogger(__name__)

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


@dataclass(frozen=True)
class ModelRequest:
    """What a capability asks the model. ``prompt_version`` changes whenever the prompt text changes."""

    prompt_version: str
    system: str
    user: str
    max_tokens: int = 1500
    temperature: float = 0.0
    # True for answer shapes known to be too big for providers' structured output: send the shape in the
    # instructions and ask for plain JSON, instead of a request that is refused first (F-162).
    schema_in_prompt: bool = False
    # Which capability this call serves, for its trace line (J-37). Not part of the prompt or the recording key.
    capability: str = "model"

    def messages(self) -> list[dict[str, str]]:
        return [{"role": "system", "content": self.system}, {"role": "user", "content": self.user}]


def _version_of(capability: str) -> str:
    """The registry's version; 0.0.0 for a call that is not a registered capability (an evaluation baseline)."""
    try:
        return registry.get(capability).version
    except KeyError:
        return "0.0.0"


@dataclass
class _Call:
    """What one call has spent so far, kept up to date so a failure is traced with it."""

    usage: Usage
    retries: int = 0


def _strip_fences(text: str) -> str:
    match = _FENCE.match(text)
    return match.group(1) if match else text.strip()


def _json_object(text: str) -> Any:
    """The answer as JSON. The model sometimes wrote a stray tag before or text after an otherwise valid object
    (``<invoke-tool>{...}``); the first complete object is read, nothing else is changed (F-680). Code checks only
    the shape here; the contract still validates every field."""
    body = _strip_fences(text)
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        start = body.find("{")
        if start < 0:
            raise
        value, _end = json.JSONDecoder().raw_decode(body[start:])
        if not isinstance(value, dict):
            raise
        return value


_SCHEMA_REFUSED = re.compile(r"schema|grammar", re.IGNORECASE)


def provider_schema(schema: Any) -> Any:
    """The answer schema in the subset providers accept (F-162): ``oneOf`` becomes ``anyOf``; pydantic's
    ``discriminator``, ``default`` and length/count/pattern limits are dropped; "X or null" becomes X (an
    optional field is simply left out of ``required``). Smaller schemas also keep the provider's compiled
    grammar under its size limit. Validation still uses the full pydantic model."""
    if isinstance(schema, list):
        return [provider_schema(v) for v in schema]
    if not isinstance(schema, dict):
        return schema
    out: dict[str, Any] = {}
    for key, value in schema.items():
        if key in {"discriminator", "default", "maxItems", "minItems", "maxLength", "minLength", "pattern"}:
            continue  # length and count limits blow up the provider's grammar; pydantic still enforces them
        if key in {"anyOf", "oneOf"}:
            options = [o for o in value if o != {"type": "null"}]
            if len(options) == 1:
                out.update(provider_schema(options[0]))
                continue
            out["anyOf"] = provider_schema(options)
            continue
        out[key] = provider_schema(value)
    return out


# What a provider calls it when it stopped because the answer hit the length limit: OpenAI-style
# "length", Anthropic-style "max_tokens", Gemini's "MAX_TOKENS" (compared lower-cased).
TRUNCATED_STOPS = frozenset({"length", "max_tokens"})

# Seconds to wait before each retry of a call that failed for a passing reason.
RETRY_PAUSES_S = (2.0, 5.0)


class ModelClient:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout_s: float = 60.0,
    ) -> None:
        self.settings = settings
        self.recordings = RecordingStore(settings.recordings_dir)
        self._transport = transport
        self._timeout_s = timeout_s

    # ------------------------------------------------------------------ public

    def complete(self, request: ModelRequest, output: type[T], budget: Budget | None = None) -> tuple[T, Usage]:
        """Ask the model and return the validated answer plus what it cost. Writes one trace line."""
        started_at, began = datetime.now(UTC), time.monotonic()
        call = _Call(
            Usage(
                model=self.settings.model,
                prompt_version=request.prompt_version,
                replayed=self.settings.mode is ModelMode.REPLAY,
            )
        )
        error: ErrorCode | None = ErrorCode.INTERNAL  # what stands if something unexpected is raised
        try:
            answer = self._complete(request, output, budget, call)
            error = None
            return answer
        except CapabilityError as err:
            error = err.code
            if err.usage.model:  # a paid answer that was unusable: its tokens and cost still count
                call.usage = err.usage
            raise
        finally:
            self._trace(request, call, started_at, int((time.monotonic() - began) * 1000), error)

    # ----------------------------------------------------------------- private

    def _trace(
        self, request: ModelRequest, call: _Call, started_at: datetime, latency_ms: int, error: ErrorCode | None
    ) -> None:
        """Metadata only. A trace that cannot be written never breaks the request; the log names no content."""
        try:
            meta = TraceMeta(
                trace_id=uuid.uuid4().hex,
                capability=request.capability,
                capability_version=_version_of(request.capability),
                prompt_version=call.usage.prompt_version,
                model=call.usage.model,
                started_at=started_at,
                latency_ms=latency_ms,
                tokens_in=call.usage.tokens_in,
                tokens_out=call.usage.tokens_out,
                cost_usd=call.usage.cost_usd,
                retries=call.retries,
                replayed=call.usage.replayed,
                run_id=trace.current_run(),
            )
            trace.write(self.settings.trace_path, meta, Status.OK if error is None else Status.FAILED, error)
        except Exception as err:  # the error's type only: its message could quote a value
            LOG.warning("model call trace not written (%s)", type(err).__name__)

    def _complete(self, request: ModelRequest, output: type[T], budget: Budget | None, call: _Call) -> tuple[T, Usage]:
        model = self.settings.model or "unset"
        key = recording_key(model, request.prompt_version, request.messages(), output.model_json_schema())

        if self.settings.mode is ModelMode.REPLAY:
            saved = self.recordings.get(key)
            if saved is None:
                raise CapabilityError(
                    ErrorCode.NOT_FOUND,
                    f"no recording for prompt {request.prompt_version}; run once with CLUBOPS_MODEL_MODE=record",
                )
            usage = Usage(
                model=saved.model,
                prompt_version=saved.prompt_version,
                tokens_in=saved.tokens_in,
                tokens_out=saved.tokens_out,
                replayed=True,
            )
            if budget is not None:
                budget.check()
                budget.charge(usage)
            call.usage = usage
            return self._parse(saved.text, output, usage), usage

        started = time.monotonic()
        text = ""
        try:
            if budget is not None:
                budget.check()
            text, usage = self._call(request, output, call)
            call.usage = usage
            if budget is not None:
                budget.charge(usage)
            parsed = self._parse(text, output, usage)
        except CapabilityError as err:
            debuglog.log(
                "model_error",
                model=model,
                prompt_version=request.prompt_version,
                code=str(err.code),
                message=err.message,
                seconds=round(time.monotonic() - started, 2),
                answer_head=text[:300],
            )
            raise
        debuglog.log(
            "model_ok",
            model=model,
            prompt_version=request.prompt_version,
            seconds=round(time.monotonic() - started, 2),
            tokens_in=usage.tokens_in,
            tokens_out=usage.tokens_out,
        )
        if self.settings.mode is ModelMode.RECORD:
            self.recordings.put(
                Recording(
                    key=key,
                    model=model,
                    prompt_version=request.prompt_version,
                    text=text,
                    tokens_in=usage.tokens_in,
                    tokens_out=usage.tokens_out,
                )
            )
        return parsed, usage

    def _cost(self, tokens_in: int, tokens_out: int) -> Decimal:
        per_million = Decimal(1_000_000)
        cost_in = Decimal(tokens_in) * self.settings.price_in_per_mtok
        cost_out = Decimal(tokens_out) * self.settings.price_out_per_mtok
        return (cost_in + cost_out) / per_million

    def _call(self, request: ModelRequest, output: type[BaseModel], call: _Call) -> tuple[str, Usage]:
        s = self.settings
        if not (s.base_url and s.api_key and s.model):
            raise CapabilityError(
                ErrorCode.INTERNAL,
                "model not configured: set CLUBOPS_BASE_URL, CLUBOPS_API_KEY and CLUBOPS_MODEL",
            )
        if s.price_in_per_mtok <= 0 or s.price_out_per_mtok <= 0:  # F-521: never count a live call as $0
            raise CapabilityError(
                ErrorCode.INTERNAL,
                "model prices not set: set CLUBOPS_PRICE_IN_PER_MTOK and CLUBOPS_PRICE_OUT_PER_MTOK above 0, "
                "or every cost reads $0 and the per-plan cap never stops a run",
            )
        body: dict[str, Any] = {
            "model": s.model,
            "messages": request.messages(),
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            # The provider is given the exact answer shape, so the model fills our fields instead of
            # inventing its own (seen on 2026-11-05 with mid-priced models, F-160). Validation below still decides.
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": output.__name__,
                    "schema": provider_schema(output.model_json_schema()),
                    "strict": False,
                },
            },
        }
        if s.reasoning_effort:
            if "generativelanguage.googleapis.com" in s.base_url:
                body["reasoning_effort"] = s.reasoning_effort  # Gemini's OpenAI endpoint: top-level field
            else:
                body["reasoning"] = {"effort": s.reasoning_effort}
        if "openrouter.ai" in s.base_url:
            # Club text is redacted, but still: only providers that don't keep or train on prompts (D-88).
            body["provider"] = {"data_collection": "deny"}
        headers = {"Authorization": f"Bearer {s.api_key.get_secret_value()}"}
        response = None if request.schema_in_prompt else self._post(body, headers, call)
        if response is None or (response.status_code == 400 and _SCHEMA_REFUSED.search(response.text)):
            # Some answer shapes are too big for the provider's structured output (F-162): ask for plain JSON
            # and put the shape in the instructions instead.
            schema = json.dumps(provider_schema(output.model_json_schema()), separators=(",", ":"))
            messages = request.messages()
            messages[0] = {
                **messages[0],
                "content": f"{messages[0]['content']}\n\nAnswer JSON matching this schema: {schema}",
            }
            plain = {**body, "messages": messages, "response_format": {"type": "json_object"}}
            response = self._post(plain, headers, call)

        if response.status_code == 429:
            raise CapabilityError(ErrorCode.RATE_LIMITED, "model provider rate limit")
        if response.status_code in (401, 403):
            raise CapabilityError(ErrorCode.INTERNAL, "model provider refused the API key")
        if response.status_code >= 400:
            raise CapabilityError(ErrorCode.UPSTREAM_ERROR, f"model provider returned HTTP {response.status_code}")

        try:
            payload = response.json()
            choice = payload["choices"][0]
            text = choice["message"]["content"] or ""
            stop = str(choice.get("finish_reason") or "")
            tokens = payload.get("usage") or {}
            tokens_in = int(tokens.get("prompt_tokens", 0))
            tokens_out = int(tokens.get("completion_tokens", 0))
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            reason = "unexpected response shape from the model provider"
            raise CapabilityError(ErrorCode.UPSTREAM_ERROR, reason) from exc

        usage = Usage(
            model=s.model,
            prompt_version=request.prompt_version,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=self._cost(tokens_in, tokens_out),
        )
        if stop.lower() in TRUNCATED_STOPS:
            # The provider says it stopped at the answer-length limit, so the JSON is cut off. Say so, rather
            # than the misleading "not JSON" that parsing it would raise (F-168).
            raise CapabilityError(
                ErrorCode.MALFORMED_MODEL_OUTPUT,
                f"the model's answer was cut off at the {request.max_tokens}-token answer limit; "
                "ask for less in one answer",
                usage=usage,
            )
        return text, usage

    def _post(self, body: dict[str, Any], headers: dict[str, str], call: _Call) -> httpx.Response:
        """Send the request. Brief trouble at the provider (timeout, rate limit, 5xx) is retried twice:
        one slow answer must not fail a whole plan. Anything else (bad key, bad request) fails at once."""
        for attempt, pause in enumerate((*RETRY_PAUSES_S, None), start=1):
            began = time.monotonic()
            try:
                with httpx.Client(transport=self._transport, timeout=self._timeout_s) as http:
                    response = http.post(f"{self.settings.base_url}/chat/completions", json=body, headers=headers)
            except httpx.TimeoutException as exc:
                debuglog.log(
                    "http_attempt", attempt=attempt, outcome="timeout", seconds=round(time.monotonic() - began, 2)
                )
                if pause is None:
                    raise CapabilityError(ErrorCode.UPSTREAM_TIMEOUT, "model provider timed out") from exc
            except httpx.HTTPError as exc:
                debuglog.log(
                    "http_attempt",
                    attempt=attempt,
                    outcome=type(exc).__name__,
                    error=str(exc)[:200],
                    seconds=round(time.monotonic() - began, 2),
                )
                if pause is None:
                    reason = f"could not reach the model provider: {type(exc).__name__}"
                    raise CapabilityError(ErrorCode.UPSTREAM_ERROR, reason) from exc
            else:
                debuglog.log(
                    "http_attempt",
                    attempt=attempt,
                    outcome="http",
                    status=response.status_code,
                    seconds=round(time.monotonic() - began, 2),
                    body_head=response.text[:300] if response.status_code >= 400 else "",
                )
                if pause is None or not (response.status_code == 429 or response.status_code >= 500):
                    return response
            time.sleep(pause)
            call.retries += 1
        raise AssertionError("unreachable")  # the last pass above always returns or raises

    @staticmethod
    def _parse(text: str, output: type[T], usage: Usage) -> T:
        try:
            return output.model_validate(_json_object(text))
        except json.JSONDecodeError as exc:
            raise CapabilityError(
                ErrorCode.MALFORMED_MODEL_OUTPUT, f"model answer did not match {output.__name__}: not JSON", usage=usage
            ) from exc
        except ValidationError as exc:
            raise CapabilityError(
                ErrorCode.MALFORMED_MODEL_OUTPUT,
                f"model answer did not match {output.__name__}: {explain(exc)}"[:300],
                usage=usage,
            ) from exc
