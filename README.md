# Technician expense chat    (Sprints project)


A Streamlit app for extracting technician expenses from text and receipt images, validating the result with Pydantic, and saving confirmed expenses to `expenses.json`.

## Project layout

- `app.py`: Streamlit interface and saved-expense view
- `schemas.py`: Pydantic models for expenses and extraction results
- `model_config.py`: Gemini environment setup, client configuration, and extraction prompt
- `expense_service.py`: Gemini extraction, error handling, and JSON persistence

## Setup

1. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Set the Gemini API credentials in `.env`:
   ```dotenv
   gemini_secret_key=your_gemini_api_key
   model_name=gemini-3.5-flash-lite
   ```
   `gemini-3.5-flash-lite` supports text and image input with structured output. Google lists standard input and output as free of charge, subject to the current quota for your AI Studio project. Check [AI Studio rate limits](https://aistudio.google.com/rate-limit) if a request returns a quota error.
3. Start the app:
   ```powershell
   streamlit run app.py
   ```

The app supports multiple expenses in one message and multiple receipt images. It saves the amount, category, description, optional merchant and date, technician, source message, timestamp, and a unique ID. Amounts must be positive. If the model cannot confidently extract an amount, the expense is not saved and the app asks for clarification.

Transient Gemini server errors are retried once. Quota and deadline errors are not retried; the app displays an actionable message and leaves saved data unchanged.
