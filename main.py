import os
import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import random
from datetime import datetime, timezone, timedelta
from database import Database
from keep_alive import keep_alive

# Start keep-alive server for Replit
keep_alive()

intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)
db = Database()

# Check for Discord token
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
if not DISCORD_TOKEN:
    print("ERROR: DISCORD_TOKEN environment variable not set!")
    print("Please set your Discord bot token in the Secrets tab.")
    exit(1)

# Global error handler to prevent crashes
@bot.event
async def on_error(event, *args, **kwargs):
    print(f"Bot error in {event}: {args}")
    # Don't crash the bot, just log the error

COLORS = {
    'red': 0xFF0066,
    'green': 0x00FF7F,
    'blue': 0x5865F2,
    'yellow': 0xFFD700,
    'purple': 0x800080,
    'pink': 0xFF69B4,
    'orange': 0xFFAA00
}

EMOJIS = {
    'wave': '👋',
    'trophy': '🏆',
    'party': '🎉',
    'chart': '📊',
    'arrow_up': '⬆️',
    'arrow_down': '⬇️',
    'gift': '🎁',
    'tada': '🎊',
    'ticket': '🎫',
    'check': '✅',
    'cross': '❌',
    'warning': '⚠️'
}

TICKET_LINK = "https://discord.com/channels/1369990699042213918/1384085106561515560"

# Available commands for permission management
AVAILABLE_COMMANDS = [
    'invites', 'claimcheck', 'addclaims', 'removeclaims', 'leaderboard', 'syncinvites',
    'promote', 'demote', 'setstafflog', 'testwelcome',
    'gcreate', 'glist', 'gend', 'greroll', 'ping',
    'setwelcome', 'setmodlogs'
]

async def check_command_permission(interaction: discord.Interaction, command_name: str) -> bool:
    """Check if user has permission to use a command based on role permissions"""
    # Server owner always has permission
    if interaction.user == interaction.guild.owner:
        return True

    # Get user's role IDs
    user_role_ids = [role.id for role in interaction.user.roles]

    # Check if any role has permission for this command
    has_permission = await db.check_role_permission(interaction.guild.id, user_role_ids, command_name)

    # If no specific permissions are set, fall back to default Discord permissions
    if not has_permission:
        command_permissions = await db.get_command_permissions(interaction.guild.id, command_name)
        if not command_permissions:  # No permissions set, use defaults
            return True

    return has_permission

