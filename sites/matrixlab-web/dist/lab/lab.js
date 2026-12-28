import { downloadFile } from '../file-download.js';
const el=id=>document.getElementById(id);
const labels=['SD','CG'];
function chartColors() {
 const style=getComputedStyle(document.querySelector('.lab'));
 return Object.fromEntries(['ink','surface','line','lab-sd','lab-cg'].map(name=>[name,style.getPropertyValue('--'+name).trim()]));
}
let config=new ExperimentConfig(LAB_CONFIG), runs, timer, rows=[], benchmarkVersion=0;
const table=(header,body)=>'<table><thead><tr>'+header.map(v=>'<th>'+v+'</th>').join('')+'</tr></thead><tbody>'+body.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
function stop(){clearInterval(timer);timer=null;}
function drawSolution(theme){
 const canvas=el('solution'), c=canvas.getContext('2d');
 const series=[runs[0].system.exact,...runs.map(run=>run.x)];
 const limit=Math.max(1,...series.map(values=>Math.max(...values.map(Math.abs))));
 c.fillStyle=theme.surface;c.fillRect(0,0,canvas.width,canvas.height);
 c.font='14px system-ui';c.fillStyle=theme.ink;c.fillText('Giá trị xᵢ',50,20);
 for(let tick=-2;tick<=2;tick++){
  const y=146-50*tick;
  c.strokeStyle=theme.line;c.beginPath();c.moveTo(64,y);c.lineTo(865,y);c.stroke();
  c.fillStyle=theme.ink;c.fillText((tick*limit/2).toFixed(2),5,y+5);
 }
 c.fillText('1',62,267);c.fillText(String(series[0].length),845,267);c.fillText('Chỉ số ẩn i',415,288);
 series.forEach((values,j)=>{
  c.fillStyle=c.strokeStyle=[theme.ink,theme['lab-sd'],theme['lab-cg']][j];c.fillText(['Chuẩn','SD','CG'][j],710+j*60,20);
  c.setLineDash([[],[8,4],[2,3]][j]);c.beginPath();
  values.forEach((v,i)=>{
   const x=64+801*i/Math.max(1,values.length-1), y=146-100*v/limit;
   if(i===0)c.moveTo(x,y);else c.lineTo(x,y);
  });
  c.stroke();
 });
 c.setLineDash([]);
}
function render(){
 const theme=chartColors(), colors=[theme['lab-sd'],theme['lab-cg']];
 drawSolution(theme);
 const cv=el('chart'),c=cv.getContext('2d');
 c.fillStyle=theme.surface;c.fillRect(0,0,cv.width,cv.height);
 const xmax=Math.max(1,...runs.map(run=>run.history.length-1));
 const ymin=Math.min(-2,...runs.flatMap(run=>run.history.map(v=>Math.floor(Math.log10(Math.max(1e-16,v))))));
 const ymax=Math.max(0,...runs.flatMap(run=>run.history.map(v=>Math.ceil(Math.log10(Math.max(1e-16,v))))));
 c.font='14px system-ui';c.fillStyle=theme.ink;c.fillText('log₁₀ phần dư tương đối (sàn hiển thị 10⁻¹⁶)',45,20);c.fillText('Bước lặp',435,295);
 for(let tick=0;tick<=4;tick++){const y=45+tick*50;c.strokeStyle=theme.line;c.beginPath();c.moveTo(50,y);c.lineTo(875,y);c.stroke();c.fillStyle=theme.ink;c.fillText((ymax+(ymin-ymax)*tick/4).toFixed(1),5,y+5);}
 c.fillText('0',47,270);c.fillText(String(xmax),850,270);
 runs.forEach((run,j)=>{
  const legendX=732+66*j;
  c.fillStyle=c.strokeStyle=colors[j];c.setLineDash(j===0?[6,4]:[]);
  c.fillText(labels[j],legendX+22,20);c.beginPath();c.moveTo(legendX,15);c.lineTo(legendX+17,15);c.stroke();
  c.beginPath();run.history.forEach((v,i)=>{const x=50+825*i/xmax,y=45+200*(ymax-Math.log10(Math.max(v,1e-16)))/(ymax-ymin);i?c.lineTo(x,y):c.moveTo(x,y);});c.stroke();
 });
 c.setLineDash([]);
 el('summary').innerHTML=table(['Phương pháp','Bước','Phần dư','Sai số nghiệm','Thời gian (ms)'],runs.map((r,i)=>[labels[i],r.history.length-1,r.history.at(-1).toExponential(3),r.solutionError().toExponential(3),r.ms.toFixed(3)]));
 el('status').textContent=runs.every(r=>r.done)?convergenceSummary(runs[1],runs[0],config.tolerance):(timer?'Đang chạy':'Sẵn sàng chạy từng bước');
}
function reset(){stop();benchmarkVersion++;el('bench').disabled=false;const input=el('seed');if(!input.value||!input.checkValidity()){input.value=config.seed;}
 config=config.with({seed:Number(input.value),preset:config.presets[el('preset').selectedIndex]});
 runs=new LinearExperiment(config).createRuns();
 const s=runs[0].system;
 el('system').textContent='N = '+s.n+' · Đường chéo = '+s.diagonal+' · Hai đường chéo kề = '+s.off+' · Dung sai = '+config.tolerance+' · Tối đa '+config.maxSteps+' bước';
 rows=[];el('benchCsv').disabled=true;el('results').replaceChildren();render();}
