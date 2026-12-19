
import ollama

from app.config import settings


client = ollama.Client(host=settings.ollama_base_url)


def generate_response(prompt: str) -> str:
    response = client.chat(
        model=settings.chat_model,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response.message.content
