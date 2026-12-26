#!/usr/bin/env python3
# KOPIA WSPÓLNA — identyczne egzemplarze: reflect, kontekst-sygnaly, kontekst-firmowy.
# Zmiany nanoś we WSZYSTKICH trzech (memory-update ma własny, rozjechany wariant).
"""
parse_sessions.py — Parser logow sesji Claude Code

Wyciaga czysty dialog (user + assistant text) z plikow .jsonl.
Filtruje noise: tool_use, progress, file-history, krotkie wiadomosci, komendy systemowe.

Usage:
    python3 parse_sessions.py [--since "YYYY-MM-DD HH:MM"] [--days N]

    --since   Parsuj sesje od podanego timestampu
    --days    Parsuj sesje z ostatnich N dni (domyslnie: 1)
              Jesli podano --since, --days jest ignorowane

Output: czysty dialog na stdout, statystyki na stderr
"""

import os
import re
import sys
import json
import datetime
import argparse

# Cross-platform: wymuś UTF-8 stdout (Windows cp1250 → UnicodeEncodeError przy emoji/PL)
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

# ── Config ──────────────────────────────────────────────────

MIN_MSG_LENGTH = 10  # wiadomosci krotsze sa filtrowane
MAX_ASSISTANT_LENGTH = 2000  # truncate dlugich odpowiedzi
MAX_PAIRS = 500  # limit par user+assistant

SYSTEM_COMMANDS = {
    '/clear', '/daily', '/help', '/compact', '/cost', '/doctor',
    '/init', '/login', '/logout', '/config', '/mcp', '/memory',
    '/review', '/status', '/vim', '/model', '/permissions',
    '/terminal-setup', '/listen', '/fast',
}

# ── Functions ───────────────────────────────────────────────

def get_workspace():
    return os.environ.get('MEMORY_UPDATE_WORKSPACE', os.getcwd())


def get_sessions_dirs():
    """Detect all sessions directories for the workspace (including subdirs).

    Claude Code stores sessions per CWD, so workspace launched from
    /workspace vs /workspace/Zadania creates separate session dirs.
    This function finds ALL matching dirs to avoid missing sessions.
    """
    cwd = get_workspace()
    # Claude Code converts path to ID — KAŻDY znak niealfanumeryczny → '-'
    # (nie tylko /, \, :, spacja, _ — także !, ., #, ~ itd.)
    # Leading '-' powstaje sam: '/Users/...' → '-Users-...', 'C:\...' → 'C--...'
    workspace_id = re.sub(r'[^A-Za-z0-9]', '-', cwd)

    projects_base = os.path.expanduser("~/.claude/projects/")
    if not os.path.isdir(projects_base):
        raise FileNotFoundError(f"Projects directory not found: {projects_base}")

    # Find all dirs that start with this workspace ID
    # This catches both /workspace and /workspace/Zadania etc.
    dirs = []
    for entry in os.listdir(projects_base):
        full = os.path.join(projects_base, entry)
        if os.path.isdir(full) and entry.startswith(workspace_id):
            # Skip ralph worktrees — those are temp agent sessions
            if '-ralph-worktrees-' in entry:
                continue
            dirs.append(full)

    if not dirs:
        raise FileNotFoundError(f"No sessions directories found matching: {workspace_id}")

    return dirs


def session_cwd(path):
    """Folder, w którym ruszyła sesja (pierwsze pole `cwd` w logu); None, gdy go nie ma."""
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(entry, dict) and entry.get('cwd'):
                return entry['cwd']
    return None


def belongs_to_workspace(session_path, workspace):
    """Czy sesja ruszyła w workspace albo jego podfolderze.

    Nazwa katalogu z logami nie wystarcza: `vault` i `vault-klient` mają ten sam początek,
    a `vault/klient` i `vault-klient` dają tę samą nazwę. Bez pola `cwd` sesja odpada.
    """
    cwd = session_cwd(session_path)
    if not cwd:
        return False
    def norm(p):
        return os.path.normcase(os.path.realpath(p))
    root, start = norm(workspace), norm(cwd)
    return start == root or start.startswith(root.rstrip(os.sep) + os.sep)


