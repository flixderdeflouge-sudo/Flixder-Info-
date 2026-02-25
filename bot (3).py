import discord
from discord.ext import commands
import datetime
import asyncio

# ============================================================
#   ⚙️  CONFIGURATION — METS TON TOKEN ICI
# ============================================================
TOKEN = "TON_TOKEN_ICI"   # 👈 Remplace par ton token Discord
PREFIX = "+"
# ============================================================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.presences = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents)

# Stocke les demandes en attente { (demandeur_id, cible_id) : data }
pending_requests = {}


# ─────────────────────────────────────────────────────────────
#  Helper : construit l'embed avec les infos de l'utilisateur
# ─────────────────────────────────────────────────────────────
def build_user_embed(member: discord.Member, demandeur: discord.Member) -> discord.Embed:
    now = datetime.datetime.now(datetime.timezone.utc)
    color = member.color if member.color != discord.Color.default() else discord.Color.blurple()

    embed = discord.Embed(
        title=f"👤  Informations de {member.display_name}",
        color=color,
        timestamp=now
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_image(url=member.display_avatar.url)

    # ── 🪪 Identité ──────────────────────────────────────────
    embed.add_field(
        name="🪪  Identité",
        value=(
            f"**Pseudo Discord :** {member.name}\n"
            f"**Surnom serveur :** {member.display_name}\n"
            f"**ID :** `{member.id}`\n"
            f"**Mention :** {member.mention}\n"
            f"**Bot :** {'✅' if member.bot else '❌'}"
        ),
        inline=False
    )

    # ── 📅 Dates ─────────────────────────────────────────────
    joined = member.joined_at.strftime("%d/%m/%Y à %H:%M UTC") if member.joined_at else "Inconnue"
    created = member.created_at.strftime("%d/%m/%Y à %H:%M UTC")

    # Calcul de l'ancienneté sur le serveur
    if member.joined_at:
        delta = now - member.joined_at
        years, remainder = divmod(delta.days, 365)
        months, days = divmod(remainder, 30)
        anciennete = f"{years}a {months}m {days}j" if years else f"{months}m {days}j"
    else:
        anciennete = "Inconnue"

    embed.add_field(
        name="📅  Dates",
        value=(
            f"**Compte créé le :** {created}\n"
            f"**A rejoint le :** {joined}\n"
            f"**Ancienneté :** {anciennete}"
        ),
        inline=False
    )

    # ── 🎭 Rôles ─────────────────────────────────────────────
    roles = [r.mention for r in reversed(member.roles) if r.name != "@everyone"]
    roles_str = " ".join(roles) if roles else "Aucun rôle"
    embed.add_field(
        name=f"🎭  Rôles ({len(roles)})",
        value=roles_str[:1024],
        inline=False
    )

    # ── 🛡️ Permissions notables ──────────────────────────────
    perms = member.guild_permissions
    perms_list = []
    if perms.administrator:      perms_list.append("👑 Administrateur")
    if perms.manage_guild:       perms_list.append("⚙️ Gérer le serveur")
    if perms.manage_channels:    perms_list.append("📁 Gérer les salons")
    if perms.manage_roles:       perms_list.append("🎭 Gérer les rôles")
    if perms.manage_messages:    perms_list.append("✉️ Gérer les messages")
    if perms.ban_members:        perms_list.append("🔨 Bannir")
    if perms.kick_members:       perms_list.append("👢 Expulser")
    if perms.mention_everyone:   perms_list.append("📢 @everyone")
    perms_str = "\n".join(perms_list) if perms_list else "Aucune permission spéciale"
    embed.add_field(
        name="🛡️  Permissions notables",
        value=perms_str,
        inline=False
    )

    # ── 📡 Présence ───────────────────────────────────────────
    status_map = {
        discord.Status.online:  "🟢 En ligne",
        discord.Status.idle:    "🌙 Inactif",
        discord.Status.dnd:     "🔴 Ne pas déranger",
        discord.Status.offline: "⚫ Hors ligne"
    }
    statut = status_map.get(member.status, "❓ Inconnu")
    activite = f"\n**Activité :** {member.activity.name}" if member.activity else ""
    embed.add_field(
        name="📡  Présence",
        value=f"**Statut :** {statut}{activite}",
        inline=False
    )

    # ── 🖼️ Avatar ─────────────────────────────────────────────
    embed.add_field(
        name="🖼️  Avatar",
        value=f"[Lien direct]({member.display_avatar.url})",
        inline=False
    )

    embed.set_footer(
        text=f"Demandé par {demandeur.display_name} • {member.guild.name}",
        icon_url=demandeur.display_avatar.url
    )
    return embed


# ─────────────────────────────────────────────────────────────
#  Commande +info @user
# ─────────────────────────────────────────────────────────────
@bot.command(name="info")
async def info(ctx, member: discord.Member = None):

    # Pas de mention
    if member is None:
        embed = discord.Embed(
            description="❌ **Utilisation :** `+info @utilisateur`",
            color=discord.Color.red()
        )
        await ctx.send(embed=embed)
        return

    # Ses propres infos → pas de consentement nécessaire
    if member == ctx.author:
        embed = build_user_embed(member, ctx.author)
        embed.description = "ℹ️ *Tes propres informations.*"
        await ctx.send(embed=embed)
        return

    # Bot → pas de consentement
    if member.bot:
        embed = build_user_embed(member, ctx.author)
        embed.description = "🤖 *Informations du bot.*"
        await ctx.send(embed=embed)
        return

    # Déjà une demande en cours entre ces deux personnes
    if (ctx.author.id, member.id) in pending_requests:
        await ctx.send("⏳ Une demande est déjà en attente pour cet utilisateur.")
        return

    # ── Envoi de la demande en DM à la cible ─────────────────
    try:
        dm_embed = discord.Embed(
            title="📩  Demande d'accès à tes informations",
            description=(
                f"**{ctx.author.display_name}** (`{ctx.author.name}`) "
                f"souhaite voir tes informations sur le serveur **{ctx.guild.name}**.\n\n"
                f"Réagis avec ✅ pour **accepter** ou ❌ pour **refuser**.\n"
                f"⏰ Tu as **60 secondes** pour répondre."
            ),
            color=discord.Color.orange(),
            timestamp=datetime.datetime.now(datetime.timezone.utc)
        )
        dm_embed.set_thumbnail(url=ctx.author.display_avatar.url)
        dm_embed.set_footer(text="Tes infos ne seront jamais partagées sans ton accord.")

        dm_msg = await member.send(embed=dm_embed)
        await dm_msg.add_reaction("✅")
        await dm_msg.add_reaction("❌")

        # Confirmation dans le salon
        confirm_embed = discord.Embed(
            description=(
                f"📨 Une demande de consentement a été envoyée à {member.mention} en DM.\n"
                f"En attente de sa réponse... *(60 secondes)*"
            ),
            color=discord.Color.orange()
        )
        await ctx.send(embed=confirm_embed)

        # Stockage de la demande
        pending_requests[(ctx.author.id, member.id)] = {
            "channel_id": ctx.channel.id,
            "guild_id":   ctx.guild.id,
            "dm_msg_id":  dm_msg.id
        }

        # Auto-expiration après 60 secondes
        await asyncio.sleep(60)
        if (ctx.author.id, member.id) in pending_requests:
            del pending_requests[(ctx.author.id, member.id)]
            timeout_embed = discord.Embed(
                description=f"⏰ La demande envoyée à {member.mention} a **expiré** (pas de réponse).",
                color=discord.Color.red()
            )
            await ctx.send(content=ctx.author.mention, embed=timeout_embed)

    except discord.Forbidden:
        embed = discord.Embed(
            description=f"❌ Impossible d'envoyer un DM à {member.mention} (ses DMs sont fermés).",
            color=discord.Color.red()
        )
        await ctx.send(embed=embed)


# ─────────────────────────────────────────────────────────────
#  Écoute des réactions sur les DMs
# ─────────────────────────────────────────────────────────────
@bot.event
async def on_reaction_add(reaction, user):
    if user.bot:
        return

    for (demandeur_id, cible_id), data in list(pending_requests.items()):
        if user.id == cible_id and reaction.message.id == data["dm_msg_id"]:

            guild    = bot.get_guild(data["guild_id"])
            channel  = guild.get_channel(data["channel_id"])
            demandeur = guild.get_member(demandeur_id)
            cible     = guild.get_member(cible_id)

            del pending_requests[(demandeur_id, cible_id)]

            if str(reaction.emoji) == "✅":
                embed = build_user_embed(cible, demandeur)
                embed.description = f"✅ {cible.mention} a **accepté** de partager ses informations."
                await channel.send(content=demandeur.mention, embed=embed)
                await user.send("✅ Tu as accepté ! Tes informations ont été partagées.")

            elif str(reaction.emoji) == "❌":
                refus = discord.Embed(
                    description=f"❌ {cible.mention} a **refusé** de partager ses informations.",
                    color=discord.Color.red()
                )
                await channel.send(content=demandeur.mention, embed=refus)
                await user.send("❌ Tu as refusé. Tes informations restent privées.")
            break


# ─────────────────────────────────────────────────────────────
#  Commande +help
# ─────────────────────────────────────────────────────────────
@bot.command(name="aide")
async def aide(ctx):
    embed = discord.Embed(
        title="📖  Commandes disponibles",
        color=discord.Color.blurple()
    )
    embed.add_field(name="`+info @user`", value="Demande les infos d'un utilisateur (avec consentement)", inline=False)
    embed.add_field(name="`+aide`",       value="Affiche ce message d'aide", inline=False)
    embed.set_footer(text="Bot développé avec discord.py")
    await ctx.send(embed=embed)


# ─────────────────────────────────────────────────────────────
#  Connexion
# ─────────────────────────────────────────────────────────────
@bot.event
async def on_ready():
    print(f"✅  Connecté en tant que {bot.user}  |  Préfixe : {PREFIX}")
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.listening,
        name="+info @user"
    ))

bot.run(TOKEN)
