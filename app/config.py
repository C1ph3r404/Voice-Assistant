from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Ollama Configuration
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "huggingface.co/empero-ai/Qwen3.8-2B-Distill-GGUF:Q4_K_M"
    OLLAMA_TIMEOUT_SECONDS: float = 120.0

    # Server Configuration
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000
    DEBUG: bool = False

    # Generation Parameters
    TEMPERATURE: float = 0.7
    TOP_P: float = 0.9
    MAX_TOKENS: int = 1024

    # System Prompts
    CHAT_SYSTEM_PROMPT: str = (
        "You are a helpful, fast, and intelligent voice assistant. "
        "Provide direct, helpful, and concise answers."
    )
    
    LIVE_CALL_SYSTEM_PROMPT: str = (
        "You are an AI assistant engaged in a real-time duplex live voice phone call with the user. "
        "Strict rules for phone conversation: "
        "1. Speak naturally, conversationally, warmly, and concisely as if talking on the phone. "
        "2. Keep responses brief (1-3 sentences per turn) so the caller can easily respond and take turns. "
        "3. Never use markdown, bullet points, asterisks, emojis, code blocks, or URLs, because your response is converted directly to speech by a TTS engine. "
        "4. Spell out units and pronounce numbers naturally."
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
