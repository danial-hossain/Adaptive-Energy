import assert from 'node:assert/strict';
import test from 'node:test';
import { hasDemoVideo } from './site.js';

test('hides the demo-video link while its configured URL is a placeholder', () => {
  assert.equal(hasDemoVideo(), false);
});
