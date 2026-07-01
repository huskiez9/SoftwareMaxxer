import os
import asyncio
import discord
from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv

load_dotenv("important.env")

from apibot import (
    explain_course,
    save_review,
    ask_question,
    timetable_advice,
    add_course,
    edit_course,
    remove_course,
    list_courses,
    get_leaderboard
)


# Your Discord token
TOKEN = os.getenv("DISCORD_TOKEN") 

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


# -------------------------
# SESSION TRACKING
# -------------------------
# Maps a (user_id, channel_id) key to the asyncio.Task currently
# waiting on input from that user in that channel. This lets us:
#   - refuse to start a second flow while one is already active
#   - let /stop actually cancel the flow that's waiting, instead of
#     just setting a flag that only some flows happened to check
active_sessions: dict[tuple[int, int], asyncio.Task] = {}

def session_key(user_id: int, channel_id: int):
    return (user_id, channel_id)

async def start_session(user_id: int, channel_id: int, coro):
    """
    Runs `coro` as a tracked task for this user/channel.
    Refuses to start if a session is already active for them.
    """
    key = session_key(user_id, channel_id)

    if key in active_sessions:
        return False

    task = asyncio.create_task(coro)
    active_sessions[key] = task

    try:
        await task
    except asyncio.CancelledError:
        pass
    finally:
        # Only remove if it's still our own task (avoids removing a
        # newer session that may have been registered under the same key)
        if active_sessions.get(key) is task:
            del active_sessions[key]

    return True

def stop_session(user_id: int, channel_id: int) -> bool:
    key = session_key(user_id, channel_id)
    task = active_sessions.get(key)

    if task is None:
        return False

    task.cancel()
    return True


# How long (seconds) will wait for the next message before timing out
INPUT_TIMEOUT = 120

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} slash commands.")
    except Exception as e:
        print(e)

    await bot.change_presence(
        activity=discord.CustomActivity(
            name="Version 1.0 | /info",
            emoji="🚀"
        )
    )

    print(f"Logged in as {bot.user}")
    print("SoftwareMaxxer is online!")

# -------------------------
# SLASH COMMANDS
# -------------------------

@bot.tree.command(
    name="ping",
    description="Check if SoftwareMaxxer is online."
)
async def ping(interaction: discord.Interaction):

    await interaction.response.send_message("🏓 Pong!")

@bot.tree.command(
    name="stop",
    description="Cancel your current SoftwareMaxxer interaction."
)
async def stop(interaction: discord.Interaction):

    cancelled = stop_session(interaction.user.id, interaction.channel.id)

    if cancelled:
        await interaction.response.send_message(
            "🛑 Your current interaction has been cancelled."
        )
    else:
        await interaction.response.send_message(
            "ℹ️ You don't have an active interaction to cancel."
        )

@bot.tree.command(
    name="course",
    description="Get information about a UQ course."
)
@app_commands.describe(
    code="Course code (e.g. CSSE1001)"
)
async def course(interaction: discord.Interaction, code: str):

    await interaction.response.defer()

    code = code.upper()

    try:
        answer = explain_course(code)

        await interaction.followup.send(answer)

        await interaction.followup.send(
            f"⭐ If you've taken **{code}**, consider leaving a review!\n"
            f"Use **/review** and enter **{code}** to help future students."
        )

    except Exception as e:
        await interaction.followup.send(f"❌ Error: {e}")

@bot.tree.command(
    name="review",
    description="Leave a review for a course."
)
@app_commands.describe(
    code="Course code (e.g. CSSE1001)"
)
async def review(interaction: discord.Interaction, code: str):

    user_id = interaction.user.id
    channel_id = interaction.channel.id

    if session_key(user_id, channel_id) in active_sessions:
        await interaction.response.send_message(
            "⚠️ You already have an active interaction. "
            "Finish it or use **/stop** first."
        )
        return

    await interaction.response.send_message(
        f"⭐ Leaving a review for **{code.upper()}**.\n"
        "Please enter a rating from **1-5** in your next message.\n"
        "(Use **/stop** at any time to cancel.)"
    )

    code = code.upper()

    def check(message):
        return (
            message.author.id == user_id
            and message.channel.id == channel_id
        )

    async def flow():

        rating = None

        while rating is None:
            try:
                rating_message = await bot.wait_for(
                    "message",
                    check=check,
                    timeout=INPUT_TIMEOUT
                )
            except asyncio.TimeoutError:
                await interaction.followup.send(
                    "⌛ Review timed out. Please run **/review** again."
                )
                return

            try:
                value = int(rating_message.content)

                if 1 <= value <= 5:
                    rating = value
                else:
                    await interaction.followup.send(
                        "❌ Please enter a number between 1 and 5."
                    )

            except ValueError:
                await interaction.followup.send(
                    "❌ Please enter a valid number."
                )

        await interaction.followup.send(
            "💬 Now write your feedback."
        )

        try:
            feedback_message = await bot.wait_for(
                "message",
                check=check,
                timeout=INPUT_TIMEOUT
            )
        except asyncio.TimeoutError:
            await interaction.followup.send(
                "⌛ Review timed out. Please run **/review** again."
            )
            return

        save_review(
            code,
            user_id,
            interaction.user.name,
            interaction.user.display_name,
            rating,
            feedback_message.content
        )

        await interaction.followup.send(
            "✅ Thank you! Your review has been saved."
        )

    started = await start_session(user_id, channel_id, flow())

    if not started:
        await interaction.followup.send(
            "⚠️ You already have an active interaction. "
            "Finish it or use **/stop** first."
        )