# Znane formaty kluczy oraz wartości podpisane jako hasło/token. To siatka bezpieczeństwa,
# nie gwarancja: hasła wklejonego bez podpisu nie da się odróżnić od zwykłego słowa.
SECRET_MASK = '[UKRYTY SEKRET]'
SECRET_PATTERNS = [
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)', re.S),
    re.compile(r'\b(?:sk|rk|pk|whsec)[-_][A-Za-z0-9_-]{16,}'),
    re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{16,})'),
    re.compile(r'\bxox[a-z]-[A-Za-z0-9-]{10,}'),
    re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    re.compile(r'\bAIza[A-Za-z0-9_-]{30,}'),
    re.compile(r'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]+)?'),
    re.compile(r'\b\d{8,10}:[A-Za-z0-9_-]{35}\b'),
    re.compile(r'(?<=/api/webhooks/)\d+/[A-Za-z0-9_-]{20,}'),
    re.compile(r'(?<=hooks\.slack\.com/services/)[A-Za-z0-9/]{20,}'),
    re.compile(r'(?<=://)[^\s:/@]+:[^\s/@]+(?=@)'),
    re.compile(r'(?<=Bearer )[A-Za-z0-9._~+/=-]{16,}'),
    re.compile(r'\bpat[A-Za-z0-9]{14}\.[A-Za-z0-9]{32,}'),  # Airtable
    re.compile(r'\b(?:ntn|secret)_[A-Za-z0-9]{30,}'),  # Notion
    re.compile(r'(?<=/webhook/)[A-Za-z0-9_-]{16,}'),  # Puls, n8n
    re.compile(r'(?<=/inbox/v1/)[A-Za-z0-9_-]{16,}'),  # skrzynka Pulsa
    re.compile(r'(?<=puls-inbox:)\S+'),  # kod zaproszenia do skrzynki
    re.compile(r'(?<=\.make\.com/)[a-z0-9]{24,}'),  # webhook Make
]
# NAZWA_KLUCZA=wartość (jak w .env)
SECRET_ENV = re.compile(
    r'\b([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|HASLO)[A-Z0-9_]*\s*[=:]\s*)("[^"\n]+"|\'[^\'\n]+\'|[^\s"\'`]{6,})')
# "password": "wartość" (JSON)
SECRET_JSON = re.compile(
    r'''(["'][\w-]*(?:password|passwd|has[łl]o|token|secret|sekret|api[_-]?key|klucz)[\w-]*["']\s*:\s*)("[^"\n]{4,}"|'[^'\n]{4,}')''', re.I)
# „hasło: wartość” i „hasło do poczty to wartość” w zwykłym zdaniu; wartość musi mieć cyfrę
# albo znak specjalny w środku lub na końcu, inaczej znikałyby zwykłe słowa
SECRET_PROSE = re.compile(
    r'\b((?:has[łl]o|password|passwd|token|api[ _-]?key|klucz(?: api)?|secret|sekret)\s*(?::|=|(?:do\s+(?:[^\s:=]+\s+){1,3})?to\b|do\s+(?:[^\s:=]+\s*){1,3}:)\s*["\'`„]?)'
    r'(?=[^\s"\'`”]*(?:\d|[!@#$%^&*]))([^\s"\'`”]{6,})', re.I)


def mask_secrets(text):
    """Zamienia klucze, tokeny i hasła na znacznik, zanim tekst trafi do pliku."""
    for pattern in SECRET_PATTERNS:
        text = pattern.sub(SECRET_MASK, text)
    text = SECRET_JSON.sub(lambda m: m.group(1) + '"' + SECRET_MASK + '"', text)
    text = SECRET_ENV.sub(lambda m: m.group(1) + SECRET_MASK, text)
    return SECRET_PROSE.sub(lambda m: m.group(1) + SECRET_MASK, text)


def parse_args():
    parser = argparse.ArgumentParser(description='Parse Claude Code session logs')
    parser.add_argument('--since', type=str,
                        help='Parse sessions since timestamp (YYYY-MM-DD or YYYY-MM-DD HH:MM)')
    parser.add_argument('--days', type=int, default=1,
                        help='Parse sessions from last N days (default: 1)')
    parser.add_argument('--stats-json', type=str, default=None,
                        help='Write stats as JSON to this file (in addition to stderr text)')
    return parser.parse_args()


def get_cutoff_time(args):
    if args.since:
        for fmt in ('%Y-%m-%d %H:%M', '%Y-%m-%d'):
            try:
                return datetime.datetime.strptime(args.since, fmt)
            except ValueError:
                continue
        print(f"Error: invalid date format: {args.since}", file=sys.stderr)
        print("Expected: YYYY-MM-DD or YYYY-MM-DD HH:MM", file=sys.stderr)
        sys.exit(1)
    return datetime.datetime.now() - datetime.timedelta(days=args.days)


def get_session_files(sessions_dirs, cutoff, workspace):
    """Get .jsonl files modified after cutoff from all session dirs, sorted by mtime."""
    sessions = []
    seen_ids = set()
    for sessions_dir in sessions_dirs:
        for f in os.listdir(sessions_dir):
            if not f.endswith('.jsonl'):
                continue
            # Deduplicate by filename (session UUID) in case of overlaps
            if f in seen_ids:
                continue
            seen_ids.add(f)
            path = os.path.join(sessions_dir, f)
            mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path))
            if mtime >= cutoff and belongs_to_workspace(path, workspace):
                sessions.append((mtime, path))
    sessions.sort()
    return sessions


