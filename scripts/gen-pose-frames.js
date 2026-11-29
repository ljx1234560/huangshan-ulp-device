#!/usr/bin/env node
/* Generate native RGB565 pose assets for the current SiFli display path. */
const path = require('path');
const { spawnSync } = require('child_process');

const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const generator = path.join(__dirname, 'gen-pose-rgb565.py');
const result = spawnSync(python, [generator], { stdio: 'inherit' });
if (result.error) {
  console.error(`Failed to run ${python}: ${result.error.message}`);
  console.error('Set PYTHON to an interpreter with Pillow installed.');
  process.exit(1);
}
process.exit(result.status === null ? 1 : result.status);
