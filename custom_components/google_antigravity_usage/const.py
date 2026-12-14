"""Constants for Google Antigravity Usage integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "google_antigravity_usage"

# Configuration
CONF_ACCOUNT_ID = "account_id"
CONF_ACCOUNT_NAME = "account_name"
CONF_ACCOUNT_EMAIL = "account_email"
CONF_TIER = "tier"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_COMMAND = "command"
CONF_HOST = "host"
CONF_PORT = "port"
CONF_USERNAME = "username"
# Config entry id of an SSH Host (ssh_host integration); replaces host, port, user and key.
CONF_SSH_HOST_ENTRY = "ssh_host_entry"
CONF_SSH_KEY = "ssh_key"

# Keys of the removed OAuth transport, dropped from old entries on migration.
LEGACY_OAUTH_KEYS = ("auth_implementation", "token", "refresh_token", "expires_at")

DEFAULT_COMMAND = "agy usage --json"
DEFAULT_PORT = 22
DEFAULT_SSH_KEY = ".ssh/id_ed25519"
KNOWN_HOSTS_FILE = f".storage/{DOMAIN}.known_hosts"
COMMAND_TIMEOUT = 120

DEFAULT_SCAN_INTERVAL = 300  # seconds
MIN_SCAN_INTERVAL = 60
MAX_SCAN_INTERVAL = 3600

# Known Bucket Identifiers
BUCKET_GEMINI_5H = "gemini-5h"
BUCKET_GEMINI_WEEKLY = "gemini-weekly"
BUCKET_GEMINI_ARGON_WEEKLY = "gemini-argon-wtu-weekly"
BUCKET_3P_5H = "3p-5h"
BUCKET_3P_WEEKLY = "3p-weekly"

# Windows in seconds
WINDOW_5H_SECONDS = 5 * 3600  # 18,000s
WINDOW_WEEKLY_SECONDS = 7 * 24 * 3600  # 604,800s

RESET_TIME_JITTER_TOLERANCE = timedelta(seconds=61)
RESET_TIME_JITTER_CONFIRMATIONS = 2

ISSUE_TRANSPORT_REQUIRED = "transport_required"
