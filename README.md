# reddit-digest

Personal, read-only Reddit digest. Twice a week it reads the top posts of the last 4 days (and their top comments) in r/ClaudeAI, r/ClaudeCode and r/LocalLLaMA through the official Data API (application-only OAuth) and saves a local text summary for my own reading.

- Read-only: never posts, votes, comments or messages.
- About 50 requests per run, 1-second pause between requests.
- Credentials come from user environment variables (REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET); none are stored here.
- Data stays local; nothing is republished, shared, sold or used for model training.

