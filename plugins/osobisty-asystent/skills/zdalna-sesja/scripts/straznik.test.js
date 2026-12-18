'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { decide, shouldAlarm } = require('./straznik');

const DAY = 864e5;
const now = 100 * DAY;
const base = { loggedIn: true, loginEndsAt: now + 20 * DAY, tmuxAlive: true, session: { bridgeSessionId: 'x', status: 'idle' }, now };
const off = { bridgeSessionId: null, status: 'idle' };

test('połączona — nic nie robi i zeruje liczniki', () => {
  const r = decide(base, { misses: 1, restarts: 2 });
  assert.equal(r.action, 'none');
  assert.equal(r.alarm, null);
  assert.deepEqual([r.state.misses, r.state.restarts], [0, 0]);
});
test('brak sesji — stawia od razu', () => {
  assert.equal(decide({ ...base, tmuxAlive: false, session: null }, {}).action, 'start');
});
test('rozłączona — restart dopiero za drugim razem', () => {
  const first = decide({ ...base, session: off }, {});
  assert.equal(first.action, 'none');
  assert.equal(decide({ ...base, session: off }, first.state).action, 'restart');
});
test('rozłączona, ale pracuje — nie ubija', () => {
  assert.equal(decide({ ...base, session: { ...off, status: 'busy' } }, { misses: 5 }).action, 'none');
});
test('rozłączona na okienku z pytaniem — wymienia', () => {
  assert.equal(decide({ ...base, session: { ...off, status: 'waiting' } }, { misses: 1 }).action, 'restart');
});
test('nieznany format pliku — alarm, bez ubijania', () => {
  const r = decide({ ...base, session: { status: 'idle' } }, { misses: 1 });
  assert.equal(r.action, 'none');
  assert.equal(r.alarm.key, 'unknown');
});
test('wylogowany — alarm, bez stawiania sesji', () => {
  const r = decide({ ...base, loggedIn: false, tmuxAlive: false }, {});
  assert.equal(r.action, 'none');
  assert.equal(r.alarm.key, 'login');
});
test('logowanie kończy się za 2 dni — ostrzeżenie', () => {
  assert.equal(decide({ ...base, loginEndsAt: now + 2 * DAY }, {}).alarm.key, 'login-soon');
});
test('po 3 nieudanych próbach najwyżej jedna na godzinę', () => {
  const input = { ...base, tmuxAlive: false, session: null };
  assert.equal(decide(input, { restarts: 3, lastRestartAt: now - 60e3 }).action, 'none');
  const r = decide(input, { restarts: 3, lastRestartAt: now - 2 * 3600e3 });
  assert.equal(r.action, 'start');
  assert.equal(r.alarm.key, 'restarts');
});
test('alarm najwyżej raz na dobę', () => {
  assert.equal(shouldAlarm({ key: 'a' }, {}, now), true);
  assert.equal(shouldAlarm({ key: 'a' }, { a: now - DAY / 2 }, now), false);
  assert.equal(shouldAlarm(null, {}, now), false);
});
