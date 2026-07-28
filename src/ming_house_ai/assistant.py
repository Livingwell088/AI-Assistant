import os

from dotenv import load_dotenv, find_dotenv
from openai import OpenAI
import openai

from prompts import SYSTEM_PROMPT




# client = OpenAI()

def create_client() -> OpenAI:
    """Create and return an authenticated OpenAI client."""

    _ = load_dotenv(find_dotenv())  # read local .env file  
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError("OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")

    # openai.api_key = os.getenv('OPENAI_API_KEY')

    return OpenAI(api_key=api_key)



def ask_assistant(question: str) -> str:

    """Send a customer question to the AI assistant and return the response."""

    cleaned_question = question.strip()

    if not cleaned_question:
        raise ValueError("Question cannot be empty.")

    client = create_client()

    response = client.responses.create(
        model="gpt-4.1-mini",
        instructions=SYSTEM_PROMPT,
        input=cleaned_question,
    )

    return response.output_text


