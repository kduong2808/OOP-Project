import { HeatPlate } from './heat-system.js';

// Experiment comes from experiment.js, loaded before this module.
export class HeatExperiment extends Experiment {
  constructor(size, edges, config) {
    super(config);
    this.size = size;
    this.edges = edges;
  }

  createSystem() { return new HeatPlate(this.size, this.edges); }
}
