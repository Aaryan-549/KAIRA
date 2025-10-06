import os
import asyncio
from dotenv import load_dotenv
from telethon import TelegramClient

# Load environment variables from a .env file.
# Ensure your .env file contains API_ID and API_HASH.
load_dotenv()

# Your API credentials from my.telegram.org
API_ID = os.getenv("API_ID")
API_HASH = os.getenv("API_HASH")

# Name for your session file, which will be created in the same directory.
SESSION_NAME = "my_telegram_session"

# The bot you want to send a message to.
TARGET_BOT = "@askplexbot"

# The message/prompt you want to send.
PROMPT = "Hello, this is a test"

async def main():
    """
    Connects to Telegram, logs in if necessary, sends a single message
    to a bot, and prints the response.
    """
    # The 'async with' block ensures the client is properly started and disconnected. [9]
    # The first parameter to TelegramClient is the session name. [9]
    print("Connecting to Telegram...")
    async with TelegramClient(SESSION_NAME, API_ID, API_HASH) as client:
        print("Connection successful.")

        # On the first run, this will trigger an interactive login process. [1, 15]
        # On subsequent runs, it will use the created .session file.
        is_authorized = await client.is_user_authorized()
        if not is_authorized:
            print("This appears to be the first time you're logging in.")
            print("Please follow the prompts to enter your phone number and login code.")

        print(f"Sending prompt to {TARGET_BOT}: '{PROMPT}'")
        
        # Send the specified prompt to the target bot.
        await client.send_message(TARGET_BOT, PROMPT)

        # Wait a few seconds to give the bot time to respond.
        print("Waiting 10 seconds for a response...")
        await asyncio.sleep(10)

        print("Fetching the bot's response...")
        # Get the last message from your chat history with the bot.
        messages = await client.get_messages(TARGET_BOT, limit=1)

        # If a message was received and it's not one you sent, print it.
        if messages and not messages[0].out:
            print("\n--- Response from Bot ---")
            print(messages[0].text)
            print("-------------------------\n")
        else:
            print("\nCould not find a new response from the bot.")

if __name__ == "__main__":
    # This runs the main asynchronous function.
    try:
        asyncio.run(main())
    except (TypeError, ValueError) as e:
        print(f"Error: Could not parse API_ID or API_HASH. Please check your .env file. Details: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")