def extract_text_from_content(content):
    """Extract plain text from message content (string or list of blocks)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = []
        for block in content:
            if isinstance(block, dict) and block.get('type') == 'text':
                texts.append(block.get('text', ''))
        return '\n'.join(texts)
    return ''


def is_system_command(text):
    """Check if message is a system command or skill invocation."""
    stripped = text.strip()
    first_line = stripped.split('\n')[0].strip().lower()
    for cmd in SYSTEM_COMMANDS:
        if first_line == cmd or first_line.startswith(cmd + ' '):
            return True
    return False


def is_skill_load(text):
    """Check if message is a skill SKILL.md being loaded into context."""
    stripped = text.strip()
    if 'Base directory for this skill:' in stripped:
        return True
    if stripped.startswith('---\nname:'):
        return True
    return False


def parse_session(path):
    """Parse a single session file, return list of (role, text) tuples."""
    dialog = []
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            entry_type = entry.get('type')

            # User messages
            if entry_type == 'user' and entry.get('userType') == 'external':
                msg = entry.get('message', {})
                if isinstance(msg, dict):
                    content = msg.get('content', '')
                elif isinstance(msg, str):
                    content = msg
                else:
                    continue

                text = mask_secrets(extract_text_from_content(content))
                if not text or len(text.strip()) < MIN_MSG_LENGTH:
                    continue
                if is_system_command(text):
                    continue
                if is_skill_load(text):
                    continue
                dialog.append(('USER', text.strip()))

            # Assistant messages — only text blocks
            elif entry_type == 'assistant':
                msg = entry.get('message', {})
                if not isinstance(msg, dict):
                    continue
                content = msg.get('content', '')
                text = mask_secrets(extract_text_from_content(content))
                if not text or len(text.strip()) < 20:
                    continue
                if len(text) > MAX_ASSISTANT_LENGTH:
                    text = text[:MAX_ASSISTANT_LENGTH] + '\n[...truncated]'
                dialog.append(('ASSISTANT', text.strip()))

    return dialog


def main():
    args = parse_args()
    cutoff = get_cutoff_time(args)

    try:
        sessions_dirs = get_sessions_dirs()
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)

    print(f"Scanning {len(sessions_dirs)} session dir(s): {[os.path.basename(d) for d in sessions_dirs]}", file=sys.stderr)
    sessions = get_session_files(sessions_dirs, cutoff, get_workspace())

    if not sessions:
        print(f"Brak sesji od {cutoff.strftime('%Y-%m-%d %H:%M')}", file=sys.stderr)
        sys.exit(0)

    output_lines = []
    session_count = 0
    user_msg_count = 0
    total_pairs = 0

    for mtime, path in sessions:
        dialog = parse_session(path)
        if not dialog:
            continue

        session_count += 1
        user_count = sum(1 for role, _ in dialog if role == 'USER')
        user_msg_count += user_count

        output_lines.append(f"\n{'='*60}")
        output_lines.append(
            f"SESJA: {mtime.strftime('%Y-%m-%d %H:%M')} | "
            f"{user_count} wiadomosci usera"
        )
        output_lines.append(f"{'='*60}\n")

        for role, text in dialog:
            output_lines.append(f"[{role}]: {text}\n")
            if role == 'USER':
                total_pairs += 1

        # Limit total pairs
        if total_pairs >= MAX_PAIRS:
            output_lines.append(f"\n[...limit {MAX_PAIRS} par osiagniety, starsze sesje pominiete]")
            break

    # Stats to stderr
    earliest = sessions[0][0].strftime('%H:%M')
    latest = sessions[-1][0].strftime('%H:%M')
    print(
        f"Sesje: {session_count} | "
        f"Wiadomosci usera: {user_msg_count} | "
        f"Zakres: {cutoff.strftime('%Y-%m-%d %H:%M')} do teraz | "
        f"Godziny: {earliest}–{latest}",
        file=sys.stderr
    )

    # Optional JSON stats to file
    if args.stats_json:
        stats = {
            "sessions": session_count,
            "user_messages": user_msg_count,
            "cutoff": cutoff.strftime('%Y-%m-%d %H:%M'),
            "earliest": sessions[0][0].strftime('%Y-%m-%d %H:%M'),
            "latest": sessions[-1][0].strftime('%Y-%m-%d %H:%M'),
        }
        with open(args.stats_json, 'w') as sf:
            json.dump(stats, sf)

    # Dialog to stdout
    print('\n'.join(output_lines))


if __name__ == '__main__':
    main()
