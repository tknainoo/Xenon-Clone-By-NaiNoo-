import discord
from discord.ext import commands, tasks
from discord import app_commands
from discord.ui import View, Button
import json
import os
import aiohttp

intents = discord.Intents.default()
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

BACKUP_FOLDER = "backups"
ICON_FOLDER = os.path.join(BACKUP_FOLDER, "icons")
os.makedirs(BACKUP_FOLDER, exist_ok=True)
os.makedirs(ICON_FOLDER, exist_ok=True)

BANNER_URL = "https://i.pinimg.com/736x/37/cc/35/37cc3559ff744a7402bf8e21be78dff6.jpg"

LOG_CHANNEL_ID = 1404179126016933921  # Channel for backup logs

# -------------------------
# Activity Status
# -------------------------
activity_statuses = [
    "P.help | P.play",
    "NaiNoo Development <3"
]

@tasks.loop(minutes=5)
async def rotate_status():
    users = sum(g.member_count for g in bot.guilds)
    if len(activity_statuses) < 3:
        activity_statuses.append(f"Trusted By {users} Users")
    else:
        activity_statuses[2] = f"Trusted By {users} Users"
    status = activity_statuses.pop(0)
    activity_statuses.append(status)
    await bot.change_presence(activity=discord.Game(status))

# -------------------------
# Helper: Create Embed
# -------------------------
def create_embed(title: str, description: str, color=0x00ff00):
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_image(url=BANNER_URL)
    embed.set_footer(text="Backup Bot • Your server, safe and secure")
    return embed

# -------------------------
# Helper Functions
# -------------------------
def serialize_overwrites(overwrites: dict):
    result = {}
    for target, perms in overwrites.items():
        key = f"role:{target.name}" if isinstance(target, discord.Role) else f"user:{target.id}"
        result[key] = {"allow": perms.pair()[0].value, "deny": perms.pair()[1].value}
    return result

def deserialize_overwrites(data: dict, guild: discord.Guild, role_map: dict):
    overwrites = {}
    for key, perms in data.items():
        allow = discord.Permissions(perms["allow"])
        deny = discord.Permissions(perms["deny"])
        if key.startswith("role:"):
            role_name = key.split(":", 1)[1]
            role = role_map.get(role_name) or discord.utils.get(guild.roles, name=role_name)
            if role:
                overwrites[role] = discord.PermissionOverwrite.from_pair(allow, deny)
        elif key.startswith("user:"):
            user_id = int(key.split(":", 1)[1])
            member = guild.get_member(user_id)
            if member:
                overwrites[member] = discord.PermissionOverwrite.from_pair(allow, deny)
    return overwrites

async def download_icon(url: str, guild_id: int):
    if not url:
        return None
    filename = os.path.join(ICON_FOLDER, f"{guild_id}.png")
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status == 200:
                with open(filename, "wb") as f:
                    f.write(await resp.read())
                return filename
    return None

# -------------------------
# Backup Function
# -------------------------
async def save_backup(guild: discord.Guild, interaction: discord.Interaction):
    data = {
        "server_settings": {
            "name": guild.name,
            "afk_channel": guild.afk_channel.name if guild.afk_channel else None,
            "afk_timeout": guild.afk_timeout,
            "verification_level": guild.verification_level.value,
            "default_notifications": guild.default_notifications.value,
            "explicit_content_filter": guild.explicit_content_filter.value,
            "system_channel": guild.system_channel.name if guild.system_channel else None,
            "icon": str(guild.icon.url) if guild.icon else None
        },
        "roles": [],
        "categories": []
    }

    if guild.icon:
        await download_icon(str(guild.icon.url), guild.id)

    await interaction.response.send_message(embed=create_embed("📦 Backup", "Starting backup… 100%"), ephemeral=True)

    # Backup Roles
    for role in [r for r in guild.roles if not r.is_default()]:
        data["roles"].append({
            "name": role.name,
            "permissions": role.permissions.value,
            "colour": role.colour.value,
            "hoist": role.hoist,
            "mentionable": role.mentionable,
            "position": role.position
        })

    # Backup Categories & Channels
    for category in guild.categories:
        cat_data = {"name": category.name, "overwrites": serialize_overwrites(category.overwrites), "channels": []}
        for channel in category.channels:
            if isinstance(channel, discord.TextChannel):
                cat_data["channels"].append({
                    "type": "text",
                    "name": channel.name,
                    "topic": channel.topic,
                    "nsfw": channel.is_nsfw(),
                    "overwrites": serialize_overwrites(channel.overwrites)
                })
            elif isinstance(channel, discord.VoiceChannel):
                cat_data["channels"].append({
                    "type": "voice",
                    "name": channel.name,
                    "bitrate": channel.bitrate,
                    "user_limit": channel.user_limit,
                    "overwrites": serialize_overwrites(channel.overwrites)
                })
        data["categories"].append(cat_data)

    path = os.path.join(BACKUP_FOLDER, f"{guild.id}.backup.txt")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

    # Log to channel
    log_channel = bot.get_channel(LOG_CHANNEL_ID)
    if log_channel:
        await log_channel.send(embed=create_embed("📝 Backup Saved",
                                                  f"Server: **{guild.name}**\nGuild ID: `{guild.id}`\nBy: {interaction.user.mention}"))

