import os, base64
from dotenv import load_dotenv

load_dotenv(override=True, verbose=True)
print("Arquivo .env usado:", os.path.abspath(".env"))
t = os.getenv("BOT_TOKEN", "")
parte = t.split(".")[0]
parte += "=" * (-len(parte) % 4)
print("ID do bot desse token:", base64.b64decode(parte).decode())