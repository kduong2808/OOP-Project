export class HeatPlate {
  constructor(size, { top, right, bottom, left }) {
    const edges = [top, right, bottom, left];
    if (!Number.isInteger(size) || size < 2 || size > 32 ||
        !edges.every(value => Number.isFinite(value) && value >= 0 && value <= 120)) {
      throw new RangeError('Cạnh phải từ 0 đến 120 °C và lưới có từ 2 đến 32 nút mỗi chiều.');
    }
    this.size = size;
    this.edges = { top, right, bottom, left };
    this.b = new Float64Array(this.n);
    for (let pos = 0; pos < size; pos++) {
      this.b[pos] += top;
      this.b[(size - 1) * size + pos] += bottom;
      this.b[pos * size] += left;
      this.b[pos * size + size - 1] += right;
    }
  }

  get n() { return this.size ** 2; }

  apply(values) {
    const { size } = this;
    if (values.length !== this.n) throw new RangeError('Vector nhiệt độ không khớp với lưới.');
    return values.map((value, i) => {
      const col = i % size;
      return 4 * value -
        (i >= size ? values[i - size] : 0) -
        (i < this.n - size ? values[i + size] : 0) -
        (col > 0 ? values[i - 1] : 0) -
        (col < size - 1 ? values[i + 1] : 0);
    });
  }
}
