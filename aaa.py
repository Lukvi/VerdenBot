import os
from dotenv import load_dotenv

load_dotenv()
print("DEBUG BOT_TOKEN =", os.getenv("BOT_TOKEN"))
print("DEBUG MONGO_URI =", os.getenv("MONGODB_TOKEN"))
