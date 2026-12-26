#!/usr/bin/env node
'use strict';

/**
 * Strażnik zdalnej sesji — job Pulsa na VPS, co 5 minut.
 * Pilnuje, żeby jedna sesja Claude Code była widoczna w telefonie (Remote Control).
 *
 * Sam żywy proces nie wystarcza: po archiwizacji z telefonu sesja w tmux działa dalej,
 * ale rozłączona. Dlatego patrzymy na `bridgeSessionId` w ~/.claude/sessions/<pid>.json
 * (null = rozłączona). To pole nieudokumentowane: gdy zniknie, skrypt alarmuje
 * i NIE ubija sesji.
 *
 * Kod wyjścia 1 = alarm (Puls wysyła powiadomienie, jeśli job ma je włączone), najwyżej raz na dobę na powód.
 * Użycie: node straznik.js [--dry-run]
 */

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { validateName, isSkipPermissions, buildInner } = require('./vps-session');

const MISSES_TO_RESTART = 2;
const MAX_FAST_RESTARTS = 3;
const HOUR_MS = 3600e3;
const DAY_MS = 24 * HOUR_MS;
const LOGIN_WARN_MS = 3 * DAY_MS;

const LOGIN_HELP = 'Napisz do Claude Code na swoim komputerze: „zaloguj ponownie Claude Code na serwerze”. Dostaniesz link, odsyłasz kod.';

/**
 * Czysta decyzja, bez efektów ubocznych.
 * @param input { loggedIn, loginEndsAt, tmuxAlive, session, now }
 *   session: null albo zawartość pliku sesji
 * @param state { misses, restarts, lastRestartAt }
 * @returns { action: 'none'|'start'|'restart', alarm: null|{key,text}, info, state }
 */
function decide(input, state) {
  const { loggedIn, loginEndsAt, tmuxAlive, session, now } = input;
  const prev = { misses: 0, restarts: 0, lastRestartAt: 0, ...state };
  const out = (action, info, next = {}, alarm = null) => ({ action, info, alarm, state: { ...prev, ...next } });

  if (!loggedIn) {
    return out('none', 'wylogowany', { misses: 0, restarts: 0 }, {
      key: 'login', text: `Claude Code na serwerze jest wylogowany, sesji nie ma w telefonie. ${LOGIN_HELP}`,
    });
  }

  const daysLeft = loginEndsAt ? (loginEndsAt - now) / DAY_MS : null;
  const loginAlarm = loginEndsAt && loginEndsAt - now < LOGIN_WARN_MS
    ? { key: 'login-soon', text: `Logowanie Claude Code na serwerze kończy się za ${Math.max(0, daysLeft).toFixed(1)} dnia. ${LOGIN_HELP}` }
    : null;

  // Po 3 nieudanych próbach z rzędu zwalniamy do jednej na godzinę i alarmujemy.
  const launch = (action, info) => {
    const exhausted = prev.restarts >= MAX_FAST_RESTARTS;
    const alarm = exhausted
      ? { key: 'restarts', text: `Sesja na serwerze nie łączy się z telefonem mimo ${prev.restarts} prób. Trzeba sprawdzić ręcznie.` }
      : loginAlarm;
    if (exhausted && now - prev.lastRestartAt < HOUR_MS) return out('none', `${info}, czekam z kolejną próbą`, {}, alarm);
    return out(action, info, { misses: 0, restarts: prev.restarts + 1, lastRestartAt: now }, alarm);
  };

  if (!tmuxAlive) return launch('start', 'brak sesji');

  if (session && session.bridgeSessionId) {
    return out('none', 'połączona', { misses: 0, restarts: 0 }, loginAlarm);
  }

  const misses = prev.misses + 1;
  if (misses < MISSES_TO_RESTART) return out('none', `brak połączenia (${misses}/${MISSES_TO_RESTART})`, { misses }, loginAlarm);

  if (!session || !('bridgeSessionId' in session)) {
    return out('none', 'nie da się odczytać połączenia', { misses }, {
      key: 'unknown', text: 'Nie umiem odczytać, czy sesja na serwerze jest połączona z telefonem. Niczego nie ubijam. Możliwe, że zmienił się format pliku sesji po aktualizacji Claude Code.',
    });
  }
  // „waiting” = okienko z pytaniem, nie praca; bez telefonu i tak nikt go nie kliknie.
  if (!['idle', 'waiting'].includes(session.status)) return out('none', 'brak połączenia, ale sesja pracuje', { misses }, loginAlarm);
  return launch('restart', 'rozłączona');
}