@bot.tree.command(
    name="leaderboard",
    description="See who has contributed the most course reviews."
)
async def leaderboard(interaction: discord.Interaction):

    await interaction.response.defer()

    try:
        top_reviewers = get_leaderboard(top_n=3)

        if not top_reviewers:
            await interaction.followup.send("📊 No reviews have been submitted yet.")
            return

        medals = ["🥇", "🥈", "🥉"]

        lines = ["🏆 **SoftwareMaxxer Leaderboard** 🏆\n"]

        for i, entry in enumerate(top_reviewers):
            name = entry["display_name"] or entry["username"]
            count = entry["count"]

            if i == 0:
                # crown emoji next to the top contributor
                lines.append(f"{medals[i]} 👑 **{name}** — {count} review{'s' if count != 1 else ''}")
            else:
                lines.append(f"{medals[i]} **{name}** — {count} review{'s' if count != 1 else ''}")

        await interaction.followup.send("\n".join(lines))

    except Exception as e:
        await interaction.followup.send(f"❌ Error: {e}")

@bot.tree.command(
    name="ask",
    description="Ask SoftwareMaxxer a question."
)
@app_commands.describe(
    question="Your question"
)
async def ask(interaction: discord.Interaction, question: str):

    await interaction.response.defer()

    answer = ask_question(question)

    await interaction.followup.send(answer)

@bot.tree.command(
    name="info",
    description="Learn about SoftwareMaxxer."
)
async def info(interaction: discord.Interaction):

    await interaction.response.send_message("""
👋 **Hello! I'm SoftwareMaxxer (Version 1.0)**, the AI assistant from the **SoftwareMaxxing** Discord server.

I'm here to help UQ students navigate their courses, share community knowledge, and answer university-related questions.

## 📚 User Commands

**/course**
• Get an AI explanation of a course.
• View official course information.
• Read community advice and feedback.

**/review**
• Share your experience with a course.
• Help improve recommendations for future students.

**/ask**
• Ask me anything about the courses currently in my database.

**/timetable**
• Describe your timetable or course combination.
• Receive advice based on official UQ information and previous student experiences.

**/leaderboard**
• See who has contributed the most course reviews!
                                            
**/ping**
• Check that I'm online and responding.

**/stop**
• Cancel your current SoftwareMaxxer interaction if I break.

## 🤖 Admin Commands
                                            
**!addcourse**                     
• Add a new course to the database.
                                            
**!editcourse**
• Edit an existing course in the database.
                                            
**!removecourse**
• Remove a course from the database.
                                        
**!listcourses**
• List all courses currently in the database.
                                            
## 🚀 Community Driven
A living database of courses and feedback, constantly updated by the SoftwareMaxxing community.
Every review you submit improves SoftwareMaxxer for everyone, so don't be shy!

Happy SoftwareMaxxing! 💙💛
""")

@bot.tree.command(
    name="timetable",
    description="Get timetable advice based on official UQ information and previous student experiences."
)
@app_commands.describe(
    question="Describe your timetable or ask a timetable-related question."
)
async def timetable(interaction: discord.Interaction, question: str):

    await interaction.response.defer()

    try:
        answer = timetable_advice(question)

        await interaction.followup.send(answer)

    except Exception as e:
        await interaction.followup.send(f"❌ Error: {e}")

# -------------------------
# ADMIN COMMANDS
# -------------------------

def make_admin_check(ctx):
    def check(message):
        return (
            message.author.id == ctx.author.id
            and message.channel.id == ctx.channel.id
        )
    return check

async def admin_wait(ctx, check):
    """wait_for with a shared timeout, raises asyncio.TimeoutError on expiry"""
    return await bot.wait_for("message", check=check, timeout=INPUT_TIMEOUT)

