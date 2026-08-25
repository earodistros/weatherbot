import os
import json
import random
import discord
from discord.ext import commands

# Basic bot setup
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

DATA_FILE = "data.json"

# Utility functions to save/load JSON data
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def get_user_data(data, user_id):
    uid = str(user_id)
    if uid not in data:
        data[uid] = {"balance": 100, "warnings": []}
    return data[uid]

@bot.event
async def on_ready():
    print(f"✅ Bot online as {bot.user.name}")

# ==================== ECONOMY COMMANDS ====================

@bot.command(name="balance", aliases=["bal"])
async def balance(ctx, member: discord.Member = None):
    """Check your or someone else's balance."""
    member = member or ctx.author
    data = load_data()
    user_info = get_user_data(data, member.id)
    await ctx.send(f"💰 **{member.display_name}** has **${user_info['balance']}** coins.")

@bot.command(name="work")
@commands.cooldown(1, 60, commands.BucketType.user)  # 60s cooldown
async def work(ctx):
    """Work to earn money."""
    data = load_data()
    user_info = get_user_data(data, ctx.author.id)
    earned = random.randint(50, 200)
    user_info["balance"] += earned
    save_data(data)
    await ctx.send(f"🛠️ You worked and earned **${earned}** coins!")

@bot.command(name="gamble")
async def gamble(ctx, amount: int):
    """Gamble coins (50/50 chance to double or lose)."""
    if amount <= 0:
        return await ctx.send("❌ You must gamble at least $1.")
    
    data = load_data()
    user_info = get_user_data(data, ctx.author.id)
    
    if user_info["balance"] < amount:
        return await ctx.send("❌ You don't have enough money.")
    
    if random.choice([True, False]):
        user_info["balance"] += amount
        await ctx.send(f"🎉 **WIN!** You won **${amount}** coins! New balance: **${user_info['balance']}**.")
    else:
        user_info["balance"] -= amount
        await ctx.send(f"💀 **LOSS!** You lost **${amount}** coins! New balance: **${user_info['balance']}**.")
    
    save_data(data)

@bot.command(name="steal")
@commands.cooldown(1, 120, commands.BucketType.user)  # 2 min cooldown
async def steal(ctx, target: discord.Member):
    """Attempt to steal money from another user."""
    if target.id == ctx.author.id:
        return await ctx.send("❌ You can't steal from yourself!")
    
    data = load_data()
    thief = get_user_data(data, ctx.author.id)
    victim = get_user_data(data, target.id)
    
    if victim["balance"] < 50:
        return await ctx.send("❌ Target is too poor to rob!")
    
    # 40% success rate
    if random.random() < 0.40:
        stolen = random.randint(10, min(victim["balance"], 150))
        thief["balance"] += stolen
        victim["balance"] -= stolen
        await ctx.send(f"🥷 Success! You stole **${stolen}** from {target.mention}!")
    else:
        fine = random.randint(20, 50)
        thief["balance"] = max(0, thief["balance"] - fine)
        await ctx.send(f"🚨 Caught by the police! You were fined **${fine}**.")
    
    save_data(data)

# ==================== CONFIGURABLE MODERATION ====================

def is_authorized_mod():
    """Custom check: Server Owner OR users with configured Mod Role."""
    async def predicate(ctx):
        if ctx.author.id == ctx.guild.owner_id:
            return True
        
        data = load_data()
        mod_role_id = data.get("config", {}).get(str(ctx.guild.id), {}).get("mod_role_id")
        
        if mod_role_id and discord.utils.get(ctx.author.roles, id=mod_role_id):
            return True
        
        raise commands.CheckFailure("❌ Only the Server Owner or designated Mod Role can run this command.")
    return commands.check(predicate)

@bot.command(name="setmodrole")
@commands.is_owner()  # Only Bot Owner or Server Owner can set this
async def set_mod_role(ctx, role: discord.Role):
    """Set the role authorized to issue warnings (Server Owner Only)."""
    if ctx.author.id != ctx.guild.owner_id:
        return await ctx.send("❌ Only the Server Owner can set the Mod Role.")
    
    data = load_data()
    if "config" not in data:
        data["config"] = {}
    if str(ctx.guild.id) not in data["config"]:
        data["config"][str(ctx.guild.id)] = {}
        
    data["config"][str(ctx.guild.id)]["mod_role_id"] = role.id
    save_data(data)
    await ctx.send(f"✅ Success! Members with the **{role.name}** role can now issue warnings.")

@bot.command(name="warn")
@is_authorized_mod()
async def warn(ctx, member: discord.Member, *, reason: str = "No reason provided"):
    """Warn a user (Allowed only for Server Owner & Mod Role)."""
    data = load_data()
    user_info = get_user_data(data, member.id)
    
    user_info["warnings"].append(reason)
    save_data(data)
    
    total_warns = len(user_info["warnings"])
    await ctx.send(f"⚠️ {member.mention} has been warned! Reason: `{reason}`. Total warnings: **{total_warns}**")

@bot.command(name="warnings")
async def warnings(ctx, member: discord.Member = None):
    """View warnings for yourself or another member."""
    member = member or ctx.author
    data = load_data()
    user_info = get_user_data(data, member.id)
    
    warns = user_info["warnings"]
    if not warns:
        return await ctx.send(f"✅ {member.display_name} has no warnings.")
    
    formatted_warns = "\n".join([f"{i+1}. {w}" for i, w in enumerate(warns)])
    await ctx.send(f"📋 **Warnings for {member.display_name}:**\n{formatted_warns}")

# Error handling for cooldowns and permissions
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"⏳ Cooldown! Try again in `{int(error.retry_after)}s`.")
    elif isinstance(error, commands.CheckFailure):
        await ctx.send(str(error))

# Start the bot
bot.run(os.getenv("DISCORD_TOKEN"))
