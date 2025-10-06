from fastapi import FastAPI, Body, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from telegram_client import query_telegram, lifespan
from llm_model import query_gemini

app = FastAPI(lifespan=lifespan)  # Use Telegram client lifespan handler

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"message": "LLM service running"}

@app.post("/process_interaction")
async def process_interaction(data: dict = Body(...)):
    identity = data.get("identity", "Unknown")
    emotion = data.get("emotion", "Neutral")
    speech_text = data.get("speech_text", "")

    if not speech_text.strip():
        raise HTTPException(status_code=400, detail="No speech text provided")

    prompt = f"User: {identity} (emotion: {emotion}) says: {speech_text}"

    # First try Telegram
    try:
        response_text = await query_telegram(prompt)
    except Exception as telegram_error:
        # If Telegram fails, fallback to Gemini
        try:
            response_text = query_gemini(prompt)
        except Exception as gemini_error:
            # Both failed - report both errors
            raise HTTPException(
                status_code=500,
                detail=f"Both LLM backends failed. Telegram error: {telegram_error}, Gemini error: {gemini_error}"
            )

    return {"reply": response_text}