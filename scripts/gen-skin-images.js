#!/usr/bin/env node
/* Generate RGB565 skin assets for SiFli's native LVGL image path. */
const path = require('path');
const { spawnSync } = require('child_process');

const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const generator = path.join(__dirname, 'gen-skin-rgb565.py');
const result = spawnSync(python, [generator], { stdio: 'inherit' });
if (result.error) {
  console.error(`Failed to run ${python}: ${result.error.message}`);
  console.error('Set PYTHON to an interpreter with Pillow installed.');
  process.exit(1);
}
process.exit(result.status === null ? 1 : result.status);
