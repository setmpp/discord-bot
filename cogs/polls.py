"""Polls cog: /poll lets users create a quick poll with up to 10 options.

Each poll is rendered as an embed with reaction-based voting. Results are
visible live by reaction counts.
"""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands


NUMBER_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]


class Polls(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="poll", description="Create a poll with up to 10 options.")
    @app_commands.describe(
        question="The question to ask",
        options="Comma-separated options (e.g. Pizza, Pasta, Sushi)",
    )
    @app_commands.guild_only()
    async def poll(self, interaction: discord.Interaction, question: str, options: str):
        opts = [o.strip() for o in options.split(",") if o.strip()]
        if len(opts) < 2:
            return await interaction.response.send_message(
                "❌ Provide at least 2 comma-separated options.", ephemeral=True
            )
        if len(opts) > 10:
            return await interaction.response.send_message(
                "❌ Max 10 options.", ephemeral=True
            )

        body = "\n".join(f"{NUMBER_EMOJIS[i]}  {opt}" for i, opt in enumerate(opts))
        embed = discord.Embed(
            title=f"📊 {question}",
            description=body,
            color=discord.Color.blurple(),
        )
        embed.set_footer(text=f"Poll by {interaction.user.display_name}")

        await interaction.response.send_message(embed=embed)
        msg = await interaction.original_response()
        for i in range(len(opts)):
            try:
                await msg.add_reaction(NUMBER_EMOJIS[i])
            except discord.HTTPException:
                pass


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Polls(bot))
