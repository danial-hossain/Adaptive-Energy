import test from 'node:test';
import assert from 'node:assert/strict';
import { sourcePolicy, validateUploadFile } from './dataPolicy.js';

test('uploaded sources use their own analysis and reference pages stay separate', () => {
  for (const route of ['/energy', '/battery', '/explorer']) assert.equal(sourcePolicy('upload-id', route), 'analysis');
  assert.equal(sourcePolicy('upload-id', '/'), 'standard');
  for (const route of ['/forecasting', '/adaptive', '/assistant']) assert.equal(sourcePolicy('upload-id', route), 'unsupported');
  for (const route of ['/docs', '/research', '/comparison', '/risk']) assert.equal(sourcePolicy('upload-id', route), 'standard');
  assert.equal(sourcePolicy('none', '/'), 'standard');
  assert.equal(sourcePolicy('none', '/overview'), 'standard');
  for (const route of ['/forecasting', '/adaptive', '/assistant']) assert.equal(sourcePolicy('none', route), 'standard');
  assert.equal(sourcePolicy('campus', '/forecasting'), 'standard');
  assert.equal(sourcePolicy('upload-id', '/data'), 'standard');
  assert.equal(sourcePolicy('none', '/docs'), 'standard');
});
test('file selection accepts supported formats and enforces size restrictions', () => {
  assert.equal(validateUploadFile({ name: 'power.CSV', size: 50 }), null);
  assert.equal(validateUploadFile({ name: 'power.xlsx', size: 50 }), null);
  assert.equal(validateUploadFile({ name: 'power.JSON', size: 50 }), null);
  assert.match(validateUploadFile({ name: 'power.txt', size: 50 }), /CSV, XLSX, or JSON/);
  assert.match(validateUploadFile({ name: 'power.csv', size: 0 }), /empty/);
  assert.match(validateUploadFile({ name: 'power.csv', size: 10485761 }), /10 MiB/);
});
