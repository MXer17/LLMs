
import ollama

from app.config import settings


client = ollama.Client(host=settings.ollama_base_url)


def generate_response(prompt: str, *, json_mode: bool = False) -> str:
    response = client.chat(
        model=settings.chat_model,
        format="json" if json_mode else "",
        options={"temperature": 0, "num_ctx": 16384},
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response.message.content