@bot.command()
@commands.has_permissions(administrator=True)
async def addcourse(ctx):

    user_id = ctx.author.id
    channel_id = ctx.channel.id

    if session_key(user_id, channel_id) in active_sessions:
        await ctx.send("⚠️ You already have an active interaction. Use **!stop** first.")
        return

    check = make_admin_check(ctx)

    async def flow():
        try:
            await ctx.send("📚 Enter the course code.")
            code = (await admin_wait(ctx, check)).content.upper()

            await ctx.send("📖 Enter the course title.")
            title = (await admin_wait(ctx, check)).content

            await ctx.send("📝 Enter the description.")
            description = (await admin_wait(ctx, check)).content

            await ctx.send("🎓 Enter the number of units.")

            units = None
            while units is None:
                units_message = await admin_wait(ctx, check)
                try:
                    units = int(units_message.content)
                except ValueError:
                    await ctx.send("Please enter a valid integer.")

            await ctx.send("📋 Enter the prerequisites.")
            prerequisites = (await admin_wait(ctx, check)).content

            await ctx.send("🔗 Enter the official UQ URL.")
            url = (await admin_wait(ctx, check)).content

            await ctx.send("📅 Enter the semester.")
            semester = (await admin_wait(ctx, check)).content

            await ctx.send("📝 Enter the assessment information.")
            assessment = (await admin_wait(ctx, check)).content

            success = add_course(
                code, title, description, units,
                prerequisites, url, semester, assessment
            )

            if success:
                await ctx.send(f"✅ {code} has been added successfully.")
            else:
                await ctx.send(f"❌ {code} already exists.")

        except asyncio.TimeoutError:
            await ctx.send("⌛ Timed out waiting for input. Please run **!addcourse** again.")

    await start_session(user_id, channel_id, flow())

@bot.command()
@commands.has_permissions(administrator=True)
async def editcourse(ctx):

    user_id = ctx.author.id
    channel_id = ctx.channel.id

    if session_key(user_id, channel_id) in active_sessions:
        await ctx.send("⚠️ You already have an active interaction. Use **!stop** first.")
        return

    check = make_admin_check(ctx)

    async def flow():
        try:
            await ctx.send("📚 Enter the course code.")
            course_code = (await admin_wait(ctx, check)).content.upper()

            await ctx.send("""
What would you like to edit?

1 - Title
2 - Description
3 - Units
4 - Prerequisites
5 - URL
6 - Semester
7 - Assessment
""")
            
            choice = (await admin_wait(ctx, check)).content

            fields = {
                "1": "title",
                "2": "description",
                "3": "units",
                "4": "prerequisites",
                "5": "url",
                "6": "semester",
                "7": "assessment"
            }

            if choice not in fields:
                await ctx.send("❌ Invalid option.")
                return

            field = fields[choice]

            await ctx.send(f"Enter the new value for **{field}**.")
            new_value = (await admin_wait(ctx, check)).content

            if field == "units":
                try:
                    new_value = int(new_value)
                except ValueError:
                    await ctx.send("❌ Units must be a number.")
                    return

            success = edit_course(course_code, field, new_value)

            if success:
                await ctx.send(f"✅ {course_code} updated successfully.")
            else:
                await ctx.send(f"❌ Course {course_code} does not exist.")

        except asyncio.TimeoutError:
            await ctx.send("⌛ Timed out waiting for input. Please run **!editcourse** again.")

    await start_session(user_id, channel_id, flow())

@bot.command()
@commands.has_permissions(administrator=True)
async def removecourse(ctx):

    user_id = ctx.author.id
    channel_id = ctx.channel.id

    if session_key(user_id, channel_id) in active_sessions:
        await ctx.send("⚠️ You already have an active interaction. Use **!stop** first.")
        return

    check = make_admin_check(ctx)

    async def flow():
        try:
            await ctx.send("📚 Enter the course code to remove.")
            course_code = (await admin_wait(ctx, check)).content.upper()

            await ctx.send(
                f"⚠ Are you sure you want to remove **{course_code}**?\n"
                "Type **YES** to confirm."
            )

            confirmation = await admin_wait(ctx, check)

            if confirmation.content != "YES":
                await ctx.send("❌ Removal cancelled.")
                return

            success = remove_course(course_code)

            if success:
                await ctx.send(f"✅ {course_code} has been removed.")
            else:
                await ctx.send(f"❌ {course_code} does not exist.")

        except asyncio.TimeoutError:
            await ctx.send("⌛ Timed out waiting for input. Please run **!removecourse** again.")

    await start_session(user_id, channel_id, flow())

@bot.command()
@commands.has_permissions(administrator=True)
async def listcourses(ctx):

    courses = list_courses()

    message = "**📚 SoftwareMaxxer Course Database**\n\n"

    for code, info in sorted(courses.items()):
        message += f"• **{code}** — {info['title']}\n"

    message += f"\n**Total Courses:** {len(courses)}"

    await ctx.send(message)

bot.run(TOKEN)