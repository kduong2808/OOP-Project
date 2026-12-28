# Cố ý sửa sai mười hai chỗ, mỗi lần một chỗ, trên bản sao tạm rồi chạy bộ kiểm thử. Không đụng tới mã gốc.
# Chạy từ thư mục gốc của dự án: python <đường dẫn>/kiem_tra_cay_loi.py
import shutil,subprocess,sys,os,tempfile,concurrent.futures as cf
sys.stdout.reconfigure(encoding='utf-8')
root=os.path.abspath('.'); W='sites/matrixlab-web/'
M=[('sqrt(n) bug',W+'dist/python/sparse_engine.py','stable_norm(a.data) * math.sqrt(PROBES)','stable_norm(a.data) * math.sqrt(PROBES * a.shape[1])',['python',W+'test_contract.py']),
('QR singular check',W+'dist/python/direct_solvers.py','<= tolerance','< -1',['python',W+'test_contract.py']),
('CG beta',W+'dist/python/iterative_solvers.py','(updated / squared)','(squared / updated)',['python',W+'test_contract.py']),
('zero rhs',W+'dist/lab/solver.js','norm(this.r)||1','norm(this.r)',['node','--test',W+'test_lab.mjs']),
('limit off by one',W+'dist/lab/solver.js','this.history.length-1>=','this.history.length>=',['node','--test',W+'test_lab.mjs']),
('seed lost',W+'dist/lab/experiment.js','this.seed=seed;','this.seed=42;',['node','--test',W+'test_lab.mjs']),
('code table',"matrixlab/core.py","'BUDGET_EXCEEDED': ('resource', True)","'BUDGET_EXCEEDED': ('resource', False)",['python',W+'test_contract.py']),
('runner no catch',W+'dist/python/solver_contract.py','except (ValueError, FloatingPointError) as error','except FloatingPointError as error',['python',W+'test_contract.py']),
('problem not copied',W+'dist/python/solver_contract.py','self.a, self.b = a.copy(), b.copy()','self.a, self.b = a, b',['python',W+'test_contract.py']),
('swap sign',W+'dist/python/algorithms.py','(len(self._order) - cycles)','cycles',['python',W+'test_units.py']),
('rank threshold',W+'dist/python/jacobi.py','relative > np.finfo(float).eps','relative >= np.finfo(float).eps',['python',W+'test_units.py']),
('coordinate bound',W+'dist/python/matrix_files.py','0 <= j < n','0 <= j <= n',['python',W+'test_units.py'])]
def go(k):
    name,f,a,b,cmd=M[k]; d=f'{TMP}/{k}'
    shutil.copytree(root,d,ignore=shutil.ignore_patterns('reviewed','docs','*.zip','*.png','*.webp','supabase'))
    s=open(d+'/'+f,encoding='utf-8',newline='').read(); assert s.count(a)==1,(name,s.count(a))
    open(d+'/'+f,'w',encoding='utf-8',newline='').write(s.replace(a,b))
    r=subprocess.run(cmd,cwd=d,capture_output=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},timeout=100)
    out=(r.stdout+r.stderr).decode('utf-8','replace'); import re
    bad=sorted(set(re.findall(r'^(?:FAIL|ERROR): (test_\w+)',out,re.M)+re.findall(r'^\s*✖ ([A-Z]\d\d)',out,re.M)+re.findall(r'^not ok \d+ - ([A-Z]\d\d)',out,re.M)))
    return f'{name}: {"caught" if r.returncode else "MISSED"} {bad}'
with tempfile.TemporaryDirectory() as TMP, cf.ThreadPoolExecutor(4) as ex: print(*ex.map(go,range(len(M))),sep='\n')
