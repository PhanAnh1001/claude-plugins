---
name: english-names
description: Keep every machine-facing name in English - code identifiers, database tables, columns, enum and status values, stored or exchanged JSON/YAML keys, keys inside user-defined schemas (field and table keys of an extraction template), codes, slugs, file and directory names, env vars, metric and event names, test names - while labels, hints, messages and docs stay in the project language. Never derive a key by transliterating a Vietnamese label. Use when naming anything that a program stores, matches or exchanges, when a model or a user label produces keys, when renaming existing keys, and when reviewing a diff for names. Vietnamese triggers - "đặt tên", "tên trường", "khoá trường", "key", "tên cột", "tên bảng", "tên file", "mã mẫu", "slug", "tiếng Anh".
---

# English names

## Summary

- **Purpose:** names that programs store, match or exchange stay stable, searchable and readable by every
  developer and tool, whatever language the users speak.
- **Rule by audience:**
  - Machines and developers (code, stored keys, codes, repository files and directories): English `snake_case`
    or the language's identifier convention.
  - End users of the product (UI text, messages, names of files they download): the user's configured
    language, or the product's language when there is no setting. Do not rename these to English.
  - Human readers of reports and docs: the language the repo's `AGENTS.md` / `CLAUDE.md` sets.
- **Never:** turn a label into a key by transliteration (`Ngày kiểm tra` -> `ngay_kiem_tra` is wrong;
  `inspection_date` is right).
- **Generated keys:** ask the model or author for an English key, validate `^[a-z][a-z0-9_]*$`, fall back to
  a neutral key (`field_1`), let admins edit it.
- **Exceptions:** data copied from source documents is data, not a name; keep it verbatim.
- **Existing keys holding data:** renaming them is a migration with a mapping, a dry run and user approval
  before writing to a shared database.
- **Contents:** scope (machine-facing, human-facing, source data) -> generating keys -> renaming existing
  keys -> review checklist -> examples -> Social listening.

## 1. Scope

### 1.1 Machine-facing names: English

- Code identifiers: modules, classes, functions, variables, constants, test function names.
- Database: table, column, index and constraint names; enum and status values stored in rows.
- JSON/YAML keys that are stored or sent between components (API payloads, config, events).
- Keys inside user-defined schemas: field keys and table keys of an extraction template, role keys,
  column keys of a table field.
- Codes and slugs: template codes, preset codes, permission codes, feature names.
- File and directory names in the repository and in storage that programs read (kebab-case, or the
  language's convention for source files).
- Environment variables, metric names, event names, log field names.
- Branch names: follow `dev-workflow` `dev-triage` §5 (already English).

### 1.2 Human-facing text: the reader's language

- **End users:** labels, hints, aliases, placeholders and every UI string; error and status messages;
  notification text; names of files users download or export (for example `nhat-ky-he-thong.xlsx` stays as
  is in a Vietnamese product). They follow the user's configured language, or the product's language when
  there is no setting.
- **Models:** the natural-language part of prompts and vocabulary values (synonyms users type) follow the
  language of the documents and users.
- **Report and doc readers:** docs, reports, test descriptions written as sentences (`it("hiện bảng khi…")`)
  follow the language the repo's `AGENTS.md` / `CLAUDE.md` sets. Test function names are identifiers and
  stay English.

A field therefore has two parts: `key: inspection_date` (machine) and `label: Ngày kiểm tra` (human).
Show the label, store and match on the key.

### 1.3 Source data: verbatim

Equipment codes, names, values and headings copied from customer documents are data. Keep them exactly as
written (including Vietnamese text and odd codes); do not translate or rename them.

## 2. Generating keys from a model or a label

1. Ask for both: prompt the model (or the form) for an English `snake_case` key next to the label, e.g.
   `{"key": "inspection_date", "label": "Ngày kiểm tra"}`.
2. Validate the key against `^[a-z][a-z0-9_]*$` and uniqueness inside its scope.
3. If the key is missing, invalid or duplicated, fall back to a neutral generated key (`field_1`,
   `table_1`, `column_2`), never to a transliteration or an accent-stripped label.
4. Let admins edit the key before the schema is saved; once values are stored under it, treat a change as
   a rename (section 3).
5. Name the pattern, the fallback prefix and the length limit as constants in one place.

## 3. Renaming existing non-English keys

Keys that already hold data are renamed by a migration, not by hand edits:

1. Write an explicit old -> new mapping (a file or a constant), reviewed by a person.
2. Dry-run first: count every row and document that would change, print the counts, change nothing.
3. Update every place that stores the key in one change: schema JSON, value rows, role references,
   saved answers or citations, fixtures and test data, docs.
4. Ask the user before writing to a shared database (demo, staging, customer); local test databases are fine.
5. Make the migration idempotent: running it twice changes nothing the second time.

## 4. Review checklist

- [ ] New identifiers, columns, keys, codes and file names are English.
- [ ] Every Vietnamese string is a label, message, prompt text, vocabulary value or doc.
- [ ] Keys produced by a model or a label pass the pattern; the fallback is neutral, not transliterated.
- [ ] Source data copied from documents is unchanged.
- [ ] Renames of keys with data come with mapping, dry run and approval.

Heuristic scan of changed files (a hint only; read each hit, many are false positives such as `ma` inside
English text or source data in fixtures):

```sh
git diff --name-only -z | xargs -0 rg -n -i -w \
  '[a-z0-9_]*(ngay|ten|ma|so_luong|noi_dung|ket_qua|thiet_bi|bien_ban|vat_tu|truong|nhom|tai_lieu|kiem_tra)[a-z0-9_]*'
git diff --name-only | rg -i '(ngay|ten|ma|thiet-bi|bien-ban|vat-tu|tai-lieu|kiem-tra)'
```

The first command finds transliterated words in identifiers and keys; the second checks file names.

## 5. Examples

| Label (human) | Wrong key | Right key |
|---|---|---|
| Ngày kiểm tra | `ngay_kiem_tra` | `inspection_date` |
| Tên thiết bị | `ten_thiet_bi` | `equipment_name` |
| Mã vật tư | `ma_vat_tu` | `material_code` |
| Số lượng | `so_luong` | `quantity` |
| Kết quả | `ket_qua` | `result` |
| Biên bản kiểm tra (mã mẫu) | `bien-ban-kiem-tra` | `inspection-report` |
| (model returned no key) | `truong_moi` | `field_3` |

## Social listening

Sources found on 2026-12-03 through a web search (search-result summaries; the exact wording was not
re-checked page by page):

- [GNU C Intro and Reference: English](https://www.gnu.org/software/c-intro-and-ref/manual/html_node/English.html)
  (accessed 2026-12-03): recommends English identifiers and comments so programmers in many countries can
  maintain the code.
- [EchoAPI: why not to name API parameters in your native language](https://www.echoapi.com/blog/why-you-shouldnt-use-your-native-language-to-name-api-parameters-even-if-its-in-the-latin-alphabet/)
  (accessed 2026-12-03): native-language names in Latin script, without diacritics, become ambiguous and
  hard to decode; supports the no-transliteration rule.
- [DEV Community: other languages than English in code](https://dev.to/xwero/other-languages-than-english-in-code-5181)
  (accessed 2026-12-03): practitioners keep English by default; the accepted exception is domain terms with
  no English equivalent, which here belong in labels and vocabulary, not keys.
- [CodeProject thread "Re Frustration"](https://www.codeproject.com:443/Messages/5923993/Re-Frustration)
  (accessed 2026-12-03): a database filled with badly literal-translated column names; choose English keys
  deliberately and let a person review them.
