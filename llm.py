import json
from typing import cast
from json_repair import repair_json

from loguru import logger
from openai import OpenAI as Client


class LLM:
    client: Client
    text_model: str
    format_model: str
    temperature: float
    tokenDict: dict
    log_flag = True

    @classmethod
    def init(
        cls,
        api_key: str,
        base_url: str,
        temperature: float,
        text_model: str,
        format_model: str,
    ) -> None:
        cls.temperature = temperature
        cls.client = Client(api_key=api_key, base_url=base_url)
        cls.text_model = text_model
        cls.format_model = format_model
        cls.tokenDict = {
            model: {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            }
            for model in [text_model, format_model]
        }

    @classmethod
    def print_token_usage(cls):
        if not cls.tokenDict:
            logger.debug("[LLM] token consumption: <empty>")
            return

        header = f"{'Model':<20}" f"{'Prompt':>12}" f"{'Completion':>14}" f"{'Total':>12}"
        sep = "-" * len(header)

        lines = [header, sep]

        sum_prompt = 0
        sum_completion = 0
        sum_total = 0

        for model, usage in cls.tokenDict.items():
            p = usage.get("prompt_tokens", 0)
            c = usage.get("completion_tokens", 0)
            t = usage.get("total_tokens", 0)

            sum_prompt += p
            sum_completion += c
            sum_total += t

            lines.append(f"{model:<20}" f"{p:>12,}" f"{c:>14,}" f"{t:>12,}")

        lines.append(sep)
        lines.append(f"{'TOTAL':<20}" f"{sum_prompt:>12,}" f"{sum_completion:>14,}" f"{sum_total:>12,}")

        logger.debug("[LLM] token consumption:\n{}", "\n".join(lines))

    @classmethod
    def record_token_usage(cls, result_dir: str):
        with open(f"{result_dir}/token_usage.json", "w") as f:
            json.dump(cls.tokenDict, f, indent=4)
        logger.debug("[LLM] token consumption:\n{}", LLM.tokenDict)

    @classmethod
    def chat(cls, prompt: str, **kwargs) -> str:
        params = {
            "model": cls.text_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": cls.temperature,
            **kwargs,
        }

        if cls.log_flag:
            logger.debug(f"[LLM] Requesting {cls.text_model}, T:{params['temperature']}, Prompt:\n{prompt}")
        try:
            completion = cls.client.chat.completions.create(**params)
        except Exception as e:
            raise Exception(f"LLM request failed: {e}")
        if not completion.choices:
            raise Exception("LLM response nothing")
        res = completion.choices[0].message.content

        usage = completion.usage
        cls.tokenDict[cls.text_model]["prompt_tokens"] += usage.prompt_tokens
        cls.tokenDict[cls.text_model]["completion_tokens"] += usage.completion_tokens
        cls.tokenDict[cls.text_model]["total_tokens"] += usage.total_tokens

        if cls.log_flag:
            logger.debug(
                f"[LLM] Response from {cls.text_model} (prompt_tokens={usage.prompt_tokens}, completion_tokens={usage.completion_tokens}, total_tokens={usage.total_tokens}):\n{res}"
            )
        return res

    @classmethod
    def format_to_json(cls, res: str, type_definition: str, format_model: str | None = None) -> dict:
        if format_model is None:
            format_model = cls.format_model

        prompt = f"""
{res}

---

Given the LLM response above, please extract the relevant information and present it in the following 'TypeScript definition' format:
{type_definition}
Please review the raw content thoroughly and provide a comprehensive answer.
Only output the JSON object that exactly matches the specified 'TypeScript definition' description.
        """.strip()

        try:
            completion = cls.client.chat.completions.create(
                model=format_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
            )
        except Exception as e:
            raise Exception(f"LLM request failed: {e}")

        if not completion.choices:
            raise Exception("LLM response nothing")

        usage = completion.usage
        if usage is None:
            raise Exception("LLM usage is none")

        cls.tokenDict[cls.format_model]["prompt_tokens"] += usage.prompt_tokens
        cls.tokenDict[cls.format_model]["completion_tokens"] += usage.completion_tokens
        cls.tokenDict[cls.format_model]["total_tokens"] += usage.total_tokens

        formatted_res = completion.choices[0].message.content
        if formatted_res is None:
            raise Exception("LLM response nothing")
        if cls.log_flag:
            logger.debug(
                f"[LLM] Formated response from {format_model} (prompt_tokens={usage.prompt_tokens}, completion_tokens={usage.completion_tokens}, total_tokens={usage.total_tokens}):\n{formatted_res}"
            )
        try:
            return cast(
                dict,
                repair_json(formatted_res, return_objects=True, ensure_ascii=False),
            )
        except:
            raise Exception("Formatting llm response failed")
