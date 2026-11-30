import assert from 'node:assert/strict';
import { MatrixEditor } from './dist/editor.js';

function editor(values = [['9']]) {
  const instance = Object.create(MatrixEditor.prototype);
  instance.operand = 'B';
  instance.mode = 'grid';
  instance.buildGrid = (rows, columns, cells) => {
    instance.cells = cells.map(line => line.map(value => ({value, focus() {}})));
  };
  instance.buildGrid(1, 1, values);
  instance.draft = () => ({cells: instance.cells.map(line => line.map(cell => cell.value))});
  instance.services = {
    request: async (_, {source}) => ({shape: [source.split('\n').length, source.split('\n')[0].split(' ').length]}),
    clearError() {}, changed() {}, toast() {}
  };
  return instance;
}

const target = editor();
await target.pasteCells('1\t2\r\n3\t4\r\n', 0, 1);
assert.deepEqual(target.draft().cells, [['9', '1', '2'], ['0', '3', '4']]);
await target.pasteCells('5\t\n6\t7', 0, 0);
assert.deepEqual(target.draft().cells, [['5', '0', '2'], ['6', '7', '4']]);
const before = target.draft();
await assert.rejects(target.pasteCells('1\t2\n3', 0, 0), /cùng số cột/);
await assert.rejects(target.pasteCells('1\t2', 0, 15), /16 × 16/);
assert.deepEqual(target.draft(), before);
target.services.request = async () => { throw new Error('Invalid number'); };
await assert.rejects(target.pasteCells('bad\t2', 0, 0), /Invalid number/);
assert.deepEqual(target.draft(), before);
target.services.request = async () => ({shape: [1, 3]});
await assert.rejects(target.pasteCells('1 2\t3', 0, 0), /một số/);
assert.deepEqual(target.draft(), before);
target.services.request = async () => {
  target.cells[0][0].value = 'changed';
  return {shape: [1, 2]};
};
await assert.rejects(target.pasteCells('1\t2', 0, 0), /đã thay đổi/);
assert.equal(target.cells[0][0].value, 'changed');
console.log('Passed: paste placement, expansion, blank cells, CRLF, ragged rows, size limit, parser errors, cell shape and concurrent edits.');