/** Ten sam powód alarmuje najwyżej raz na dobę. */
function shouldAlarm(alarm, alarms, now) {
  return Boolean(alarm) && now - (alarms[alarm.key] || 0) >= DAY_MS;
}

function readJson(file) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return null; }
}

// Puls może mieć w env token inference-only, z którym Remote Control nie rusza.
function cleanEnv() {
  const env = { ...process.env };
  for (const k of Object.keys(env)) if (/^(CLAUDECODE|CLAUDE_CODE.*|ANTHROPIC_.*)$/.test(k)) delete env[k];
  env.PATH = `${os.homedir()}/.local/bin:${env.PATH}`;
  env.XDG_RUNTIME_DIR = env.XDG_RUNTIME_DIR || `/run/user/${process.getuid()}`;
  return env;
}

function main(argv) {
  const dryRun = argv.includes('--dry-run');
  const name = validateName(process.env.STRAZNIK_SESJA || 'glowna-sesja');
  const vaultPath = process.env.CLAUDE_CRON_WORKSPACE || '/home/claude/vault';
  const claudeDir = path.join(os.homedir(), '.claude');
  const stateFile = path.join(claudeDir, 'straznik-sesji.json');
  const env = cleanEnv();
  const now = Date.now();
  const run = (cmd, args) => execFileSync(cmd, args, { env, encoding: 'utf8', timeout: 60e3, stdio: ['ignore', 'pipe', 'pipe'] });
  const ok = (cmd, args) => { try { run(cmd, args); return true; } catch { return false; } };

  // `claude auth status` kończy się kodem 1, gdy wylogowany, ale JSON i tak wypisuje.
  let authRaw;
  try { authRaw = run('claude', ['auth', 'status']); } catch (e) { authRaw = e.stdout || ''; }
  let auth;
  try { auth = JSON.parse(authRaw); } catch { throw new Error('`claude auth status` nie zwrócił JSON-a'); }

  const creds = readJson(path.join(claudeDir, '.credentials.json'));
  const sessionsDir = path.join(claudeDir, 'sessions');
  const session = (fs.existsSync(sessionsDir) ? fs.readdirSync(sessionsDir) : [])
    .filter((f) => /^\d+\.json$/.test(f))
    .map((f) => readJson(path.join(sessionsDir, f)))
    .find((s) => s && String(s.tmux || '').startsWith(`${name}:`) && fs.existsSync(`/proc/${s.pid}`)) || null;

  const saved = readJson(stateFile) || {};
  const result = decide({
    loggedIn: auth.loggedIn === true && auth.authMethod === 'claude.ai',
    loginEndsAt: creds?.claudeAiOauth?.refreshTokenExpiresAt || null,
    tmuxAlive: ok('tmux', ['has-session', '-t', `=${name}`]),
    session,
    now,
  }, saved);

  console.log(`${name}: ${result.info} → ${result.action}`);
  if (dryRun) { if (result.alarm) console.log(`alarm: ${result.alarm.text}`); return; }

  const alarms = saved.alarms || {};
  const alarmNow = shouldAlarm(result.alarm, alarms, now);
  if (alarmNow) alarms[result.alarm.key] = now;
  fs.writeFileSync(stateFile, JSON.stringify({ ...result.state, alarms }, null, 2));

  if (result.action === 'restart') run('tmux', ['kill-session', '-t', `=${name}`]);
  if (result.action !== 'none') {
    const inner = buildInner('new', name, { vaultPath, skipPermissions: isSkipPermissions(process.env) });
    // Własny scope: serwer tmux odpalony wprost z Pulsa ginąłby przy każdym jego restarcie.
    if (!ok('systemd-run', ['--user', '--scope', '--quiet', 'bash', '-c', inner])
      && !ok('tmux', ['has-session', '-t', `=${name}`])) run('bash', ['-c', inner]);
    console.log('postawiłem nową sesję');
  }

  if (alarmNow) { console.error(result.alarm.text); process.exitCode = 1; }
}

if (require.main === module) {
  try { main(process.argv); } catch (err) { console.error(`Strażnik sesji padł: ${err.message}`); process.exitCode = 1; }
}

module.exports = { decide, shouldAlarm };