# --- MODIFIED GIVEAWAY MODAL TO MATCH USER'S IMAGE FORMAT ---
class GiveawayModal(discord.ui.Modal, title='Create Giveaway'):
    def __init__(self):
        super().__init__()

    duration = discord.ui.TextInput(
        label='Duration',
        placeholder='Ex: 10 minutes',
        max_length=20,
        required=True
    )

    winners = discord.ui.TextInput(
        label='Number Of Winners',
        placeholder='1',
        max_length=2,
        required=True
    )

    prize = discord.ui.TextInput(
        label='Prize',
        placeholder='What are you giving away?',
        max_length=100,
        required=True
    )

    description = discord.ui.TextInput(
        label='Description',
        placeholder='Optional description for the giveaway',
        max_length=500,
        required=False,
        style=discord.TextStyle.paragraph
    )

    async def on_submit(self, interaction: discord.Interaction):
        try:
            # Parse duration - support various formats
            duration_str = self.duration.value.lower().strip()
            end_time = None

            # Try to parse different duration formats
            if 'hour' in duration_str or duration_str.endswith('h'):
                # Extract number from string like "2 hours" or "2h"
                import re
                match = re.search(r'(\d+)', duration_str)
                if match:
                    hours = int(match.group(1))
                    end_time = datetime.now(timezone.utc) + timedelta(hours=hours)
            elif 'minute' in duration_str or duration_str.endswith('m'):
                # Extract number from string like "30 minutes" or "30m"
                import re
                match = re.search(r'(\d+)', duration_str)
                if match:
                    minutes = int(match.group(1))
                    end_time = datetime.now(timezone.utc) + timedelta(minutes=minutes)
            elif 'day' in duration_str or duration_str.endswith('d'):
                # Extract number from string like "2 days" or "2d"
                import re
                match = re.search(r'(\d+)', duration_str)
                if match:
                    days = int(match.group(1))
                    end_time = datetime.now(timezone.utc) + timedelta(days=days)
            else:
                # Try direct numeric parsing with default to minutes
                try:
                    minutes = int(duration_str)
                    end_time = datetime.now(timezone.utc) + timedelta(minutes=minutes)
                except:
                    pass

            if not end_time:
                await interaction.response.send_message("Invalid duration format! Use formats like: 10 minutes, 2 hours, 1 day, 30m, 2h, 1d", ephemeral=True)
                return

            # Parse number of winners
            try:
                num_winners = int(self.winners.value)
                if num_winners < 1:
                    await interaction.response.send_message("Number of winners must be at least 1!", ephemeral=True)
                    return
            except ValueError:
                await interaction.response.send_message("Invalid number of winners!", ephemeral=True)
                return

            # Create embed matching the exact format from user's image
            embed = discord.Embed(
                title=f"{self.prize.value}",
                color=0x36393F  # Dark gray color to match the image
            )

            # Calculate time remaining for display
            time_until = end_time - datetime.now(timezone.utc)
            if time_until.total_seconds() <= 0:
                time_str = "Ended"
            else:
                total_seconds = int(time_until.total_seconds())
                if time_until.days > 0:
                    time_str = f"{time_until.days} day{'s' if time_until.days != 1 else ''}"
                elif total_seconds >= 3600:
                    hours = total_seconds // 3600
                    time_str = f"{hours} hour{'s' if hours != 1 else ''}"
                else:
                    minutes = max(1, total_seconds // 60)
                    time_str = f"{minutes} minute{'s' if minutes != 1 else ''}"

            # Format fields to exactly match the image with live countdown
            embed.add_field(name="Hosted by:", value=interaction.user.mention, inline=False)
            embed.add_field(name="Entries:", value="0", inline=True)
            embed.add_field(name="Winners:", value=str(num_winners), inline=True)
            embed.add_field(name="Time:", value=f"<t:{int(end_time.timestamp())}:R>", inline=True)

            # Add description if provided
            if self.description.value and self.description.value.strip():
                embed.description = self.description.value.strip()

            # Create Enter Giveaway button view
            view = EnterGiveawayView()

            # Create the giveaway message with embed and button
            await interaction.response.send_message(embed=embed, view=view)

            # Get the message to store in database
            message = await interaction.original_response()

            # Store in database
            await db.create_giveaway(
                guild_id=interaction.guild.id,
                host_id=interaction.user.id,
                prize=self.prize.value,
                message_id=message.id,
                channel_id=interaction.channel.id,
                winners=num_winners,
                end_time=end_time.isoformat()
            )

            # Ping the host with notification
            await interaction.followup.send(f"{interaction.user.mention} Your giveaway has been successfully created!", ephemeral=True)

        except Exception as e:
            print(f"Giveaway creation error: {e}")
            try:
                await interaction.response.send_message("An error occurred while creating the giveaway!", ephemeral=True)
            except:
                await interaction.followup.send("An error occurred while creating the giveaway!", ephemeral=True)

# --- Enter Giveaway Button View ---
class EnterGiveawayView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label='🎊 Enter Giveaway', style=discord.ButtonStyle.primary, custom_id='enter_giveaway')
    async def enter_giveaway(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            # Get giveaway from database
            giveaway = await db.get_giveaway_by_message(interaction.message.id)
            if not giveaway:
                await interaction.response.send_message("This giveaway is no longer valid.", ephemeral=True)
                return

            # Check if giveaway is still active
            if giveaway['status'] == 'ended':
                embed = discord.Embed(
                    description=f"{EMOJIS['warning']} This giveaway has already ended.",
                    color=0x2F3136
                )
                embed.set_footer(text="Only you can see this • Dismiss message")
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            # Check if user already entered
            is_entered = await db.check_giveaway_entry(giveaway['id'], interaction.user.id)

            if is_entered:
                # User already entered - send ephemeral message with Leave Giveaway button
                view = LeaveGiveawayView(giveaway['id'], interaction.user.id)

                embed = discord.Embed(
                    description="You have already entered this giveaway!",
                    color=0x2F3136
                )
                embed.set_footer(text="Only you can see this • Dismiss message")

                await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            else:
                # Enter user in giveaway
                await db.enter_giveaway(giveaway['id'], interaction.user.id)

                # Update entries count in the embed
                try:
                    # Get updated entries count
                    entries_count = await db.get_giveaway_entries_count(giveaway['id'])

                    # Update the embed
                    embed = interaction.message.embeds[0]
                    for i, field in enumerate(embed.fields):
                        if field.name == "Entries:":
                            embed.set_field_at(i, name="Entries:", value=str(entries_count), inline=True)
                            break

                    await interaction.message.edit(embed=embed, view=self)

                    # Send confirmation
                    await interaction.response.send_message("You have successfully entered the giveaway!", ephemeral=True)

                except Exception as e:
                    print(f"Error updating giveaway entries count: {e}")
                    await interaction.response.send_message("You have entered the giveaway!", ephemeral=True)

        except Exception as e:
            print(f"Error in enter_giveaway button: {e}")
            await interaction.response.send_message("An error occurred while entering the giveaway.", ephemeral=True)

# --- Leave Giveaway Button View ---
class LeaveGiveawayView(discord.ui.View):
    def __init__(self, giveaway_id: int, user_id: int):
        super().__init__(timeout=None)
        self.giveaway_id = giveaway_id
        self.user_id = user_id
        self.add_item(LeaveGiveawayButton(giveaway_id, user_id))

class LeaveGiveawayButton(discord.ui.Button):
    def __init__(self, giveaway_id: int, user_id: int):
        super().__init__(label="Leave Giveaway", style=discord.ButtonStyle.danger, custom_id=f"leave_giveaway_{giveaway_id}_{user_id}")
        self.giveaway_id = giveaway_id
        self.user_id = user_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("You can only leave a giveaway you entered!", ephemeral=True)
            return

        try:
            # Remove user from giveaway entries
            removed = await db.remove_giveaway_entry(self.giveaway_id, self.user_id)

            if removed:
                # Get giveaway info to update the embed
                giveaway = await db.get_giveaway(self.giveaway_id)
                if giveaway:
                    try:
                        # Get the guild, channel, and message
                        guild = bot.get_guild(giveaway['guild_id'])
                        if guild:
                            channel = guild.get_channel(giveaway['channel_id'])
                            if channel:
                                message = await channel.fetch_message(giveaway['message_id'])
                                if message:
                                    # Update entries count
                                    entries_count = await db.get_giveaway_entries_count(self.giveaway_id)

                                    # Update the embed
                                    embed = message.embeds[0]
                                    for i, field in enumerate(embed.fields):
                                        if field.name == "Entries:":
                                            embed.set_field_at(i, name="Entries:", value=str(entries_count), inline=True)
                                            break

                                    await message.edit(embed=embed)
                    except Exception as e:
                        print(f"Error updating giveaway embed after leave: {e}")

                await interaction.response.send_message("You have successfully left the giveaway!", ephemeral=True)
            else:
                await interaction.response.send_message("You are not entered in this giveaway.", ephemeral=True)

        except Exception as e:
            print(f"Error handling leave giveaway button: {e}")
            await interaction.response.send_message("An error occurred while trying to leave the giveaway.", ephemeral=True)

class InviteBot(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = db
        self.invite_cache = {}  # guild_id -> {code: uses}
        self.check_giveaways.start()

    def cog_unload(self):
        self.check_giveaways.cancel()

    async def cache_invites(self, guild):
        try:
            invites = await guild.invites()
            self.invite_cache[guild.id] = {i.code: i.uses for i in invites}
            for inv in invites:
                inviter_id = inv.inviter.id if inv.inviter else None
                await self.db.upsert_invite_code(inv.code, guild.id, inviter_id, inv.uses, inv.max_uses)
        except discord.Forbidden:
            print(f"No permission to view invites in {guild.name}")

    @commands.Cog.listener()
    async def on_ready(self):
        print(f"Bot ready: {self.bot.user} (ID: {self.bot.user.id})")
        await self.db.create_tables()
        # Cache invites for all guilds and upsert codes
        for g in self.bot.guilds:
            await self.cache_invites(g)
        # sync commands
        try:
            await self.bot.tree.sync()
            print("Slash commands synced")
        except Exception as e:
            print("Failed to sync:", e)

    @commands.Cog.listener()
    async def on_disconnect(self):
        print("Bot disconnected, will attempt to reconnect...")

    @commands.Cog.listener()
    async def on_resumed(self):
        print("Bot connection resumed")

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        await self.cache_invites(guild)

    @commands.Cog.listener()
    async def on_invite_create(self, invite):
        self.invite_cache.setdefault(invite.guild.id, {})[invite.code] = invite.uses
        await self.db.upsert_invite_code(invite.code, invite.guild.id, invite.inviter.id if invite.inviter else None, invite.uses, invite.max_uses)

    @commands.Cog.listener()
    async def on_invite_delete(self, invite):
        self.invite_cache.setdefault(invite.guild.id, {}).pop(invite.code, None)
        # we keep DB record for historical reasons

    @commands.Cog.listener()
    async def on_member_join(self, member):
        guild = member.guild
        try:
            current_invites = await guild.invites()
            current_map = {i.code: i.uses for i in current_invites}

            if guild.id not in self.invite_cache:
                await self.cache_invites(guild)

            used = None
            for inv in current_invites:
                old = self.invite_cache.get(guild.id, {}).get(inv.code, 0)
                if inv.uses > old:
                    used = inv
                    break

            # update cache and DB codes
            self.invite_cache[guild.id] = current_map
            for inv in current_invites:
                inviter_id = inv.inviter.id if inv.inviter else None
                await self.db.upsert_invite_code(inv.code, guild.id, inviter_id, inv.uses, inv.max_uses)

            if used and used.inviter:
                inviter = used.inviter

                # Enhanced fake detection logic
                account_age = datetime.now(timezone.utc) - member.created_at
                is_self = (inviter.id == member.id)  # Self-invite
                is_new = (account_age < timedelta(days=7))  # New account

                # Check if this user was previously invited and left (rejoining)
                was_previously_invited = await self.db.check_previous_invite_relationship(guild.id, inviter.id, member.id)

                if is_self or is_new:
                    # Mark as fake invite for self-invites or new accounts
                    await self.db.add_fake_invite(inviter.id, guild.id, member.id)
                elif was_previously_invited:
                    # This is a rejoiner - count as regular invite but the left count will balance it out
                    await self.db.add_invite(inviter.id, guild.id, member.id)
                else:
                    # Valid new invite
                    await self.db.add_invite(inviter.id, guild.id, member.id)

                # Send welcome message
                ch_id = await self.db.get_welcome_channel(guild.id)
                if ch_id:
                    ch = guild.get_channel(ch_id)
                    if ch:
                        account_age = datetime.now(timezone.utc) - member.created_at
                        account_age_days = account_age.days

                        # Build welcome message
                        description = f"Welcome to **{guild.name}**,\n{member.mention}!\nInvited by: {inviter.mention}"

                        # Add warning for new accounts (< 7 days)
                        if account_age_days < 7:
                            description += f"\n⚠️ Account is new (< {account_age_days} days old) — counted as a fake invite."

                        embed = discord.Embed(title=f"{EMOJIS['wave']} Welcome!", description=description, color=COLORS['red'])
                        embed.add_field(name="", value=f"Member #{guild.member_count}", inline=False)
                        embed.set_thumbnail(url=member.display_avatar.url)
                        await ch.send(embed=embed)
            else:
                # Unknown inviter - could be vanity URL or direct join
                ch_id = await self.db.get_welcome_channel(guild.id)
                if ch_id:
                    ch = guild.get_channel(ch_id)
                    if ch:
                        description = f"Welcome to **{guild.name}**,\n{member.mention}!"
                        embed = discord.Embed(title=f"{EMOJIS['wave']} Welcome!", description=description, color=COLORS['red'])
                        embed.add_field(name="", value=f"Member #{guild.member_count}", inline=False)
                        embed.set_thumbnail(url=member.display_avatar.url)
                        await ch.send(embed=embed)
        except Exception as e:
            print("on_member_join error:", e)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        """Log channel updates to mod logs"""
        try:
            mod_log_channel_id = await self.db.get_mod_log_channel(after.guild.id)
            if not mod_log_channel_id:
                return

            mod_channel = after.guild.get_channel(mod_log_channel_id)
            if not mod_channel:
                return

            changes = []

            # Check for name changes
            if before.name != after.name:
                changes.append(f"Name changed: #{before.name} -> #{after.name}")

            # Check for permission changes
            if before.overwrites != after.overwrites:
                # Find which role/user had permission changes
                before_perms = set(before.overwrites.keys())
                after_perms = set(after.overwrites.keys())

                # New overwrites
                for target in after_perms - before_perms:
                    if isinstance(target, discord.Role):
                        changes.append(f"Permissions changed for {target.mention}:")
                        perms = after.overwrites[target]
                        if perms.add_reactions:
                            changes.append("• Add Reactions")

                # Modified overwrites
                for target in before_perms & after_perms:
                    before_overwrite = before.overwrites[target]
                    after_overwrite = after.overwrites[target]
                    if before_overwrite != after_overwrite:
                        changes.append(f"Permissions changed for {target.mention}:")
                        # Check specific permission changes
                        if before_overwrite.add_reactions != after_overwrite.add_reactions:
                            if after_overwrite.add_reactions:
                                changes.append("• Add Reactions")

            if changes:
                description = f"# {after.mention} was changed:\n\n" + "\n".join(changes)
                description += f"\n\nID: {after.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}"

                embed = discord.Embed(
                    title="Channel Updated",
                    description=description,
                    color=0x00FF00,  # Green color like in image
                    timestamp=datetime.now(timezone.utc)
                )
                await mod_channel.send(embed=embed)

        except Exception as e:
            print("on_guild_channel_update error:", e)

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        """Log message deletions to mod logs"""
        try:
            if message.author.bot:
                return

            mod_log_channel_id = await self.db.get_mod_log_channel(message.guild.id)
            if not mod_log_channel_id:
                return

            mod_channel = message.guild.get_channel(mod_log_channel_id)
            if not mod_channel:
                return

            # Get message content (truncate if too long)
            content = message.content[:100] if message.content else "No content"
            if len(message.content) > 100:
                content += "..."

            description = f"Message sent by {message.author.mention} Deleted in {message.channel.mention}\n{content}\n\nAuthor: {message.author.id} | Message ID: {message.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}"

            embed = discord.Embed(
                title="",
                description=description,
                color=0xFF4500,  # Orange color like in image
                timestamp=datetime.now(timezone.utc)
            )
            embed.set_author(name=message.author.name, icon_url=message.author.display_avatar.url)
            await mod_channel.send(embed=embed)

        except Exception as e:
            print("on_message_delete error:", e)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        try:
            await self.db.handle_member_leave(member.guild.id, member.id)

            # Send mod log for member leave
            mod_log_channel_id = await self.db.get_mod_log_channel(member.guild.id)
            if mod_log_channel_id:
                mod_channel = member.guild.get_channel(mod_log_channel_id)
                if mod_channel:
                    embed = discord.Embed(
                        title="Member Left",
                        description=f"{member.mention} {member.name}\n\nID: {member.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}",
                        color=0xFF0000,  # Red color like in image
                        timestamp=datetime.now(timezone.utc)
                    )
                    embed.set_author(name=member.name, icon_url=member.display_avatar.url)
                    await mod_channel.send(embed=embed)
        except Exception as e:
            print("on_member_remove error:", e)

    # -------------------- /invites command (ORIGINAL FORMATTING) --------------------
    @app_commands.command(name="invites", description="Check invite stats for yourself or another user")
    async def invites(self, interaction: discord.Interaction, user: discord.Member = None):
        # Check command permission
        if not await check_command_permission(interaction, 'invites'):
            await interaction.response.send_message("You don't have permission to use this command!", ephemeral=True)
            return

        target = user or interaction.user
        stats = await self.db.get_user_invites(target.id, interaction.guild.id)

        # Original format matching your screenshots
        joined = stats['total']
        left = stats['left']
        fake = stats['fake']
        net = stats['net']

        embed = discord.Embed(
            title=f"Invite Stats for {target.display_name}",
            color=0xFF0000  # Red color to match your screenshot
        )

        # Format exactly like your screenshot
        description = f"**Joined:** {joined}\n"
        description += f"**Left:** {left}\n"
        description += f"**Fake Invites (accounts < 7 days):** {fake}\n"
        description += f"**Net Invites:** {net}"

        embed.description = description
        embed.set_thumbnail(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="claimcheck", description="Check your claim balance")
    async def claimcheck(self, interaction: discord.Interaction):
        stats = await self.db.get_user_invites(interaction.user.id, interaction.guild.id)
        claimed = stats['claimed']

        embed = discord.Embed(
            title=f"📊 Claim Check",
            description=f"{interaction.user.mention} has claimed {claimed} invites.",
            color=0x5865F2  # Discord blue to match original
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="addclaims", description="Add claims to a user")
    @app_commands.describe(user="The user to add claims to", amount="Number of claims to add")
    async def add_claims(self, interaction: discord.Interaction, user: discord.Member, amount: int):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission to use this command!", ephemeral=True)
            return

        if amount <= 0:
            await interaction.response.send_message("Amount must be positive!", ephemeral=True)
            return

        await self.db.add_claims(user.id, interaction.guild.id, amount)

        embed = discord.Embed(
            title=f"{EMOJIS['check']} Claims Added",
            description=f"Added **{amount}** claims to {user.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="removeclaims", description="Remove claims from a user")
    @app_commands.describe(user="The user to remove claims from", amount="Number of claims to remove")
    async def remove_claims(self, interaction: discord.Interaction, user: discord.Member, amount: int):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission to use this command!", ephemeral=True)
            return

        if amount <= 0:
            await interaction.response.send_message("Amount must be positive!", ephemeral=True)
            return

        await self.db.remove_claims(user.id, interaction.guild.id, amount)

        embed = discord.Embed(
            title=f"{EMOJIS['cross']} Claims Removed",
            description=f"Removed **{amount}** claims from {user.mention}",
            color=COLORS['red']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="leaderboard", description="Show the invite leaderboard")
    async def leaderboard(self, interaction: discord.Interaction):
        lb = await self.db.get_invite_leaderboard(interaction.guild.id, 10)

        if not lb:
            await interaction.response.send_message("No invite data found!", ephemeral=True)
            return

        description = ""
        for i, entry in enumerate(lb):
            try:
                # Always use mention format to ping users like in your screenshot
                user_mention = f"<@{entry['user_id']}>"

                net = entry['net']
                total = entry['total']
                left = entry['left']

                # Original format matching your screenshot with user pings
                position = i + 1
                description += f"**{position}.** {user_mention} → **{net}** (joined: {total}, left: {left})\n"
            except Exception as e:
                print(f"Error in leaderboard: {e}")

        embed = discord.Embed(
            title=f"🏆 Invite Leaderboard",
            description=description,
            color=0xFFD700  # Gold color for leaderboard
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="syncinvites", description="Sync historical invite data from Discord")
    async def sync_invites(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission to use this command!", ephemeral=True)
            return

        await interaction.response.defer()

        try:
            guild = interaction.guild
            invites = await guild.invites()

            # Build invite data dict
            invite_data = {}
            for inv in invites:
                if inv.inviter and inv.uses > 0:  # Only sync invites with actual uses
                    invite_data[inv.code] = {
                        'inviter_id': inv.inviter.id,
                        'uses': inv.uses,
                        'max_uses': inv.max_uses or 0
                    }

            # Sync to database
            synced_count = await self.db.sync_historical_invites(guild.id, invite_data)

            embed = discord.Embed(
                title=f"{EMOJIS['check']} Historical Invites Synced",
                description=f"Successfully synced **{synced_count}** invite records with realistic tracking data.\n\nAll historical invite uses have been added to user totals with appropriate left member estimates.",
                color=COLORS['green']
            )
            await interaction.followup.send(embed=embed)

        except Exception as e:
            print(f"Sync invites error: {e}")
            await interaction.followup.send("An error occurred while syncing invites.", ephemeral=True)

    # -------------------- Staff commands --------------------
    @app_commands.command(name="promote", description="Promote a user to a role")
    @app_commands.describe(user="User to promote", role="Role to give them")
    async def promote(self, interaction: discord.Interaction, user: discord.Member, role: discord.Role):
        # Check command permission
        if not await check_command_permission(interaction, 'promote'):
            await interaction.response.send_message("You don't have permission to use this command!", ephemeral=True)
            return

        # Check if bot can manage the role
        if role >= interaction.guild.me.top_role:
            await interaction.response.send_message("I cannot manage that role (it's higher than my highest role)!", ephemeral=True)
            return

        # Check if user can manage the role
        if role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message("You cannot assign a role higher than your highest role!", ephemeral=True)
            return

        if role in user.roles:
            await interaction.response.send_message(f"{user.mention} already has the {role.mention} role!", ephemeral=True)
            return

        try:
            # Add the role first
            await user.add_roles(role)

            # Send embed confirmation message matching user's image
            confirm_embed = discord.Embed(
                title="⬆️ User Promoted",
                description=f"{user.mention} has been promoted to {role.mention}",
                color=0x36393F  # Dark gray to match image
            )
            await interaction.response.send_message(embed=confirm_embed)

            # Log to staff channel if configured
            staff_log_id = await self.db.get_staff_log_channel(interaction.guild.id)
            if staff_log_id:
                staff_channel = interaction.guild.get_channel(staff_log_id)
                if staff_channel:
                    description = f"<@{user.id}> Has Been **PROMOTED** to {role.mention}\n\nPromoted By: <@{interaction.user.id}>"

                    log_embed = discord.Embed(
                        title="⬆️ Staff Promotion ⬆️",
                        description=description,
                        color=0x00FF00,  # Green
                        timestamp=datetime.now(timezone.utc)
                    )

                    log_embed.set_thumbnail(url=user.display_avatar.url)
                    current_time = datetime.now().strftime("%-m/%-d/%y, %-I:%M %p")
                    log_embed.set_footer(
                        text=f"Updated by {interaction.user.display_name} • {current_time}",
                        icon_url=interaction.user.display_avatar.url
                    )
                    await staff_channel.send(embed=log_embed)

        except Exception as e:
            print(f"Error in promote command: {e}")
            await interaction.response.send_message("An error occurred while promoting the user!", ephemeral=True)

    @app_commands.command(name="demote", description="Remove a role from a user")
    @app_commands.describe(user="User to demote", role="Role to remove from them")
    async def demote(self, interaction: discord.Interaction, user: discord.Member, role: discord.Role):
        # Check command permission
        if not await check_command_permission(interaction, 'demote'):
            await interaction.response.send_message("You don't have permission to use this command!", ephemeral=True)
            return

        # Check if bot can manage the role
        if role >= interaction.guild.me.top_role:
            await interaction.response.send_message("I cannot manage that role (it's higher than my highest role)!", ephemeral=True)
            return

        # Check if user can manage the role
        if role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message("You cannot remove a role higher than your highest role!", ephemeral=True)
            return

        if role not in user.roles:
            await interaction.response.send_message(f"{user.mention} doesn't have the {role.mention} role!", ephemeral=True)
            return

        try:
            # Remove the role first
            await user.remove_roles(role)

            # Send embed confirmation message matching user's image
            confirm_embed = discord.Embed(
                title="⬇️ User Demoted",
                description=f"{user.mention} has been demoted from {role.mention}",
                color=0x36393F  # Dark gray to match image
            )
            await interaction.response.send_message(embed=confirm_embed)

            # Log to staff channel if configured
            staff_log_id = await self.db.get_staff_log_channel(interaction.guild.id)
            if staff_log_id:
                staff_channel = interaction.guild.get_channel(staff_log_id)
                if staff_channel:
                    description = f"<@{user.id}> Has Been **DEMOTED** from {role.mention}\n\nDemoted By: <@{interaction.user.id}>"

                    log_embed = discord.Embed(
                        title="⬇️ Staff Demotion ⬇️",
                        description=description,
                        color=0xFF0000,  # Red
                        timestamp=datetime.now(timezone.utc)
                    )

                    log_embed.set_thumbnail(url=user.display_avatar.url)
                    current_time = datetime.now().strftime("%-m/%-d/%y, %-I:%M %p")
                    log_embed.set_footer(
                        text=f"Updated by {interaction.user.display_name} • {current_time}",
                        icon_url=interaction.user.display_avatar.url
                    )
                    await staff_channel.send(embed=log_embed)

        except Exception as e:
            print(f"Error in demote command: {e}")
            await interaction.response.send_message("An error occurred while demoting the user!", ephemeral=True)

    @app_commands.command(name="setstafflog", description="Set the staff log channel")
    @app_commands.describe(channel="Channel for staff action logs")
    async def set_staff_log(self, interaction: discord.Interaction, channel: discord.TextChannel):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission!", ephemeral=True)
            return

        await self.db.set_staff_log_channel(interaction.guild.id, channel.id)

        embed = discord.Embed(
            title=f"{EMOJIS['check']} Staff Log Channel Set",
            description=f"Staff actions will now be logged to {channel.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="testwelcome", description="Test the welcome message system")
    async def test_welcome(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission to use this command!", ephemeral=True)
            return

        # Get welcome channel
        ch_id = await self.db.get_welcome_channel(interaction.guild.id)
        if not ch_id:
            await interaction.response.send_message("No welcome channel set! Use `/setwelcome` first.", ephemeral=True)
            return

        ch = interaction.guild.get_channel(ch_id)
        if not ch:
            await interaction.response.send_message("Welcome channel not found!", ephemeral=True)
            return

        # Send test welcome message
        member = interaction.user
        description = f"Welcome to **{interaction.guild.name}**,\n{member.mention}!\nInvited by: Test Command"

        embed = discord.Embed(title=f"{EMOJIS['wave']} Welcome!", description=description, color=COLORS['red'])
        embed.add_field(name="", value=f"Member #{interaction.guild.member_count}", inline=False)
        embed.set_thumbnail(url=member.display_avatar.url)
        await ch.send(embed=embed)

        await interaction.response.send_message(f"Test welcome message sent to {ch.mention}!", ephemeral=True)

    # -------------------- Giveaway commands (PRESERVE ORIGINAL EXCEPT FOR UI STYLING) --------------------
    @app_commands.command(name="gcreate", description="Create a giveaway")
    async def giveaway_create(self, interaction: discord.Interaction):
        # Check command permission
        if not await check_command_permission(interaction, 'gcreate'):
            await interaction.response.send_message("You don't have permission to use this command!", ephemeral=True)
            return

        modal = GiveawayModal()
        await interaction.response.send_modal(modal)

    @app_commands.command(name="glist", description="List active giveaways")
    async def giveaway_list(self, interaction: discord.Interaction):
        giveaways = await self.db.get_active_giveaways(interaction.guild.id)

        if not giveaways:
            await interaction.response.send_message("No active giveaways!", ephemeral=True)
            return

        description = ""
        for g in giveaways[:10]:  # Limit to 10
            prize = g['prize'][:30] + "..." if len(g['prize']) > 30 else g['prize']
            description += f"**{prize}** (ID: {g['id']})\n"

        embed = discord.Embed(
            title=f"{EMOJIS['gift']} Active Giveaways",
            description=description,
            color=COLORS['purple']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="gend", description="End a giveaway early")
    @app_commands.describe(giveaway_id="The giveaway ID to end")
    async def giveaway_end(self, interaction: discord.Interaction, giveaway_id: int):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("You need Manage Messages permission!", ephemeral=True)
            return

        giveaway = await self.db.get_giveaway(giveaway_id)
        if not giveaway or giveaway['guild_id'] != interaction.guild.id:
            await interaction.response.send_message("Giveaway not found!", ephemeral=True)
            return

        if giveaway['status'] == 'ended':
            await interaction.response.send_message("This giveaway has already ended!", ephemeral=True)
            return

        await self.end_giveaway(giveaway)
        await interaction.response.send_message(f"Giveaway **{giveaway['prize']}** has been ended!", ephemeral=True)

    @app_commands.command(name="greroll", description="Reroll a giveaway")
    @app_commands.describe(giveaway_id="The giveaway ID to reroll")
    async def giveaway_reroll(self, interaction: discord.Interaction, giveaway_id: int):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("You need Manage Messages permission!", ephemeral=True)
            return

        giveaway = await self.db.get_giveaway(giveaway_id)
        if not giveaway or giveaway['guild_id'] != interaction.guild.id:
            await interaction.response.send_message("Giveaway not found!", ephemeral=True)
            return

        if giveaway['status'] != 'ended':
            await interaction.response.send_message("This giveaway hasn't ended yet!", ephemeral=True)
            return

        # Get all entries
        entries = await self.db.get_giveaway_entries(giveaway_id)
        if not entries:
            await interaction.response.send_message("No entries found for this giveaway!", ephemeral=True)
            return

        # Pick new winners
        winners = random.sample(entries, min(giveaway['winners'], len(entries)))

        # Get channel and send reroll message
        try:
            channel = self.bot.get_channel(giveaway['channel_id'])
            if channel:
                winner_mentions = [f"<@{w['user_id']}>" for w in winners]

                embed = discord.Embed(
                    title=f"{EMOJIS['tada']} Giveaway Rerolled!",
                    description=f"**Prize:** {giveaway['prize']}\n**New Winner{'s' if len(winners) > 1 else ''}:** {', '.join(winner_mentions)}",
                    color=COLORS['green']
                )
                await channel.send(embed=embed)

                # Send congratulations
                for winner in winners:
                    try:
                        user = self.bot.get_user(winner['user_id'])
                        if user:
                            congrats_embed = discord.Embed(
                                title=f"{EMOJIS['party']} Congratulations!",
                                description=f"You won the reroll for **{giveaway['prize']}**!",
                                color=COLORS['green']
                            )
                            await user.send(embed=congrats_embed)
                    except:
                        pass

                await interaction.response.send_message("Giveaway rerolled!", ephemeral=True)
            else:
                await interaction.response.send_message("Could not find the giveaway channel!", ephemeral=True)
        except Exception as e:
            print(f"Reroll error: {e}")
            await interaction.response.send_message("An error occurred during reroll!", ephemeral=True)

    @app_commands.command(name="ping", description="Ping a role for giveaway notifications")
    @app_commands.describe(role="The role to ping", user="User who hosted the giveaway")
    async def ping_command(self, interaction: discord.Interaction, role: discord.Role, user: discord.Member = None):
        """Ping command with exact format from image"""
        if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You don't have permission to use ping commands!", ephemeral=True)
            return

        host = user or interaction.user
        message = f"{role.mention} Make sure to join! W {host.mention} for hosting a giveaway! 🎉"

        await interaction.response.send_message(message)

    # -------------------- Admin commands --------------------
    @app_commands.command(name="setwelcome", description="Set the welcome channel")
    @app_commands.describe(channel="Channel for welcome messages")
    async def set_welcome(self, interaction: discord.Interaction, channel: discord.TextChannel):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission!", ephemeral=True)
            return

        await self.db.set_welcome_channel(interaction.guild.id, channel.id)

        embed = discord.Embed(
            title=f"{EMOJIS['wave']} Welcome Channel Set",
            description=f"Welcome messages will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="setmodlogs", description="Set the mod log channel")
    @app_commands.describe(channel="Channel for moderation logs")
    async def set_mod_logs(self, interaction: discord.Interaction, channel: discord.TextChannel):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission!", ephemeral=True)
            return

        await self.db.set_mod_log_channel(interaction.guild.id, channel.id)

        embed = discord.Embed(
            title=f"{EMOJIS['check']} Mod Log Channel Set",
            description=f"Moderation logs will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    # -------------------- Permission Management Commands --------------------
    @app_commands.command(name="addcmdperm", description="Allow a role to use a specific command")
    @app_commands.describe(role="Role to grant permission", command="Command name to grant access to")
    @app_commands.choices(command=[
        app_commands.Choice(name=cmd, value=cmd) for cmd in AVAILABLE_COMMANDS
    ])
    async def add_command_permission(self, interaction: discord.Interaction, role: discord.Role, command: str):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission!", ephemeral=True)
            return

        success = await self.db.add_role_permission(interaction.guild.id, role.id, command)

        if success:
            embed = discord.Embed(
                title=f"{EMOJIS['check']} Permission Added",
                description=f"{role.mention} can now use `/{command}`",
                color=COLORS['green']
            )
        else:
            embed = discord.Embed(
                title=f"{EMOJIS['warning']} Permission Exists",
                description=f"{role.mention} already has permission to use `/{command}`",
                color=COLORS['yellow']
            )

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="removecmdperm", description="Remove a role's permission to use a specific command")
    @app_commands.describe(role="Role to remove permission from", command="Command name to remove access from")
    @app_commands.choices(command=[
        app_commands.Choice(name=cmd, value=cmd) for cmd in AVAILABLE_COMMANDS
    ])
    async def remove_command_permission(self, interaction: discord.Interaction, role: discord.Role, command: str):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission!", ephemeral=True)
            return

        removed = await self.db.remove_role_permission(interaction.guild.id, role.id, command)

        if removed:
            embed = discord.Embed(
                title=f"{EMOJIS['check']} Permission Removed",
                description=f"{role.mention} can no longer use `/{command}`",
                color=COLORS['red']
            )
        else:
            embed = discord.Embed(
                title=f"{EMOJIS['warning']} No Permission Found",
                description=f"{role.mention} didn't have permission to use `/{command}`",
                color=COLORS['yellow']
            )

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="listcmdperms", description="List all command permissions")
    async def list_command_permissions(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission!", ephemeral=True)
            return

        permissions = await self.db.get_all_command_permissions(interaction.guild.id)

        if not permissions:
            await interaction.response.send_message("No command permissions have been set!", ephemeral=True)
            return

        # Group permissions by command
        cmd_perms = {}
        for perm in permissions:
            command = perm['command']
            role_id = perm['role_id']
            if command not in cmd_perms:
                cmd_perms[command] = []
            cmd_perms[command].append(f"<@&{role_id}>")

        description = ""
        for cmd, roles in cmd_perms.items():
            description += f"**/{cmd}**: {', '.join(roles)}\n"

        embed = discord.Embed(
            title=f"{EMOJIS['chart']} Command Permissions",
            description=description,
            color=COLORS['blue']
        )

        await interaction.response.send_message(embed=embed)

    # -------------------- Background tasks --------------------
    @tasks.loop(minutes=1)
    async def check_giveaways(self):
        """Check for expired giveaways and end them"""
        try:
            expired = await self.db.get_expired_giveaways()
            for giveaway in expired:
                await self.end_giveaway(giveaway)
        except Exception as e:
            print(f"Error in check_giveaways task: {e}")

    async def end_giveaway(self, giveaway):
        """End a giveaway and pick winners"""
        try:
            # Mark as ended
            await self.db.update_giveaway_status(giveaway['id'], 'ended')

            # Get entries
            entries = await self.db.get_giveaway_entries(giveaway['id'])

            # Get channel
            channel = self.bot.get_channel(giveaway['channel_id'])
            if not channel:
                return

            # Get original message
            try:
                message = await channel.fetch_message(giveaway['message_id'])
            except:
                message = None

            if len(entries) == 0:
                # No entries
                embed = discord.Embed(
                    title=f"{EMOJIS['cross']} Giveaway Ended",
                    description=f"**Prize:** {giveaway['prize']}\n**Winner:** No valid entries",
                    color=COLORS['red']
                )
                await channel.send(embed=embed)

                # Update original message if exists
                if message:
                    try:
                        original_embed = message.embeds[0]
                        for i, field in enumerate(original_embed.fields):
                            if field.name == "Time:":
                                original_embed.set_field_at(i, name="Time:", value="Ended", inline=True)
                                break
                        await message.edit(embed=original_embed, view=None)
                    except:
                        pass
                return

            # Pick winners
            num_winners = min(giveaway['winners'], len(entries))
            winners = random.sample(entries, num_winners)

            # First ping all winners before the embed (like in your image)
            winner_mentions = [f"<@{w['user_id']}>" for w in winners]
            winner_pings = " ".join(winner_mentions)

            # Send winner pings first
            await channel.send(f"🎉 {winner_pings}")

            # Create exact result format matching your screenshot
            description = f"🎉 **Congratulations!**\n\n"
            description += f"**Prize:** {giveaway['prize']}\n"
            description += f"**Winner(s):** {', '.join(winner_mentions)}\n"
            description += f"**Hosted by:** <@{giveaway['host_id']}>\n\n"
            description += "─────────────────────────\n\n"
            description += "• Open a ticket in <#1384085106561515560>\n"
            description += "• Please take a screenshot of this message and send it in your claim ticket!"

            embed = discord.Embed(
                title="",
                description=description,
                color=0xFF0000  # Red color to match your screenshot
            )
            await channel.send(embed=embed)

            # NO DMs - user specifically requested no DMs

            # Update original message if exists
            if message:
                try:
                    original_embed = message.embeds[0]
                    for i, field in enumerate(original_embed.fields):
                        if field.name == "Time:":
                            original_embed.set_field_at(i, name="Time:", value="Ended", inline=True)
                            break
                    await message.edit(embed=original_embed, view=None)
                except Exception as e:
                    print(f"Could not update original giveaway message: {e}")

        except Exception as e:
            print(f"Error ending giveaway {giveaway['id']}: {e}")

# Add the cog and run the bot
async def main():
    await bot.add_cog(InviteBot(bot))
    await bot.start(DISCORD_TOKEN)

if __name__ == "__main__":
    asyncio.run(main())