export class MatrixEditor {
  constructor(host, operand, services) {
    this.operand = operand;
    this.services = services;
    this.prefix = operand === 'A' ? '' : 'b-';
    this.mode = 'grid';
    this.cells = [];
    const template = document.getElementById('matrix-editor-template');
    const content = template.content.cloneNode(true);
    for (const element of content.querySelectorAll('[id], [for], [aria-controls], [aria-labelledby]')) {
      for (const attribute of ['id', 'for', 'aria-controls', 'aria-labelledby']) {
        if (element.hasAttribute(attribute)) {
          element.setAttribute(attribute, this.prefix + element.getAttribute(attribute));
        }
      }
    }
    content.querySelector('.matrix-identity label').textContent = `Tên ${operand}`;
    content.querySelector('.input-tabs').setAttribute('aria-label', `Cách nhập ma trận ${operand}`);
    content.querySelector('.sr-only').textContent = `Dữ liệu ma trận ${operand}`;
    content.querySelector('.export-input label').textContent = `Xuất đầu vào ${operand}`;
    content.querySelector('.export-input button').setAttribute('aria-label', `Tải ma trận ${operand}`);
    host.append(content);
    this.bindEvents();
  }

  field(id) {
    return document.getElementById(this.prefix + id);
  }

  buildGrid(rows, columns, values = []) {
    const grid = this.field('matrix-grid');
    grid.replaceChildren();
    grid.style.gridTemplateColumns = `20px repeat(${columns}, minmax(56px, 1fr))`;
    const addIndex = value => {
      const label = document.createElement('span');
      label.className = 'grid-index';
      label.textContent = value;
      grid.append(label);
    };
    addIndex('');
    for (let col = 1; col <= columns; col++) addIndex(col);
    this.cells = Array.from({length: rows}, (_, row) => {
      addIndex(row + 1);
      return Array.from({length: columns}, (_, col) => {
        const input = document.createElement('input');
        input.value = values[row]?.[col] ?? '0';
        input.setAttribute('aria-label', `${this.operand} hàng ${row + 1} cột ${col + 1}`);
        input.spellcheck = false;
        input.autocomplete = 'off';
        input.addEventListener('input', () => {
          input.removeAttribute('aria-invalid');
          input.removeAttribute('aria-describedby');
          this.edited();
        });
        input.addEventListener('keydown', event => {
          if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey) return;
          let target;
          if (event.key === 'Enter') {
            const index = row * columns + col + (event.shiftKey ? -1 : 1);
            target = this.cells[Math.floor(index / columns)]?.[index % columns];
            event.preventDefault();
          } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
            const offset = event.key === 'ArrowUp' ? -1 : 1;
            target = this.cells[row + offset]?.[col];
          }
          if (!target) return;
          event.preventDefault();
          target.focus();
          target.select();
        });
        input.addEventListener('focusout', () => this.validateCell(input, row, col));
        input.addEventListener('paste', event => {
          const text = event.clipboardData?.getData('text/plain');
          if (!text || !/[\t\r\n]/.test(text)) return;
          event.preventDefault();
          this.pasteCells(text, row, col).catch(error =>
            this.services.showError(error.message, undefined, this));
        });
        grid.append(input);
        return input;
      });
    });
    this.field('rows').value = rows;
    this.field('columns').value = columns;
  }

  async pasteCells(text, row, col) {
    const lines = text.replace(/\r\n?/g, '\n').replace(/\n+$/, '').split('\n');
    const block = lines.map(line => line.split('\t').map(value => value.trim() || '0'));
    const width = block[0].length;
    if (block.some(line => line.length !== width)) {
      throw new Error('Vùng dán cần có cùng số cột trên mỗi hàng.');
    }
    if (row + block.length > 16 || col + width > 16) {
      throw new Error('Vùng dán vượt bảng 16 × 16. Dùng nút Dán để nhập toàn bộ ma trận lớn.');
    }
    // Validate through the existing parser; keep the current draft intact on errors.
    const before = JSON.stringify(this.draft());
    const parsed = await this.services.request('parse', {
      name: this.operand, source: block.map(line => line.join(' ')).join('\n'), sparse: false
    });
    if (parsed.shape[0] !== block.length || parsed.shape[1] !== width) {
      throw new Error('Mỗi ô trong vùng dán chỉ được chứa một số.');
    }
    if (JSON.stringify(this.draft()) !== before) {
      throw new Error('Dữ liệu đã thay đổi trong lúc xử lý. Hãy dán lại.');
    }
    const rows = Math.max(this.cells.length, row + block.length);
    const columns = Math.max(this.cells[0].length, col + width);
    const values = Array.from({length: rows}, (_, i) =>
      Array.from({length: columns}, (_, j) => this.cells[i]?.[j]?.value ?? '0'));
    block.forEach((line, i) => line.forEach((value, j) => { values[row + i][col + j] = value; }));
    this.buildGrid(rows, columns, values);
    this.services.clearError();
    this.edited();
    this.cells[row][col].focus();
    this.services.toast(`Đã dán ${block.length} hàng × ${width} cột vào ${this.operand}.`);
  }

  async validateCell(input, row, col) {
    if (!this.services.canValidate()) return;
    const value = input.value;
    try {
      const parsed = await this.services.request('parse', {
        name: this.operand,
        source: value.trim() || '0',
        sparse: false
      });
      if (parsed.shape[0] !== 1 || parsed.shape[1] !== 1) throw new Error();
    } catch {
      if (input.value !== value || !input.isConnected) return;
      const message = `Ô (${row + 1}, ${col + 1}) cần một số hữu hạn, ví dụ 2.5 hoặc 1+2j.`;
      this.services.showError(message, input, this, {focus: false});
    }
  }

  draft() {
    const name = this.field('matrix-name').value;
    if (this.mode === 'raw') {
      return {name, source: this.field('raw-input').value,
        sparse: this.field('sparse-mode').checked, raw: true};
    }
    const cells = this.cells.map(row => row.map(input => input.value));
    const source = cells.map(row => row.map(value => value.trim() || '0').join(' ')).join('\n');
    return {name, source, sparse: false, raw: false, cells};
  }

  record() {
    const {name, source, sparse, cells} = this.draft();
    const trimmed = name.trim();
    if (trimmed.length < 1 || trimmed.length > 64) {
      throw new Error(`Tên ma trận ${this.operand} cần từ 1 đến 64 ký tự.`);
    }
    for (const [row, values] of (cells ?? []).entries()) {
      const col = values.findIndex(value => /[\s,]/.test(value.trim()));
      if (col !== -1) throw new Error(`${this.operand}: Ô (${row + 1}, ${col + 1}) chỉ nhận một số.`);
    }
    return {name: trimmed, source, sparse};
  }

  setMode(mode) {
    this.mode = mode;
    for (const variant of ['grid', 'raw']) {
      const selected = variant === mode;
      const tab = this.field(`${variant}-tab`);
      tab.classList.toggle('selected', selected);
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      this.field(`${variant}-panel`).hidden = !selected;
    }
    for (const id of ['rows', 'columns', 'resize']) this.field(id).disabled = mode === 'raw';
  }

  restore(draft) {
    this.field('matrix-name').value = draft.name;
    this.field('sparse-mode').checked = draft.sparse;
    if (draft.raw) {
      this.field('raw-input').value = draft.source;
    } else {
      this.buildGrid(draft.cells.length, draft.cells[0].length, draft.cells);
    }
    this.setMode(draft.raw ? 'raw' : 'grid');
  }

  load(matrix, {edited = false} = {}) {
    const lines = matrix.sparse ? [] : matrix.source.trim().split(/\r?\n/, 17);
    const values = lines.map(line => line.trim().split(/\s+/, 17));
    const raw = matrix.sparse || values.length > 16 || values[0]?.length > 16;
    this.restore({...matrix, raw, cells: values});
    this.services.clearError();
    if (edited) this.edited();
    else this.services.changed();
  }

  edited() {
    this.services.onEdit?.();
    this.services.changed();
  }

  async resize() {
    const rows = Number(this.field('rows').value);
    const columns = Number(this.field('columns').value);
    if (![rows, columns].every(size => Number.isInteger(size) && size >= 1 && size <= 16)) {
      this.services.showError('Bảng ô nhận từ 1 đến 16 hàng/cột.', this.field('rows'), this);
      return;
    }
    const {cells} = this.draft();
    const discardsValues = cells.some((line, i) => line.some((value, j) =>
      (i >= rows || j >= columns) && value.trim() && !/^[-+]?0(?:\.0*)?$/.test(value.trim())));
    if (discardsValues && !await this.services.confirm('Thu nhỏ sẽ bỏ các ô ngoài kích thước mới. Tiếp tục?')) {
      this.field('rows').value = cells.length;
      this.field('columns').value = cells[0].length;
      return;
    }
    this.buildGrid(rows, columns, cells);
    this.services.clearError();
    this.edited();
  }

  bindEvents() {
    const bind = (id, callback) => this.field(id).addEventListener('click', async () => {
      try {
        await callback();
      } catch (error) {
        this.services.showError(error.message, undefined, this);
      }
    });
    bind('resize', () => this.resize());
    bind('raw-tab', () => {
      if (this.mode === 'raw') return;
      this.field('raw-input').value = this.draft().source;
      this.field('sparse-mode').checked = false;
      this.setMode('raw');
      this.edited();
    });
    bind('grid-tab', async () => {
      if (this.mode === 'grid') return;
      const matrix = await this.services.request('parse', this.record());
      if (matrix.sparse || Math.max(...matrix.shape) > 16) {
        throw new Error('Dùng Văn bản / COO cho ma trận thưa hoặc lớn hơn 16 × 16.');
      }
      this.load(matrix, {edited: true});
    });
    bind('paste-matrix', async () => {
      const text = await this.services.clipboard();
      if (!text) return;
      const newline = text.indexOf('\n');
      const marked = newline >= 0 && text.slice(0, newline).trim() === '# MatrixLab COO';
      const matrix = await this.services.request('parse', {
        name: this.field('matrix-name').value.trim() || this.operand,
        source: marked ? text.slice(newline + 1) : text,
        sparse: marked || (this.mode === 'raw' && this.field('sparse-mode').checked)
      });
      this.load(matrix, {edited: true});
      this.services.toast(`Đã dán ma trận ${this.operand}.`);
    });
    bind('random-matrix', () => {
      const rows = this.mode === 'grid' ? this.cells.length : 3;
      const columns = this.mode === 'grid' ? this.cells[0].length : (this.operand === 'A' ? 3 : 1);
      const values = Array.from({length: rows}, () => Array.from({length: columns},
        () => String(Math.floor(Math.random() * 11) - 5)));
      this.buildGrid(rows, columns, values);
      this.setMode('grid');
      this.services.clearError();
      this.edited();
    });
    bind('clear-matrix', async () => {
      if (!await this.services.confirm(`Đặt toàn bộ vùng nhập ${this.operand} về 0?`)) return;
      if (this.mode === 'grid') {
        this.buildGrid(this.cells.length, this.cells[0].length);
      } else {
        const draft = this.draft();
        const parsed = await this.services.request('parse', {...draft, name: this.operand}).catch(() => null);
        const [rows, columns] = parsed?.shape ?? [3, this.operand === 'A' ? 3 : 1];
        this.field('raw-input').value = draft.sparse ? `${rows} ${columns}` :
          Array(rows).fill(Array(columns).fill('0').join(' ')).join('\n');
      }
      this.services.clearError();
      this.edited();
    });
    bind('store-matrix', () => this.services.store(this.record()));
    bind('export-input', async () => {
      const matrix = await this.services.request('parse', this.record());
      await this.services.export(matrix, this.field('export-format').value, this.operand);
    });
    for (const id of ['matrix-name', 'raw-input', 'sparse-mode']) {
      this.field(id).addEventListener('input', () => this.edited());
    }
  }
}
