// Ghi sáu hệ mẫu của phòng thí nghiệm CG/SD (seed 42) ra tệp phiên và chép tệp cấu hình.
// Chạy từ thư mục gốc của dự án: node data/tao_he_mau.mjs
import {createRequire} from 'node:module';
import {copyFileSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const lab = join(here, '..', 'sites', 'matrixlab-web', 'dist', 'lab');
const require = createRequire(import.meta.url);
const {ExperimentConfig, LinearExperiment} = require(join(lab, 'experiment.js'));

const names = ['1_don_vi', '2_ba_duong_cheo', '3_nghiem_xen_dau', '4_poisson', '5_ve_phai_bang_0', '6_he_thua_512_an'];
const config = ExperimentConfig.parse(readFileSync(join(lab, 'config.json'), 'utf8'));
mkdirSync(join(here, 'he_mau'), {recursive: true});
mkdirSync(join(here, 'cau_hinh'), {recursive: true});
copyFileSync(join(lab, 'config.json'), join(here, 'cau_hinh', 'config.json'));
config.presets.forEach((preset, i) => {
  const system = new LinearExperiment(config.with({preset})).createSystem();
  writeFileSync(join(here, 'he_mau', names[i] + '.matrixlab'), JSON.stringify(system.desktopSession()));
  writeFileSync(join(here, 'he_mau', names[i] + '_nghiem_chuan.csv'), Array.from(system.exact).join('\n') + '\n');
});
console.log(`Đã ghi ${config.presets.length} hệ mẫu và tệp cấu hình.`);