# -------------------------
# Restore Function
# -------------------------
async def restore_backup(guild: discord.Guild, backup_id: str):
    path = os.path.join(BACKUP_FOLDER, f"{backup_id}.backup.txt")
    if not os.path.exists(path):
        return False

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Delete channels
    for channel in guild.channels:
        try: await channel.delete()
        except: pass

    # Delete roles
    for role in guild.roles:
        if not role.is_default():
            try: await role.delete()
            except: pass

    # Restore server settings
    settings = data["server_settings"]
    try:
        await guild.edit(name=settings["name"])
        if settings.get("icon"):
            icon_path = os.path.join(ICON_FOLDER, f"{backup_id}.png")
            if os.path.exists(icon_path):
                with open(icon_path, "rb") as f:
                    await guild.edit(icon=f.read())
    except: pass

    # Restore roles
    role_map = {}
    for role_data in sorted(data["roles"], key=lambda r: r["position"]):
        new_role = await guild.create_role(
            name=role_data["name"],
            permissions=discord.Permissions(role_data["permissions"]),
            colour=discord.Colour(role_data["colour"]),
            hoist=role_data["hoist"],
            mentionable=role_data["mentionable"]
        )
        role_map[role_data["name"]] = new_role

    # Restore categories & channels
    for cat_data in data["categories"]:
        overwrites = deserialize_overwrites(cat_data["overwrites"], guild, role_map)
        category = await guild.create_category(cat_data["name"], overwrites=overwrites)
        for ch in cat_data["channels"]:
            ch_overwrites = deserialize_overwrites(ch["overwrites"], guild, role_map)
            if ch["type"] == "text":
                await category.create_text_channel(name=ch["name"], topic=ch.get("topic"),
                                                   nsfw=ch.get("nsfw", False), overwrites=ch_overwrites)
            elif ch["type"] == "voice":
                await category.create_voice_channel(name=ch["name"], bitrate=ch.get("bitrate", 64000),
                                                   user_limit=ch.get("user_limit", 0), overwrites=ch_overwrites)
    return True

# -------------------------
# Events & Commands
# -------------------------
@bot.event
async def on_ready():
    await bot.tree.sync()
    rotate_status.start()
    print(f"✅ Logged in as {bot.user}")

# Backup
@bot.tree.command(name="backup", description="Save a backup of the current server")
async def backup_cmd(interaction: discord.Interaction):
    await save_backup(interaction.guild, interaction)
    try:
        await interaction.user.send(embed=create_embed("✅ Backup Completed",
                                                       f"Backup of server **{interaction.guild.name}** completed!\nUse `/restore {interaction.guild.id}` to restore this backup."))
    except: pass

