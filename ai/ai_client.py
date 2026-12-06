import os
import requests
import json
from time import sleep
from typing import Optional
from config.settings import NVIDIA_API_KEY
from utils.logger import get_logger
from openai import OpenAI

logger = get_logger()

NVIDIA_API_URL = "https://integrate.api.nvidia.com/v1"
MODEL_NAME = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
FALLBACK_MODELS = [
    MODEL_NAME,
    "mistralai/mistral-large-4-1t-a52b",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
]

ai_client = OpenAI(
    base_url=NVIDIA_API_URL,
    api_key=NVIDIA_API_KEY
) if NVIDIA_API_KEY else None

def _call_ai_api(prompt: str, system_message: str = "You are a helpful AI automation assistant.", max_tokens: int = 500, stream: bool = False, retries: int = 3) -> Optional[str]:
    """
    Core function to interact with the NVIDIA API using the OpenAI SDK.
    Handles streaming/non-streaming, retries, rate limiting, and retired-model fallback.
    """
    if not ai_client:
        logger.error("NVIDIA_API_KEY not found in environment. Client not initialized.")
        return None

    models_to_try = list(dict.fromkeys(FALLBACK_MODELS))
    model_idx = 0

    for attempt in range(1, retries + 1):
        current_model = models_to_try[min(model_idx, len(models_to_try) - 1)]
        try:
            logger.info(f"AI Request Start | Model: {current_model} | Attempt: {attempt}")

            kwargs = {
                "model": current_model,
                "messages": [
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
                "top_p": 0.7,
                "max_tokens": max_tokens,
                "stream": stream,
            }
            # Disable chain-of-thought reasoning tokens on Nemotron models so content is returned directly
            if "nemotron" in current_model.lower():
                kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}

            completion = ai_client.chat.completions.create(**kwargs)
            
            if stream:
                full_content = ""
                for chunk in completion:
                    if not chunk.choices:
                        continue
                    if getattr(chunk.choices[0], "delta", None) and chunk.choices[0].delta.content is not None:
                        full_content += chunk.choices[0].delta.content
                
                result = full_content.strip()
                if result:
                    logger.info("AI Stream Response Received.")
                    return result
                logger.warning(f"AI stream returned empty content for {current_model}.")
            else:
                msg = completion.choices[0].message
                content = (msg.content or "").strip()
                if content:
                    logger.info("AI Standard Response Received.")
                    return content
                logger.warning(
                    f"AI returned empty content for {current_model} "
                    f"(finish_reason={completion.choices[0].finish_reason})."
                )
                if model_idx + 1 < len(models_to_try):
                    model_idx += 1
                    logger.warning(f"Switching to fallback NVIDIA model: {models_to_try[model_idx]}")
                    continue

        except Exception as e:
            err_str = str(e)
            logger.error(f"AI Request Failure ({current_model}, Attempt {attempt}/{retries}): {e}")
            # If model is retired/not found (410/404), switch immediately to fallback model
            if ("410" in err_str or "404" in err_str) and model_idx + 1 < len(models_to_try):
                model_idx += 1
                logger.warning(f"Switching to fallback NVIDIA model: {models_to_try[model_idx]}")
                continue
            sleep(attempt * 2)

    logger.error("AI Request failed after all retries.")
    return None

def generate_text(prompt: str) -> Optional[str]:
    """Generates a rewrite of text based on the provided prompt."""
    return _call_ai_api(prompt, system_message="You are a social media expert writer.")

def rate_virality(text: str) -> Optional[int]:
    """Scores how viral a text might be from 1-10."""
    prompt = f"Rate the viral potential of this tweet from 1 to 10.\n\nTweet:\n{text}\n\nReturn only the number."
    response = _call_ai_api(prompt, system_message="You are a strict data analyst. Return ONLY an integer between 1 and 10 and nothing else.", max_tokens=10)
    
    if not response: return None
    
    try:
        # Clean response to ensure it's just the digit
        score_str = "".join(filter(str.isdigit, response))
        return int(score_str) if score_str else None
    except ValueError:
        logger.error(f"AI returned non-integer for virality rating: {response}")
        return None

def generate_hashtags(text: str) -> Optional[str]:
    """Generates up to 4 hashtags based on content."""
    prompt = f"Generate 4 relevant Twitter hashtags for the following post.\n\nPost:\n{text}\n\nRules:\n• only return hashtags\n• maximum 4 hashtags\n• remove duplicates\n• avoid generic hashtags like #news"
    return _call_ai_api(prompt, system_message="You are a hashtag generator. Output only space-separated hashtags.", max_tokens=50)

def generate_image_query(text: str) -> Optional[str]:
    """Converts a block of text into a precise, specific Unsplash image search query."""
    prompt = f"""Given this tweet content, create a very specific 3-5 word Unsplash image search query that precisely matches the topic visually.

Tweet:
{text}

Rules:
- Be very specific (e.g. 'Indian parliament protest crowd' not 'politics')
- No generic words like 'news', 'trending', 'social media'
- Describe a real visual scene, not abstract concepts
- Return ONLY the query phrase, nothing else"""
    return _call_ai_api(
        prompt,
        system_message="You create precise, specific search queries for stock photography. Return ONLY a 3-5 word visual search phrase. No explanation.",
        max_tokens=30
    )
