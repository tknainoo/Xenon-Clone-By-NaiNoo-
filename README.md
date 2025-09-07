# Discord Backup Bot

A Discord bot to **backup and restore server settings**, channels, roles, and more, with a smooth and fast workflow. Includes backup logging, confirmation before restore, and bot status rotation.

---

## Features

- `/backup` – Save a backup of the server
- `/restore <id>` – Restore a server backup with user confirmation
- `/backups list` – List all available backups (owner only)
- `/backups delete <id>` – Delete a backup (owner only)
- `/help` – Show bot commands
- `/ping` – Check bot latency
- `/invite` – Get bot invite link
- Activity status rotates every 5 minutes
- Backup logs sent to a dedicated channel
- Banner support in embeds

---

## Installation

1. **Clone the repository**

```bash
git clone https://github.com/yourusername/discord-backup-bot.git
cd discord-backup-bot
````

2. **Create a virtual environment (optional but recommended)**

```bash
python -m venv venv
source venv/bin/activate   # Linux / macOS
venv\Scripts\activate      # Windows
```

3. **Install dependencies**

```bash
pip install -r requirements.txt
```

4. **Set your bot token**

Replace `YOUR_BOT_TOKEN` in `bot.py` with your Discord bot token.

---

## Usage

1. Run the bot:

```bash
python bot.py
```

2. Use the following commands in Discord:

* `/backup` – Saves a backup of the server
* `/restore <id>` – Restores a backup after confirmation
* `/backups list` – Lists backups (owner only)
* `/backups delete <id>` – Deletes a backup (owner only)
* `/ping` – Shows bot latency
* `/invite` – Get the bot invite link
* `/help` – Shows help message

---

## Backup Storage

* Backups are saved as JSON text files in the `backups` folder.
* Server icons are stored in `backups/icons`.
* Log messages are sent to the channel with ID `1404179126016933921`.

---

## Notes

* Only the bot owner can list or delete backups.
* Backup restoration will **delete all existing channels and roles** in the server.
* Button confirmations ensure accidental restores are avoided.
* The bot uses ephemeral messages to keep backups and restores private.

---

## Dependencies

* `discord.py` (2.x)
* `aiohttp`
* Python 3.12+

---

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.



## License

This project is MIT licensed.


