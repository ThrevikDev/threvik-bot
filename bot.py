import discord
from discord.ext import commands
import time
import uuid
import json
import aiohttp
import os

# ========= CONFIG =========
TOKEN = "YOUR_TOKEN_HERE"  # UBACI TOKEN RUČNO
AUTHORIZED_USER = 1450575650581905468
DB_PATH = "users.json"

# Render API endpoint
API_URL = "https://threvik-api.onrender.com/get_lines"

# ========= INTENTS =========
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ========= DB LOADING =========
if os.path.exists(DB_PATH):
    with open(DB_PATH, "r", encoding="utf-8") as f:
        users = json.load(f)
else:
    users = {}

def save_db():
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)

# ========= UPLOAD STATE =========
pending_upload = {}  # user_id -> True/False


# ========= EVENTS =========
@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user} (ID: {bot.user.id})")


# ========= COMMANDS =========
@bot.command()
async def ping(ctx):
    await ctx.reply("pong")


@bot.command()
async def upload(ctx):
    if not isinstance(ctx.channel, discord.DMChannel):
        await ctx.reply("Ovu komandu možeš koristiti samo u DM.")
        return

    if ctx.author.id != AUTHORIZED_USER:
        await ctx.reply("Nemaš ovlasti za upload fajla.")
        return

    pending_upload[ctx.author.id] = True
    await ctx.reply("Pošalji mi .txt fajl u sljedećoj poruci.")


@bot.event
async def on_message(message):
    await bot.process_commands(message)

    if isinstance(message.channel, discord.DMChannel):
        if message.author.id == AUTHORIZED_USER and pending_upload.get(message.author.id):

            if not message.attachments:
                await message.channel.send("Moraš poslati .txt fajl kao attachment.")
                return

            att = message.attachments[0]

            if not att.filename.lower().endswith(".txt"):
                await message.channel.send("Fajl mora biti .txt format.")
                return

            data = await att.read()
            with open("latest.txt", "wb") as f:
                f.write(data)

            pending_upload[message.author.id] = False
            await message.channel.send("Fajl uspješno spremljen kao latest.txt ✔")


@bot.command()
async def license(ctx):
    ROLE_ID = 1473822470791368754

    if ROLE_ID not in [r.id for r in ctx.author.roles]:
        await ctx.reply("Nemaš potrebnu ulogu za licencu.")
        return

    user_id = str(ctx.author.id)
    now = time.time()

    if user_id not in users:
        code = str(uuid.uuid4())
        users[user_id] = {
            "license": code,
            "last_time": 0,
            "index": 0,
            "license_time": now
        }
        save_db()
        await ctx.author.send(f"Tvoja licenca (vrijedi 24h): `{code}`")
        await ctx.reply("Licenca poslana u DM.")
        return

    data = users[user_id]
    license_age = now - data.get("license_time", 0)

    if license_age >= 86400:
        code = str(uuid.uuid4())
        data["license"] = code
        data["license_time"] = now
        save_db()
        await ctx.author.send(f"Nova licenca (vrijedi 24h): `{code}`")
        await ctx.reply("Nova licenca poslana u DM.")
    else:
        remaining = int(86400 - license_age)
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        code = data["license"]
        await ctx.author.send(
            f"Tvoja licenca (još vrijedi {hours}h {minutes}m): `{code}`"
        )
        await ctx.reply("Već imaš licencu — poslana opet u DM.")


@bot.command()
async def getlines(ctx):
    user_id = str(ctx.author.id)

    if user_id not in users:
        await ctx.reply("Prvo uzmi licencu: `!license`.")
        return

    license_code = users[user_id]["license"]

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(API_URL, params={"license": license_code}) as resp:
                if resp.status == 200:
                    text = await resp.text()
                    file = discord.File(fp=bytes(text, "utf-8"), filename="lines.txt")
                    await ctx.author.send("Tvojih 1000 linija:", file=file)
                    await ctx.reply("Linije poslane u DM.")
                else:
                    error = await resp.text()
                    await ctx.reply(f"Greška API-ja: {error}")

        except Exception as e:
            await ctx.reply(f"Ne mogu se spojiti na API: {e}")


bot.run(TOKEN)
