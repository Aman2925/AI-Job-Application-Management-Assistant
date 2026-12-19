import os
import asyncio
from dotenv import load_dotenv
from telethon import TelegramClient

load_dotenv()

API_ID = int(os.getenv("TELEGRAM_API_ID"))
API_HASH = os.getenv("TELEGRAM_API_HASH")

client = TelegramClient(
    "job_referral_session",
    API_ID,
    API_HASH
)

async def main():
    await client.start()

    print("\nYour Telegram groups and channels:\n")

    async for dialog in client.iter_dialogs():
        if dialog.is_group or dialog.is_channel:
            group_type = "Group" if dialog.is_group else "Channel"
            print(f"{dialog.name} | {group_type} | ID: {dialog.id}")

    await client.disconnect()

asyncio.run(main())