# Restore with Confirmation
@bot.tree.command(name="restore", description="Restore server from a backup by ID")
@app_commands.describe(backup_id="The backup ID (guild ID) to restore")
async def restore_cmd(interaction: discord.Interaction, backup_id: str):
    path = os.path.join(BACKUP_FOLDER, f"{backup_id}.backup.txt")
    if not os.path.exists(path):
        await interaction.response.send_message(embed=create_embed("❌ Error", f"Backup `{backup_id}` not found."), ephemeral=True)
        return

    view = View(timeout=60)
    confirm_btn = Button(label="Confirm Restore", style=discord.ButtonStyle.danger)
    cancel_btn = Button(label="Cancel", style=discord.ButtonStyle.secondary)

    async def confirm_callback(btn_inter: discord.Interaction):
        if btn_inter.user != interaction.user:
            await btn_inter.response.send_message("❌ Only the command author can confirm.", ephemeral=True)
            return
        await btn_inter.response.defer()
        success = await restore_backup(interaction.guild, backup_id)
        if success:
            try:
                await btn_inter.user.send(embed=create_embed("✅ Backup Restored",
                                                              f"Backup `{backup_id}` restored for **{interaction.guild.name}**."))
            except: pass
            await btn_inter.edit_original_response(embed=create_embed("✅ Backup Restored",
                                                                      f"Backup `{backup_id}` restored successfully!"), view=None)
        else:
            await btn_inter.edit_original_response(embed=create_embed("❌ Error", f"Backup `{backup_id}` not found."), view=None)
        view.stop()

    async def cancel_callback(btn_inter: discord.Interaction):
        if btn_inter.user != interaction.user:
            await btn_inter.response.send_message("❌ Only the command author can cancel.", ephemeral=True)
            return
        await btn_inter.edit_original_response(embed=create_embed("❌ Restore Cancelled", "Backup restore has been cancelled."), view=None)
        view.stop()

    confirm_btn.callback = confirm_callback
    cancel_btn.callback = cancel_callback
    view.add_item(confirm_btn)
    view.add_item(cancel_btn)

    await interaction.response.send_message(embed=create_embed("⚠️ Confirm Restore",
                                                               f"Are you sure you want to restore backup `{backup_id}`?\nThis will **delete all current channels and roles**!"),
                                            view=view, ephemeral=True)

# Owner-only Backups
backups_group = app_commands.Group(name="backups", description="Manage backups (owner only)")

@backups_group.command(name="list", description="List all backups (owner only)")
async def backups_list(interaction: discord.Interaction):
    if not await bot.is_owner(interaction.user):
        await interaction.response.send_message("❌ Not bot owner.", ephemeral=True)
        return
    files = [f for f in os.listdir(BACKUP_FOLDER) if f.endswith(".backup.txt")]
    if not files:
        await interaction.response.send_message(embed=create_embed("📂 No backups","No backups found."), ephemeral=True)
        return
    await interaction.response.send_message(embed=create_embed("📦 Available Backups", "\n".join(f"• `{f}`" for f in files)), ephemeral=True)

@backups_group.command(name="delete", description="Delete a backup (owner only)")
@app_commands.describe(backup_id="Guild ID of the backup to delete")
async def backups_delete(interaction: discord.Interaction, backup_id: str):
    if not await bot.is_owner(interaction.user):
        await interaction.response.send_message("❌ Not bot owner.", ephemeral=True)
        return
    path = os.path.join(BACKUP_FOLDER, f"{backup_id}.backup.txt")
    icon_path = os.path.join(ICON_FOLDER, f"{backup_id}.png")
    if not os.path.exists(path):
        await interaction.response.send_message(embed=create_embed("❌ Error", f"Backup `{backup_id}` not found."), ephemeral=True)
        return
    os.remove(path)
    if os.path.exists(icon_path): os.remove(icon_path)
    await interaction.response.send_message(embed=create_embed("🗑️ Backup Deleted", f"Backup `{backup_id}` deleted."), ephemeral=True)

bot.tree.add_command(backups_group)

# Utility commands
@bot.tree.command(name="help", description="Show help")
async def help_cmd(interaction: discord.Interaction):
    embed = create_embed("📖 Backup Bot Help",
                         "`/backup` → Save backup\n"
                         "`/restore <id>` → Restore backup\n"
                         "`/backups list` → List backups\n"
                         "`/backups delete` → Delete backup\n"
                         "`/invite` → Invite bot\n"
                         "`/ping` → Check latency\n"
                         "`/help` → Show this message")
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="invite", description="Get bot invite link")
async def invite_cmd(interaction: discord.Interaction):
    url = "https://discord.com/oauth2/authorize?client_id=1326148637423566878&permissions=8&scope=bot"
    await interaction.response.send_message(embed=create_embed("🤖 Invite Bot", f"[Click Here]({url})"), ephemeral=True)

@bot.tree.command(name="ping", description="Check bot latency")
async def ping_cmd(interaction: discord.Interaction):
    await interaction.response.send_message(embed=create_embed("🏓 Pong!", f"Latency: {round(bot.latency*1000)}ms"), ephemeral=True)

# -------------------------
# Run Bot
# -------------------------
bot.run("YOUR_BOT_TOKEN")
