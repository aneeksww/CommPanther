import json
import time
from datetime import datetime, timezone

import httpx

from commpanther.errors import AppError
from commpanther.models.analysis import AnalysisResult


BODY_LIMIT = 6000

NOISE_MARKERS = (
    "unsubscribe", "отписаться", "отказаться от рассылки",
    "view in browser", "смотреть в браузере",
)


def _clean_body(text):
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(">"):
            continue
        low = stripped.lower()
        if any(marker in low for marker in NOISE_MARKERS):
            continue
        if stripped.startswith("http://") or stripped.startswith("https://"):
            continue
        lines.append(stripped)
    cleaned = "\n".join(lines)
    if len(cleaned) <= BODY_LIMIT:
        return cleaned
    head = BODY_LIMIT * 3 // 4
    tail = BODY_LIMIT - head
    return cleaned[:head] + "\n...\n" + cleaned[-tail:]

JSON_ATTEMPTS = 2
HTTP_ATTEMPTS = 3
RETRY_STATUSES = {429, 500, 502, 503, 504}

SYSTEM_PROMPT = """
Ты анализируешь входящие письма для приложения CommPanther.

Верни только один JSON-объект. Без markdown, без пояснений, без текста вне JSON.

Формат:
{{
  "category": "urgent | important | later | no_action",
  "rationale": "почему выбрана категория, 1-2 предложения",
  "summary": "суть письма на русском, 1-2 предложения",
  "key_details": ["важный факт 1", "важный факт 2"],
  "actions": ["действие 1", "действие 2"],
  "deadline": "2026-11-05T15:00:00" или null,
  "deadline_status": "confirmed | unclear | absent"
}}

Категории:
- urgent: явный срок сегодня/завтра/в ближайшие дни, срочная просьба, эскалация
- important: требует ответа или действия, но жёсткого срока нет
- later: можно отложить, информация с перспективой действия
- no_action: рассылки, уведомления, реклама, делать ничего не нужно

Дедлайн:
- confirmed: указана точная дата или время; deadline пиши ЛОКАЛЬНЫМ временем пользователя, без пояса и без Z, ровно как в письме; пояса не переводи сам- unclear: срок намёком ("на следующей неделе", "поскорее"), deadline null или приблизительная дата
- absent: срока нет, deadline строго null

Правила:
- category и deadline_status только из перечисленных значений
- rationale и summary на русском языке
- для no_action список actions пустой
- текущая дата: {today}
"""


class LLMService:
    def __init__(self, api_url, api_key, model, timeout_seconds=180, use_json_format=True):
        self.api_url = api_url
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.use_json_format = use_json_format

    def analyze_email(self, email):
        now_local = datetime.now().astimezone()
        offset = now_local.strftime("%z")
        offset_text = f"{offset[:3]}:{offset[3:]}"
        today = now_local.date().isoformat()
        system_prompt = SYSTEM_PROMPT.format(today=today).strip()
        system_prompt += (
            f"\nЧасовой пояс пользователя: UTC{offset_text}. "
            "Время без указания пояса считай временем пользователя и переводи в UTC."
        )

        if "qwen2.5:7b-instruct " in self.model.lower():
            system_prompt += "\n/no_think"

        user_prompt = (
            f"Тема: {email.subject}\n"
            f"От: {email.sender}\n"
            f"Получено: {email.received_at}\n"
            f"Текст:\n{_clean_body(email.body_text)}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        last_error = None

        for attempt in range(JSON_ATTEMPTS):
            raw_answer = self._request(messages)

            try:
                data = json.loads(_strip_code_fences(raw_answer))
                result = AnalysisResult.model_validate(data)
                result.deadline = _to_utc(result.deadline)
                return result
            except Exception as exc:
                last_error = exc
                messages.append({"role": "assistant", "content": raw_answer})
                messages.append({
                    "role": "user",
                    "content": "Ответ не прошёл валидацию. Верни только исправленный JSON по формату, без пояснений.",
                })

        raise AppError(
            code="LLM_INVALID_JSON",
            user_message="ИИ вернул некорректный результат.",
            retryable=True,
            details={"error": str(last_error)},
        )

    def _request(self, messages):
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "max_tokens": 1000,
            "messages": messages,
        }

        if self.use_json_format:
            payload["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self.api_key}"}

        for attempt in range(HTTP_ATTEMPTS):
            try:
                response = httpx.post(
                    self.api_url,
                    json=payload,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )
            except httpx.TimeoutException as exc:
                raise AppError(
                    code="LLM_TIMEOUT",
                    user_message="ИИ не ответил вовремя.",
                    retryable=True,
                ) from exc
            except httpx.HTTPError as exc:
                raise AppError(
                    code="LLM_NETWORK_ERROR",
                    user_message="Не удалось соединиться с сервисом ИИ.",
                    retryable=True,
                    details={"error": str(exc)},
                ) from exc

            if response.status_code in RETRY_STATUSES and attempt < HTTP_ATTEMPTS - 1:
                time.sleep(2 ** attempt)
                continue

            return self._parse_response(response)

        raise AppError(
            code="LLM_API_ERROR",
            user_message="Сервис ИИ временно недоступен.",
            retryable=True,
        )

    @staticmethod
    def _parse_response(response):
        if response.status_code == 401:
            raise AppError(
                code="LLM_AUTH_ERROR",
                user_message="Неверный ключ доступа к сервису ИИ.",
                retryable=False,
                details={"status": 401},
            )

        if response.status_code == 404:
            raise AppError(
                code="LLM_MODEL_NOT_FOUND",
                user_message="Модель не найдена. Проверь LLM_MODEL и выполни ollama pull.",
                retryable=False,
                details={"status": 404},
            )

        if response.status_code != 200:
            raise AppError(
                code="LLM_API_ERROR",
                user_message="Ошибка при обращении к сервису ИИ.",
                retryable=True,
                details={
                    "status": response.status_code,
                    "body_preview": response.text[:200],
                },
            )

        try:
            data = response.json()
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise AppError(
                code="LLM_BAD_RESPONSE",
                user_message="Сервис ИИ вернул неожиданный формат ответа.",
                retryable=True,
                details={"error": str(exc)},
            ) from exc


def _to_utc(deadline):
    if deadline is None:
        return None
    if deadline.tzinfo is None:
        deadline = deadline.astimezone()
    return deadline.astimezone(timezone.utc)

def _strip_code_fences(text):
    text = text.strip()

    if text.startswith("```"):
        lines = text.splitlines()

        if lines and lines[0].startswith("```"):
            lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        text = "\n".join(lines)

    return text.strip()