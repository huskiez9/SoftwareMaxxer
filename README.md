# SOFTWAREMAXXER README
SoftwareMaxxer is the official Discord bot for the **Softwaremaxxing** discord community. 
It combines AI-powered help with useful tools for students, making it easier to learn, collaborate, and access information directly from Discord based on user-submitted data.

Features:
* AI-powered responses using the OpenAI API
* Course and university information lookup
* Easy-to-use Discord commands
* Fast and lightweight
* Designed for students

Getting Started:
Prerequisites:
* Python 3.11 or newer
* A Discord Bot Token
* An OpenAI API Key

Installation:
1. Clone the repository.
2. Install the required packages.
3. Use the `important.env` file in the project directory with:
DISCORD_TOKEN=your_discord_bot_token
OPENAI_API_KEY=your_openai_api_key
where you should upload your own Discord bot token and OpenAI API key.
4. Start the bot.
Note: When setting up the bot, ensure that it has the necessary permissions to read messages and send messages in the Discord server, including the ability to read message history, 
use slash commands, and have the scope of application commands enabled.

Security:
Never commit your API keys or Discord bot token to GitHub or anywhere publicly. Store all secrets in a local `.env` file and ensure `.env` is included in your `.gitignore` 
(if modifying and uploading to github yourself).

Contributing:
Contributions, suggestions, and bug reports are welcome. Feel free to open an issue or submit a pull request.

License:

This project is released for educational and personal use. You are free to modify and extend it for your own projects.
