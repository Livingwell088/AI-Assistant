




import os

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI


def create_client() -> OpenAI:
    """Create and return an authenticated OpenAI client."""

    _ = load_dotenv(find_dotenv())  # read local .env file  
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError("OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")

    # openai.api_key = os.getenv('OPENAI_API_KEY')

    return OpenAI(api_key=api_key)

