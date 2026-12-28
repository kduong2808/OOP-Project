'use strict';
// Loaded after solver.js. Holds the reproducible settings and assembles the lab objects.
if(typeof module!=='undefined')Object.assign(globalThis,require('./solver.js'));

class ExperimentConfig {
  constructor(data) {
    const fail=text=>{throw new InvalidConfigError('Tệp cấu hình: '+text);};
    if(data===null || typeof data!=='object' || Array.isArray(data)) fail('cần một đối tượng JSON.');
    const {tolerance,maxSteps,sizes,seed,presets}=data;
    if(!Number.isFinite(tolerance) || tolerance<=0 || tolerance>=1) fail('tolerance phải nằm giữa 0 và 1.');
    if(!Number.isInteger(maxSteps) || maxSteps<1 || maxSteps>100000) fail('maxSteps phải là số nguyên từ 1 đến 100000.');
    if(!Array.isArray(sizes) || !sizes.length || sizes.length>8 || !sizes.every(n=>Number.isInteger(n)&&n>=1&&n<=4096)) fail('sizes cần từ 1 đến 8 kích thước, mỗi kích thước từ 1 đến 4096.');
    if(!Number.isInteger(seed) || seed<0 || seed>4294967295) fail('seed phải là số nguyên từ 0 đến 4294967295.');
    if(!Array.isArray(presets) || !presets.length || presets.length>50) fail('presets cần từ 1 đến 50 mẫu.');
    this.tolerance=tolerance; this.maxSteps=maxSteps; this.sizes=Object.freeze([...sizes]); this.seed=seed;
    this.presets=Object.freeze(presets.map(item=>{
      if(item===null || typeof item!=='object' || typeof item.name!=='string' || !item.name.trim()) fail('mỗi mẫu cần có name.');
      const {name,size,diagonal,off,solution}=item, preset=Object.freeze({name,size,diagonal,off,solution});
      try{new TridiagonalSystem(preset,seed);}catch(error){fail('mẫu “'+name+'” không hợp lệ. '+error.message);}
      return preset;
    }));
    const wanted=data.preset===undefined?JSON.stringify(this.presets[0]):JSON.stringify(data.preset);
    this.preset=this.presets.find(item=>JSON.stringify(item)===wanted);
    if(!this.preset) fail('preset phải trùng một mẫu trong presets.');
    Object.freeze(this);
  }
  static parse(text) {
    let data;
    try{data=JSON.parse(text);}catch{throw new InvalidConfigError('Tệp cấu hình: nội dung không phải JSON hợp lệ.');}
    return new ExperimentConfig(data);
  }
  with(changes) {return new ExperimentConfig({...this,...changes});}
}

// Factory Method: createRuns() is shared, each experiment decides which system it creates.
class Experiment {
  constructor(config, methods=[new SteepestDescent(),new ConjugateGradient()]) {
    this.config=config;
    this.methods=methods;
  }
  createSystem() {throw new InvalidSystemError('Thí nghiệm chưa chỉ định cách tạo hệ.');}
  createRuns() {
    const system=this.createSystem();
    return this.methods.map(method=>new Iteration(system,method,this.config));
  }
}
class LinearExperiment extends Experiment {
  constructor(config, size=config.preset.size, methods=undefined) {
    super(config,methods);
    this.size=size;
  }
  createSystem() {return new TridiagonalSystem(this.config.preset,this.config.seed,this.size);}
}
function* benchmarkSteps(config){
  const preset=config.presets.at(5)??config.presets.at(-1);
  for(const n of config.sizes){
    for(const [i,run] of new LinearExperiment({...config,preset},n).createRuns().entries()){
      while(!run.done) {
        run.step();
        yield null;
      }
      yield [n,['SD','CG'][i],run.history.length-1,run.history.at(-1),run.solutionError(),run.ms];
    }
  }
}
function benchmark(config){
  const rows=[];
  for(const row of benchmarkSteps(config)) if(row) rows.push(row);
  return rows;
}
if(typeof module!=='undefined')module.exports={ExperimentConfig,Experiment,LinearExperiment,benchmark};
