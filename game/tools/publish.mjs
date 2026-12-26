// Puts game/dist on the branch gh-pages of origin as a single commit without history, so old builds do not pile up.
// Uses its own temporary index: neither the checkout nor the staging area is touched.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const dist = resolve(import.meta.dirname, '../dist'), temp = mkdtempSync(join(tmpdir(), 'pages-'));
if (!existsSync(join(dist, 'kit.pack'))) throw new Error('game/dist is missing or incomplete: npm run build');
const git = (...args) => execFileSync('git', args, { cwd: dist, encoding: 'utf8', env: { ...process.env, GIT_INDEX_FILE: join(temp, 'index') } }).trim();
try {
  const dir = resolve(git('rev-parse', '--absolute-git-dir'));
  git(`--git-dir=${dir}`, `--work-tree=${dist}`, 'add', '--all', '--force', '.');
  const commit = git('commit-tree', git('write-tree'), '-m', `Build of ${git('rev-parse', '--short', 'HEAD')}`);
  console.log(git('ls-tree', '-r', '--name-only', commit));
  git('push', '--force', 'origin', `${commit}:refs/heads/gh-pages`);
  console.log('pushed', commit.slice(0, 7), 'to gh-pages');
} finally { rmSync(temp, { recursive: true }); }
