import os
import asyncio
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from telethon import TelegramClient

load_dotenv()  # load .env vars

API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN").strip()
 
SESSION_NAME = "my_telegram_session"
TARGET_BOT = "@askplexbot"

client = TelegramClient(SESSION_NAME, API_ID, API_HASH)

@asynccontextmanager
async def lifespan(app):
    print("Connecting Telegram client...")
    await client.start(phone=BOT_TOKEN)
    if not await client.is_user_authorized():
        print("WARNING: Client not authorized. Run standalone for login.")
    yield
    print("Disconnecting Telegram client...")
    await client.disconnect()

async def query_telegram(prompt: str) -> str:
    await client.send_message(TARGET_BOT, prompt)
    await asyncio.sleep(15)  # Wait for bot response

    messages = await client.get_messages(TARGET_BOT, limit=1)
    if messages and not messages[0].out:
        return messages[0].text
    else:
        raise Exception("No response from Telegram bot")
