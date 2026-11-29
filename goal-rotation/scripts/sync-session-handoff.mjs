import { access, mkdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { dirname, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';

const source = new URL('../plugins/goal-rotation/skills/session-handoff/', import.meta.url);
const generated = '<!-- Đồng bộ từ claude-plugins: goal-rotation/plugins/goal-rotation/skills/session-handoff. Sửa ở nguồn đó. -->';
const files = ['SKILL.md', 'references/template.md'];

async function expectedFiles() {
  return Promise.all(files.map(async file => {
    const contents = await readFile(new URL(file, source), 'utf8');
    if (file !== 'SKILL.md') return [file, `${generated}\n${contents}`];
    const frontmatter = /^---\n[\s\S]+?\n---\n/u;
    if (!frontmatter.test(contents)) throw new Error('SKILL.md nguồn thiếu frontmatter.');
    return [file, contents.replace(frontmatter, block => `${block}\n${generated}\n`)];
  }));
}

async function previousFile(path) {
  try {
    return await readFile(path, 'utf8');
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    return null;
  }
}

async function publish(path, contents) {
  const temporary = `${path}.${randomUUID()}.tmp`;
  await mkdir(dirname(path), { recursive: true });
  try {
    await writeFile(temporary, contents, { flag: 'wx' });
    await rename(temporary, path);
  } finally {
    await rm(temporary, { force: true });
  }
}

async function main() {
  const { values } = parseArgs({ options: {
    'codex-root': { type: 'string' },
    'project-root': { type: 'string' },
    check: { type: 'boolean' },
  } });
  if (!values['codex-root'] || !values['project-root']) {
    throw new Error('Chạy node scripts/sync-session-handoff.mjs --codex-root <checkout> --project-root <checkout> [--check]');
  }
  const codexPlugin = resolve(values['codex-root'], 'goal-rotation/plugins/goal-rotation');
  const projectSkill = resolve(values['project-root'], '.claude/skills/session-handoff');
  const manifest = JSON.parse(await readFile(join(codexPlugin, '.codex-plugin/plugin.json'), 'utf8'));
  if (manifest.name !== 'goal-rotation') throw new Error('Sai gói Codex đích.');
  await access(join(projectSkill, 'scripts/goal-workflow.mjs'));

  const expected = await expectedFiles();
  const drift = [];
  for (const target of [join(codexPlugin, 'skills/session-handoff'), projectSkill]) {
    for (const [file, contents] of expected) {
      const path = join(target, file);
      if (await previousFile(path) === contents) continue;
      if (values.check) drift.push(path);
      else await publish(path, contents);
    }
  }
  if (drift.length) throw new Error(`Cần đồng bộ ${drift.length} tệp:\n${drift.join('\n')}`);
  console.log('Hai bản session-handoff khớp nguồn Claude.');
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
