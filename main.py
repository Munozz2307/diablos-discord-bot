import os
import json
import discord
import uuid
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

CONFIG_FILE = "config.json"

def load_config():
    if not os.path.exists(CONFIG_FILE):
        return {}
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def create_party(creator_id):
    config = load_config()
    config.setdefault("parties", {})

    party_id = str(uuid.uuid4())[:8]

    party = {
        "party_id": party_id,
        "creator_id": creator_id,
        "members": {
            "TANK": None,
            "HEALER": None,
            "DPS1": None,
            "DPS2": None,
            "SUPPORT": None
        }
    }

    config["parties"][party_id] = party
    save_config(config)

    return party

def build_party_embed(party, guild):
    status = "🟢 PARTY COMPLETA" if is_party_complete(party) else "🔥 PARTY ACTIVA"

    embed = discord.Embed(
        title=f"{status} [{party['party_id']}]",
        color=discord.Color.green() if is_party_complete(party) else discord.Color.red()
    )

    total = len(party["members"])
    ocupados = 0

    for user_id in party["members"].values():
        if user_id is not None:
            ocupados += 1

    embed.description = f"Inscritos: **{ocupados}/{total}**"

    for role, user_id in party["members"].items():
        if user_id:
            user = guild.get_member(user_id)
            value = user.mention if user else "❌"
        else:
            value = "— VACÍO —"

        embed.add_field(name=role, value=value, inline=True)

    embed.set_footer(text="DIABLOS • Albion Online")
    return embed

def is_party_complete(party):
    return all(user_id is not None for user_id in party["members"].values())

class PartyView(discord.ui.View):
    def __init__(self, party_id=None):
        super().__init__(timeout=None)
        self.party_id = party_id

        if party_id:
            config = load_config()
            party = config.get("parties", {}).get(party_id)

            if party and is_party_complete(party):
                for item in self.children:
                    if isinstance(item, discord.ui.Button) and item.custom_id == "party_join":
                        item.disabled = True        

    @discord.ui.button(
        label="Unirse",
        style=discord.ButtonStyle.success,
        emoji="➕",
        custom_id="party_join"
    )
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = load_config()
        party = config.get("parties", {}).get(self.party_id)

        if not party:
            await interaction.response.send_message("❌ Party no encontrada.", ephemeral=True)
            return

        if is_party_complete(party):
            await interaction.response.send_message("🟢 La party ya está completa.", ephemeral=True)
            return
        await interaction.response.send_message(
            "Elige tu rol:",
            view=PartyRoleSelectView(self.party_id),
            ephemeral=True
        )


    @discord.ui.button(
        label="Salir",
        style=discord.ButtonStyle.danger,
        emoji="🚪",
        custom_id="party_leave"
    )
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = load_config()
        party = config.get("parties", {}).get(self.party_id)

        if not party:
            await interaction.response.send_message("❌ Party no encontrada.", ephemeral=True)
            return

        for role, user_id in party["members"].items():
            if user_id == interaction.user.id:
                party["members"][role] = None
                save_config(config)

                embed = build_party_embed(party, interaction.guild)
                await interaction.message.edit(embed=embed, view=PartyView(self.party_id))
                await interaction.response.send_message("🚪 Saliste de la party.", ephemeral=True)
                return

        await interaction.response.send_message("❌ No estabas en la party.", ephemeral=True)

class PartyRoleSelect(discord.ui.Select):
    def __init__(self, party_id):
        self.party_id = party_id

        options = [
            discord.SelectOption(label="TANK"),
            discord.SelectOption(label="HEALER"),
            discord.SelectOption(label="DPS1"),
            discord.SelectOption(label="DPS2"),
            discord.SelectOption(label="SUPPORT")
        ]

        super().__init__(
            placeholder="Selecciona tu rol",
            options=options,
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction: discord.Interaction):
        config = load_config()
        party = config.get("parties", {}).get(self.party_id)

        if not party:
            await interaction.response.send_message("❌ Party no existe.", ephemeral=True)
            return
        
        if is_party_complete(party):
            await interaction.response.send_message("🟢 La party ya está completa.", ephemeral=True)
            return

        selected_role = self.values[0]

        if party["members"][selected_role]:
            await interaction.response.send_message("❌ Ese rol ya está ocupado.", ephemeral=True)
            return

        # Quitar usuario de otros roles
        for role in party["members"]:
            if party["members"][role] == interaction.user.id:
                party["members"][role] = None

        party["members"][selected_role] = interaction.user.id
        save_config(config)

        embed = build_party_embed(party, interaction.guild)

        try:
            await interaction.message.edit(embed=embed, view=PartyView(self.party_id))
        except discord.NotFound:
            # Si el mensaje no existe, mandamos un mensaje nuevo con la party actualizada
            await interaction.channel.send(embed=embed, view=PartyView(self.party_id))

        await interaction.response.send_message(f"✅ Te uniste como {selected_role}.", ephemeral=True)

class PartyRoleSelectView(discord.ui.View):
    def __init__(self, party_id):
        super().__init__(timeout=60)
        self.add_item(PartyRoleSelect(party_id))

