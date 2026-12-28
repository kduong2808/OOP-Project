'use strict';
const dot = (x,y) => x.reduce((sum,value,i)=>sum+value*y[i],0);
const norm = x => Math.sqrt(dot(x,x));
class NumericalError extends Error {
  constructor(message, code='INVALID_INPUT', data={}) {
    super(message);
    this.code=code;
    this.data=data;
  }
}
class InvalidSystemError extends NumericalError {}
class InvalidConfigError extends NumericalError {
  constructor(message) {super(message,'INVALID_FILE');}
}
class IterationError extends NumericalError {}

class SymmetricTridiagonal {
  constructor(n,diagonal,off) {
    this.n=n;
    this.diagonal=diagonal;
    this.off=off;
    if (!Number.isInteger(n) || n<1 || n>4096 || !Number.isFinite(this.diagonal) || !Number.isFinite(this.off) || !(this.diagonal>0 && this.diagonal>=2*Math.abs(this.off))) throw new InvalidSystemError('Hệ cần đối xứng xác định dương.','NOT_POSITIVE_DEFINITE',{n,diagonal,off});
    Object.freeze(this);
  }
  apply(x) {
    if(x.length!==this.n)throw new InvalidSystemError('Vector không khớp kích thước toán tử.');
    return x.map((v,i)=>this.diagonal*v+this.off*((i?x[i-1]:0)+(i+1<this.n?x[i+1]:0)));
  }
  coordinates(){
    const a = {sparse:true, shape:[this.n,this.n], row:[], col:[], real:[], imag:[]};
    for (let i=0; i<this.n; i++) {
      for (let j=Math.max(0,i-1); j<=Math.min(this.n-1,i+1); j++) {
        const value = i===j ? this.diagonal : this.off;
        if (value!==0) {
          a.row.push(i); a.col.push(j); a.real.push(value); a.imag.push(0);
        }
      }
    }
    return a;
  }
}

class TridiagonalSystem {
  constructor(preset, seed, n=preset.size) {
    this.operator=new SymmetricTridiagonal(n,preset.diagonal,preset.off);
    let state=seed>>>0;
    this.exact=Float64Array.from({length:n},(_,i)=>{
      state=(Math.imul(1664525,state)+1013904223)>>>0;
      switch(preset.solution){
        case 'ones': return 1;
        case 'zero': return 0;
        case 'wave': return Math.sin(i+1);
        case 'alternating': return i%2 ? -1:1;
        case 'random': return state/2147483648-1;
        default: throw new InvalidSystemError('Kiểu nghiệm chưa được hỗ trợ.');
      }
    });
    this.b=this.apply(this.exact);
    if(!this.b.every(Number.isFinite)) throw new InvalidSystemError('Vế phải vượt miền số hữu hạn.','OUT_OF_RANGE');
  }
  get n(){return this.operator.n;}
  get diagonal(){return this.operator.diagonal;}
  get off(){return this.operator.off;}
  apply(x){return this.operator.apply(x);}
  desktopSession() {
    const a = this.operator.coordinates();
    const b = {sparse:false, real:Array.from(this.b,v=>[v]), imag:Array.from(this.b,()=>[0])};
    return {version:1, operation:'Giải hệ AX = B', matrices:{A:a,B:b}};
  }
}

class SteepestDescent {
  direction(residual) {return residual.slice();}
}
class ConjugateGradient {
  direction(residual, previous, beta) {return residual.map((v,i)=>v+beta*previous[i]);}
}

class Iteration {
  constructor(system, method, config) {
    if(!Number.isFinite(config.tolerance) || config.tolerance<=0 || !Number.isSafeInteger(config.maxSteps) || config.maxSteps<1)
      throw new InvalidSystemError('Dung sai và giới hạn bước phải dương.');
    this.system=system;
    this.method=method;
    this.config=config;
    this.x=new Float64Array(system.n);
    this.r=system.b.slice();
    this.p=this.r.slice();
    this.scale=norm(this.r)||1;
    if(!Number.isFinite(this.scale)) throw new InvalidSystemError('Chuẩn vế phải vượt miền số.','OUT_OF_RANGE');
    this.history=[norm(this.r)/this.scale];
    this.ms=0;
  }
  get done(){return this.history.at(-1)<=this.config.tolerance || this.history.length-1>=this.config.maxSteps;}
  step(){
    if(this.done) return;
    const start=performance.now();
    const ap=this.system.apply(this.p);
    const rr=dot(this.r,this.r);
    const curvature=dot(this.p,ap);
    if(!Number.isFinite(curvature) || !(curvature>0)) throw new IterationError('Độ cong phải hữu hạn và dương.','NOT_POSITIVE_DEFINITE',{step:this.history.length});
    const alpha=rr/curvature;
    const x=this.x.map((v,i)=>v+alpha*this.p[i]);
    const next=this.r.map((v,i)=>v-alpha*ap[i]);
    const direction=this.method.direction(next,this.p,dot(next,next)/rr);
    const ax=this.system.apply(x);
    const residual=norm(ax.map((v,i)=>v-this.system.b[i]))/this.scale;
    if(!Number.isFinite(residual) || !direction.every(Number.isFinite) || !x.every(Number.isFinite))
      throw new IterationError('Bước lặp vượt miền số hữu hạn.','OUT_OF_RANGE',{step:this.history.length});
    this.x=x;
    this.p=direction;
    this.r=next;
    this.history.push(residual);
    this.ms+=performance.now()-start;
  }
  solutionError(){return norm(this.x.map((v,i)=>v-this.system.exact[i]))/(norm(this.system.exact)||1);}
}
function convergenceSummary(cg, sd, tolerance) {
  return [['CG', cg], ['SD', sd]].map(([name, run]) => {
    const steps = run.history.length - 1;
    const outcome = run.history.at(-1) <= tolerance ? 'hội tụ sau' : 'chưa đạt dung sai sau';
    return name + ' ' + outcome + ' ' + steps + ' vòng';
  }).join(' · ') + '.';
}
// Same six fields as errors.py and matrixlab/core.py.
const ERROR_CODES=Object.freeze({
  INVALID_INPUT:['input',true],
  INVALID_FILE:['input',true],
  SINGULAR_SYSTEM:['numeric',true],
  NOT_POSITIVE_DEFINITE:['numeric',true],
  NOT_CONVERGED:['numeric',true],
  OUT_OF_RANGE:['numeric',true],
  BUDGET_EXCEEDED:['resource',true],
  INTERNAL:['internal',false]
});
function errorRecord(error, source='lab') {
  const code=error instanceof NumericalError ? error.code : error instanceof RangeError ? 'INVALID_INPUT' : 'INTERNAL';
  const [kind,recoverable]=ERROR_CODES[code];
  return {code,kind,source,recoverable,message:error.message,data:error.data??{}};
}
if(typeof module!=='undefined')module.exports={NumericalError,InvalidSystemError,InvalidConfigError,IterationError,ERROR_CODES,errorRecord,
  SymmetricTridiagonal,TridiagonalSystem,SteepestDescent,ConjugateGradient,Iteration,convergenceSummary};