function advance(){
 try{
  runs.forEach(r=>r.step());
  if(runs.every(r=>r.done))stop();
  render();
 }catch(error){
  stop();render();el('status').textContent=error.message;
 }
}
function start(){stop();if(!runs.every(r=>r.done))timer=setInterval(advance,Number(el('speed').value));render();}
function download(name,blob){if(blob) downloadFile(blob,name);}
const csv=(name,records)=>download(name,new Blob([records.map(r=>r.join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
function showConfig(){
 el('preset').replaceChildren(...config.presets.map(p=>new Option(p.name)));
 el('preset').selectedIndex=config.presets.indexOf(config.preset);
 el('seed').value=config.seed;
}
showConfig();
el('seed').onchange=el('preset').onchange=el('reset').onclick=reset;
document.addEventListener('matrixlab:experimentchange', ({detail}) => {
  if (detail !== 'linear-tab' && timer) {
    stop();
    render();
  }
});
el('start').onclick=start;el('pause').onclick=()=>{stop();render();};el('step').onclick=()=>{stop();advance();};el('speed').onchange=()=>{if(timer)start();};
el('png').onclick=()=>el('chart').toBlob(blob=>download('phan-du.png',blob));
el('csv').onclick=()=>csv('phan-du.csv',[['method','iteration','relative_residual'],...runs.flatMap((run,i)=>run.history.map((r,k)=>[labels[i],k,r]))]);
el('json').onclick=()=>download('thi-nghiem.json',new Blob([JSON.stringify(config,null,2)],{type:'application/json'}));
el('configOpen').onclick=()=>el('configFile').click();
el('configFile').onchange=async()=>{
 const file=el('configFile').files[0], status=el('bundleStatus');
 if(!file)return;
 try{
  // Validate everything first, so a bad file leaves the current experiment untouched.
  config=ExperimentConfig.parse(await file.text());
  showConfig();reset();
  status.textContent='Đã nạp cấu hình từ '+file.name+'. Nhấn Chạy để lặp lại thí nghiệm.';
 }catch(error){status.textContent=error.message;}
 finally{el('configFile').value='';}
};
const columns=['N','Phương pháp','Bước','Phần dư','Sai số nghiệm','ms'];
el('bundle').onclick=async()=>{
 const button=el('bundle'), status=el('bundleStatus');
 button.disabled=true;status.textContent='Đang đóng gói…';
 try{
  const zip=new JSZip();
  zip.file('config.json',JSON.stringify(config,null,2));
  zip.file('he-tuyen-tinh.matrixlab',JSON.stringify(runs[0].system.desktopSession()));
  const history=[['method','iteration','relative_residual'],...runs.flatMap((run,i)=>run.history.map((r,k)=>[labels[i],k,r]))];
  zip.file('phan-du.csv',history.map(row=>row.join(',')).join('\r\n'));
  zip.file('nghiem.csv',[['i','reference','SD','CG'],...Array.from(runs[0].system.exact,(v,i)=>[i+1,v,runs[0].x[i],runs[1].x[i]])].map(row=>row.join(',')).join('\r\n'));
  for(const [id,name] of [['chart','phan-du.png'],['solution','nghiem.png']]){
   zip.file(name,el(id).toDataURL('image/png').split(',')[1],{base64:true});
  }
  if(rows.length)zip.file('benchmark.csv',[columns,...rows].map(row=>row.join(',')).join('\r\n'));
  download('matrixlab-thi-nghiem.zip',await zip.generateAsync({type:'blob'}));
  status.textContent='Đã tạo gói thí nghiệm.';
 }catch(error){status.textContent=error.message;}
 finally{button.disabled=false;}
};
el('session').onclick=()=>download('he-tuyen-tinh.matrixlab',new Blob(
 [JSON.stringify(runs[0].system.desktopSession())],{type:'application/json'}));
el('bench').onclick=async()=>{
 const version=++benchmarkVersion, completed=[];
 el('bench').disabled=true;
 el('benchCsv').disabled=true;
 el('results').textContent='Đang đo…';
 let deadline=performance.now()+12;
 try {
  for(const row of benchmarkSteps(config)){
   if(row) completed.push(row);
   if(performance.now()>=deadline){
    await new Promise(resolve=>setTimeout(resolve,0));
    if(version!==benchmarkVersion)return;
    deadline=performance.now()+12;
   }
  }
  rows=completed;
  el('results').innerHTML=table(columns,rows.map(r=>[...r.slice(0,3),r[3].toExponential(3),r[4].toExponential(3),r[5].toFixed(3)]));
  el('benchCsv').disabled=false;
 } catch(error) {
  el('results').textContent=error.message;
 } finally {
  if(version===benchmarkVersion)el('bench').disabled=false;
 }
};
el('benchCsv').onclick=()=>csv('benchmark.csv',[columns,...rows]);
reset();
document.addEventListener('matrixlab:themechange', render);
