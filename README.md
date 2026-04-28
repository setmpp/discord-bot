# Discord Server Toolkit Bot

A production-ready, multi-purpose Discord bot built with **discord.py 2.4** and
modern **slash commands**. Designed as a drop-in toolkit for any server:
moderation, tickets, welcome messages, auto-roles, reaction roles, polls and
utility commands — all configurable per server with persistent SQLite storage.

## Features

### 🛡 Moderation
- `/kick`, `/ban`, `/timeout`, `/purge`
- `/warn` — issue a warning, stored in the database, member gets a DM
- `/warnings` — list all warnings for a member
- `/clearwarnings` — clear a user's warnings (admin only)

### 🎫 Tickets
- `/ticketpanel` — post a public embed with an **Open Ticket** button
- Clicking the button creates a private channel visible only to the user and staff
- `/ticketclose` — close & delete the ticket
- Persistent button view — survives bot restarts

### 👋 Welcome
- `/setwelcome` — pick a channel and a custom message with placeholders:
  `{user}`, `{name}`, `{server}`, `{count}`
- `/disablewelcome`

### 🎭 Auto-role
- `/setautorole` — automatically assign a role to every new member
- `/disableautorole`

### ⭐ Reaction roles
- `/reactionrole post` — post a styled embed
- `/reactionrole add` — bind an emoji on a message to a role
- `/reactionrole remove` — unbind
- React to the message → get the role; un-react → lose it

### 📊 Polls
- `/poll question:"Pizza or pasta?" options:"Pizza, Pasta, Sushi"` — up to 10 options
- Renders as an embed with reaction-based voting

### 🛠 Utility
- `/ping` — gateway + API latency
- `/serverinfo`
- `/userinfo`
- `/avatar`

## Stack

Python 3.11+, [discord.py 2.4](https://discordpy.readthedocs.io/), [aiosqlite](https://github.com/omnilib/aiosqlite).

## Quick start

1. Create a bot at https://discord.com/developers/applications
   - Add a bot user
   - Enable **Server Members Intent** (needed for welcome / autorole)
   - Copy the bot token
2. Clone & install:
    ```bash
    python -m venv .venv
    .venv\Scripts\activate            # Windows
    # source .venv/bin/activate       # Linux/macOS
    pip install -r requirements.txt
    copy .env.example .env            # Windows
    # cp .env.example .env            # Linux/macOS
    ```
3. Paste your token into `.env`:
    ```
    DISCORD_TOKEN=your_token_here
    ```
4. Run:
    ```bash
    python bot.py
    ```
5. Invite the bot with this URL (replace `<APP_ID>`):
    ```
    https://discord.com/oauth2/authorize?client_id=<APP_ID>&permissions=8&scope=bot+applications.commands
    ```

> Slash commands sync globally on startup. Discord can take up to an hour to
> propagate them the first time.

## Deployment

Deploys out of the box to Railway, Fly.io or any VPS. Includes a `Procfile`:

```
worker: python bot.py
```

Set `DISCORD_TOKEN` as an environment variable on your host.

## Project layout

```
bot.py                  entry point + cog loader
config.py               env config loader
db.py                   async SQLite layer (aiosqlite)
cogs/
  utility.py            /ping /serverinfo /userinfo /avatar
  moderation.py         /kick /ban /timeout /warn /warnings /purge
  welcome.py            /setwelcome + on_member_join greeter
  autorole.py           /setautorole + on_member_join role grant
  reaction_roles.py     /reactionrole add|remove|post + raw reaction listeners
  tickets.py            /ticketpanel /ticketclose + persistent button view
  polls.py              /poll
```

## License

MIT