intents = discord.Intents.default()
intents.guilds = True
intents.message_content = True  # para el comando !panel

bot = commands.Bot(command_prefix="!", intents=intents)

# ---------- UI: BOTONES ----------
class DiabloPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)  # importante para que sea "persistente"

    @discord.ui.button(label="Crear Compo", style=discord.ButtonStyle.primary, emoji="🧩", custom_id="diablos_crear_compo")
    async def crear_compo(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🧩 **Crear Compo** (próximo paso: aquí abriremos un formulario).", ephemeral=True)

    @discord.ui.button(label="Ping Rápido", style=discord.ButtonStyle.success, emoji="⚡", custom_id="diablos_ping_rapido")
    async def ping_rapido(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "Selecciona el tipo de contenido:",
            view=PingRapidoSelectView(),
            ephemeral=True
        )

    @discord.ui.button(label="Crear Party", style=discord.ButtonStyle.secondary, emoji="👑", custom_id="diablos_crear_party")
    async def crear_party(self, interaction: discord.Interaction, button: discord.ui.Button):
        party = create_party(interaction.user.id)

        embed = build_party_embed(party, interaction.guild)
        view = PartyView(party["party_id"])

        msg = await interaction.channel.send(embed=embed, view=view)

        # Guardar message_id dentro de la party
        config = load_config()
        config["parties"][party["party_id"]]["message_id"] = msg.id
        config["parties"][party["party_id"]]["channel_id"] = msg.channel.id
        save_config(config)
        
        await interaction.response.send_message("👑 Party creada.", ephemeral=True)

class PingRapidoSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="DORADOS PVE", emoji="💰"),
            discord.SelectOption(label="AVALONIANOS", emoji="🌀"),
            discord.SelectOption(label="PVP ROAMING", emoji="⚔️"),
            discord.SelectOption(label="DEFENSA TERRI", emoji="🏰"),
        ]

        super().__init__(
            placeholder="Elige el contenido",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        selected = self.values[0]
        config = load_config()
        guild_id = str(interaction.guild.id)

        roles = config.get(guild_id, {}).get("roles")

        if not roles:
            await interaction.response.send_message("❌ Roles no configurados.", ephemeral=True)
            return

        mentions = " ".join(f"<@&{role_id}>" for role_id in roles.values())

        await interaction.channel.send(
            f"🔥 **{selected}**\n"
            f"{mentions}\n"
            f"⏰ ¡Se arma ahora! Conéctense al canal de voz."
        )

        await interaction.response.send_message("✅ Ping enviado.", ephemeral=True)

class PingRapidoSelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(PingRapidoSelect())

def build_panel_embed():
    embed = discord.Embed(
        title="👑 Auto-Ping | CONTENIDOS",
        description="Panel fijo para gestionar pings de contenido de **Albion Online** para la guild **DIABLOS**.",
        color=discord.Color.dark_red()
    )
    embed.add_field(
        name="📌 INFORMACIÓN",
        value=(
            "• 🧩 **Crear Compo:** Crea tu propia composición.\n"
            "• ⚡ **Ping Rápido:** Lanza un ping usando una composición guardada.\n"
            "• 👑 **Ping Jugadores:** Lanza un ping con las compos de siempre."
        ),
        inline=False
    )
    embed.add_field(
        name="⚠️ IMPORTANTE",
        value=(
            "• Recuerda no pisar los pings activos.\n"
            "• Una vez creado el ping debes conectarte al canal de voz designado.\n"
            "• Si creas un ping es obligatorio completarlo."
        ),
        inline=False
    )
    embed.set_footer(text="DIABLOS • Albion Online")
    return embed

@bot.event
async def on_ready():
    bot.add_view(DiabloPanelView())
    bot.add_view(PartyView())  # ← CLAVE ABSOLUTA
    print(f"✅ Conectado como {bot.user} (ID: {bot.user.id})")

@bot.command()
@commands.has_permissions(administrator=True)
async def setroles(ctx):
    """
    Guarda los roles principales para pings
    """
    guild = ctx.guild

    roles_config = {}
    for role in guild.roles:
        if role.name in ["🛡️ TANK", "💚 HEALER", "⚔️ DPS", "🎺 SUPPORT"]:
            roles_config[role.name] = role.id

    if not roles_config:
        await ctx.send("❌ No encontré los roles. Revisa los nombres.")
        return

    config = load_config()
    guild_id = str(ctx.guild.id)

    if guild_id not in config:
        config[guild_id] = {}

    config[guild_id]["roles"] = roles_config
    save_config(config)

    await ctx.send("✅ Roles guardados correctamente.")
    
@bot.command()
@commands.has_permissions(administrator=True)
async def panel(ctx: commands.Context):
    """
    Publica el panel y guarda el ID del mensaje para referencia.
    """
    embed = build_panel_embed()
    view = DiabloPanelView()
    msg = await ctx.send(embed=embed, view=view)

    config = load_config()
    config[str(ctx.guild.id)] = {
        "panel_channel_id": ctx.channel.id,
        "panel_message_id": msg.id
    }
    save_config(config)

    await ctx.reply("✅ Panel creado y guardado.", mention_author=False)

bot.run(TOKEN)
