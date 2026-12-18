#!/usr/bin/env node
// SessionStart hook — sygnalizuje oczekujący plik pending z propozycjami reflecta
// (_reflect-pending.json z raportem HTML; stary format _reflect-pending.md jako fallback).
//
// Raz na start sesji (nie spam per-prompt). Bez osobnego warunku „czy to vault" — plik pending
// tworzy tylko /reflect w vaultach Personal OS, więc w projektach kodowych
// ich nie ma i hook milczy. Nie blokuje sesji.

const fs = require('fs');
const path = require('path');

const projectDir = process.env.CLAUDE_PROJECT_DIR || process.cwd();
const claudeDir = path.join(projectDir, '.claude');
const rulesDir = path.join(claudeDir, 'rules');

// Reflect pending żyje w .claude/ (NIE rules/ — rules auto-loaduje się do kontekstu);
// stara ścieżka w rules/ zostaje jako fallback dla plików sprzed migracji.
const jsonPath = path.join(claudeDir, '_reflect-pending.json');
const watched = [
  {
    paths: [jsonPath],
    count: (content) => (JSON.parse(content).propozycje || []).length,
    message: (count) =>
      `[Reflect] Masz ${count} oczekujących propozycji kalibracji. Gdy będzie dobry moment ` +
      `(nie przerywaj bieżącego zadania), zaproponuj userowi przegląd raportu ` +
      `(open .claude/_reflect-raport.html): klika „Biorę / Nie biorę”, kopiuje komendę ` +
      `z paska na dole i wkleja /reflect apply z numerami.`,
  },
  {
    paths: [path.join(claudeDir, '_reflect-pending.md'), path.join(rulesDir, '_reflect-pending.md')],
    count: (content) => (content.match(/^## /gm) || []).length,
    message: (count, p) =>
      `[Reflect] Masz ${count} oczekujących propozycji kalibracji w ` +
      `${path.relative(projectDir, p)}. Gdy będzie dobry moment (nie przerywaj ` +
      `bieżącego zadania), zaproponuj userowi przegląd — zaznacza checkboxy, ` +
      `potem /reflect apply nanosi zaznaczone i kasuje plik.`,
  },
];

try {
  const notes = [];
  for (const { paths, count: countOf, message } of watched) {
    const p = paths.find((cand) => fs.existsSync(cand));
    if (!p) continue;
    const count = countOf(fs.readFileSync(p, 'utf8'));
    if (count > 0) { notes.push(message(count, p)); break; }
  }
  if (notes.length > 0) {
    process.stdout.write(JSON.stringify({
      hookSpecificOutput: {
        hookEventName: 'SessionStart',
        additionalContext: notes.join('\n'),
      },
    }));
  }
} catch (err) {
  process.stderr.write(`reflect-pending-notify: ${err.message}\n`);
}
