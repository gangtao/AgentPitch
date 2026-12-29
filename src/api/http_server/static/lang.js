// lang.js: the texts of the interface in the reader's language (issue #321).
//
// A language is one file, static/lang/<code>.json: key → text. English is the
// source, and what a language does not have is shown in English.
//
//   t('list.back')                       the text
//   t('league.day', { n: 3, of: 38 })    "Matchday {n} of {of}"
//   t('list.matches', { n: 1 })          {"one": "{n} match", "other": "{n} matches"}, by the number n
//
// In HTML: data-t="key" for the text of an element, data-t-title, data-t-aria-label
// and data-t-placeholder for its attributes. Texts have no <, >, & or " in them, so
// they can stand in HTML; what is put into {…} has to be escaped there as usual.
//
// AP_LANGUAGES holds the files, AP_NAMES the translated names of installed tactics
// packs. The server writes both into /lang/packs.js, an exported replay carries them.
// tools/match-viewer.html contains an exact copy of this file (tools/languages.py).
(function (root) {
  'use strict';
  const LANGUAGES = root.AP_LANGUAGES || { en: {} };
  const KEY = 'agentpitch.language';
  let names = root.AP_NAMES || {};

  const wished = () => (root.navigator && (root.navigator.languages || [root.navigator.language])) || [];
  const stored = () => { try { return root.localStorage.getItem(KEY); } catch { return null; } };
  const base = (tag) => String(tag || '').toLowerCase().split('-')[0];

  // What was chosen; otherwise the first language of the browser that there is a file for.
  let code = [stored(), ...wished().map(base), 'en'].find((c) => c && LANGUAGES[c]) || 'en';

  function form(text, values) {
    if (typeof text === 'string') return text;
    const kind = root.Intl && root.Intl.PluralRules ? new root.Intl.PluralRules(code).select(values.n) : values.n === 1 ? 'one' : 'other';
    return text[kind] || text.other;
  }

  const has = (key) => LANGUAGES[code]?.[key] !== undefined || LANGUAGES.en[key] !== undefined;

  function t(key, values = {}) {
    const text = LANGUAGES[code]?.[key] ?? LANGUAGES.en[key];
    if (text === undefined) { root.console?.error(`[lang] no text "${key}"`); return ''; }
    return form(text, values).replace(/\{(\w+)\}/g, (_, name) => values[name] ?? '');
  }

  /** The text of `key`, or `fallback` when no file has it: for what the server names by id. */
  const or = (key, fallback, values) => (has(key) ? t(key, values) : fallback);

  /** A message of the server: { detail, code, values }. Without a known code, `detail` as it is. */
  function message(said) {
    if (said === null || said === undefined) return '';
    if (Array.isArray(said)) return said.map(message).join(t('list.semicolon'));
    if (typeof said !== 'object') return String(said);
    const key = `api.${said.code}`;
    if (!said.code || !has(key)) return message(said.detail ?? said.msg ?? said.text);
    return t(key, Object.fromEntries(Object.entries(said.values || {}).map(([name, value]) => [name, message(value)])));
  }

  /** The language for dates and numbers: the reader's own variant ("en-CA") if it fits. */
  const locale = () => wished().find((tag) => base(tag) === code) || or('language.locale', 'en-GB');

  // ── Names from tactics packs; without a translation the original ──
  const own = () => names[code] || {};
  const text = (original) => own().texts?.[original] ?? original;
  function team(original) {
    const teams = own().teams || {};
    if (teams[original]) return teams[original];
    const [, name, rest] = /^(.*) (\(.*\))$/.exec(original || '') || [];   // "Red Lions (press)": other tactics
    return teams[name] ? `${teams[name]} ${rest}` : original;
  }
  const player = (original, teamName) => own().players?.[String(teamName ?? '').replace(/ \(.*\)$/, '')]?.[original] ?? original;
  /** { name, description, notes } of a strategy that came with a pack; empty without a translation. */
  const strategy = (name) => own().strategies?.[name] || {};

  /** Put the texts into the elements that name one. */
  function apply(from = root.document) {
    if (!from) return;
    if (from === root.document) from.documentElement.lang = or('language.locale', code);
    for (const el of from.querySelectorAll('[data-t]')) el.textContent = t(el.dataset.t);
    for (const attribute of ['title', 'aria-label', 'placeholder']) {
      for (const el of from.querySelectorAll(`[data-t-${attribute}]`)) el.setAttribute(attribute, t(el.getAttribute(`data-t-${attribute}`)));
    }
  }

  /** Remember a language. The caller draws the page again. */
  function choose(wanted) {
    if (!LANGUAGES[wanted]) return;
    code = wanted;
    try { root.localStorage.setItem(KEY, wanted); } catch { /* private mode */ }
  }

  root.t = t;
  root.Lang = {
    apply, choose, has, locale, message, or, player, strategy, team, text,
    get code() { return code; },
    /** [code, name in its own language] of every language there is. */
    all: () => Object.entries(LANGUAGES).map(([c, texts]) => [c, texts['language.name'] || c]),
    setNames: (translated) => { names = translated || {}; },
  };
  if (root.document?.body) apply();
}(typeof window === 'undefined' ? globalThis : window));
