# ================================================================================
# 📌 devine_le_film.py
# Objectif : Deviner le film à partir d'une image (4 propositions)
# Catégorie : Jeux
# Accès : Tous
# Cooldown : 1 utilisation / 5 s par utilisateur
# ================================================================================

# ================================================================================
# 📦 Modules standards
# ================================================================================
import os
import random
import aiohttp

# ================================================================================
# 📦 Modules tiers
# ================================================================================
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Button

# ================================================================================
# 📦 Modules internes
# ================================================================================
from utils.discord_anti429 import safe_send, safe_edit, safe_respond, safe_delete

# ================================================================================
# 🔑 Configuration TMDB
# ================================================================================
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMG = "https://image.tmdb.org/t/p/w780"

# ================================================================================
# 🎬 Récupération des données TMDB
# ================================================================================
async def fetch_random_movie(session: aiohttp.ClientSession) -> dict | None:
    """Récupère un film aléatoire avec une image disponible."""
    for _ in range(5):
        page = random.randint(1, 20)
        url = f"{TMDB_BASE}/movie/popular?api_key={TMDB_API_KEY}&language=fr-FR&page={page}"
        async with session.get(url) as resp:
            if resp.status != 200:
                continue
            data = await resp.json()
            results = data.get("results", [])
            if not results:
                continue
            movie = random.choice(results)
            if movie.get("backdrop_path"):
                return movie
    return None

async def fetch_wrong_titles(session: aiohttp.ClientSession, correct_id: int) -> list[str]:
    """Récupère 3 titres de films incorrects."""
    wrong = []
    for _ in range(5):
        page = random.randint(1, 20)
        url = f"{TMDB_BASE}/movie/popular?api_key={TMDB_API_KEY}&language=fr-FR&page={page}"
        async with session.get(url) as resp:
            if resp.status != 200:
                continue
            data = await resp.json()
            for m in data.get("results", []):
                if m["id"] != correct_id and m.get("title") and m["title"] not in wrong:
                    wrong.append(m["title"])
                if len(wrong) >= 3:
                    return wrong
    return wrong

# ================================================================================
# 🎛️ UI — Boutons de réponse
# ================================================================================
class QuizView(View):
    def __init__(self, correct_title: str, options: list[str]):
        super().__init__(timeout=60)
        self.correct_title = correct_title
        self.message = None
        random.shuffle(options)
        for idx, title in enumerate(options):
            self.add_item(QuizButton(label=title, correct=(title == correct_title), index=idx))

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message:
            await safe_edit(self.message, content="⏰ Temps écoulé !", view=self)

class QuizButton(Button):
    def __init__(self, label: str, correct: bool, index: int):
        super().__init__(label=label, style=discord.ButtonStyle.primary, custom_id=f"quiz_{index}")
        self.correct = correct

    async def callback(self, interaction: discord.Interaction):
        for child in self.view.children:
            child.disabled = True
        if self.correct:
            self.style = discord.ButtonStyle.success
            content = f"✅ Bonne réponse ! C'était bien **{self.label}**."
        else:
            self.style = discord.ButtonStyle.danger
            content = f"❌ Raté ! La bonne réponse était **{self.view.correct_title}**."
        await safe_edit(interaction.message, content=content, view=self.view)
        self.view.stop()

# ================================================================================
# 🧠 Cog principal
# ================================================================================
class DevineLeFilm(commands.Cog):
    """Commande /devine_le_film et !devine_le_film — Devinez le film à partir d'une image."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ============================================================================
    # 🔹 Fonction interne commune
    # ============================================================================
    async def _send_quiz(self, channel: discord.abc.Messageable):
        if not TMDB_API_KEY:
            await safe_send(channel, "❌ Clé API TMDB manquante (variable `TMDB_API_KEY`).")
            return
        async with aiohttp.ClientSession() as session:
            movie = await fetch_random_movie(session)
            if not movie:
                await safe_send(channel, "❌ Impossible de récupérer un film. Réessaie plus tard.")
                return
            wrong = await fetch_wrong_titles(session, movie["id"])
            if len(wrong) < 3:
                await safe_send(channel, "❌ Pas assez de films pour générer les options.")
                return

        options = [movie["title"]] + wrong[:3]
        embed = discord.Embed(
            title="🎬 Devine le film !",
            description="Quel est le titre de ce film ?",
            color=discord.Color.blue()
        )
        embed.set_image(url=f"{TMDB_IMG}{movie['backdrop_path']}")
        view = QuizView(movie["title"], options)
        view.message = await safe_send(channel, embed=embed, view=view)

    # ============================================================================
    # 🔹 Commande SLASH
    # ============================================================================
    @app_commands.command(name="devine_le_film", description="Devine le film à partir d'une image (4 propositions).")
    @app_commands.checks.cooldown(rate=1, per=5.0, key=lambda i: i.user.id)
    async def slash_devine_le_film(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._send_quiz(interaction.channel)
        await interaction.delete_original_response()

    # ============================================================================
    # 🔹 Commande PREFIX
    # ============================================================================
    @commands.command(name="devine_le_film")
    @commands.cooldown(1, 5.0, commands.BucketType.user)
    async def prefix_devine_le_film(self, ctx: commands.Context):
        await self._send_quiz(ctx.channel)

# ================================================================================
# 🔌 Setup du Cog
# ================================================================================
async def setup(bot: commands.Bot):
    cog = DevineLeFilm(bot)
    for command in cog.get_commands():
        if not hasattr(command, "category"):
            command.category = "Jeux"
    await bot.add_cog(cog)
