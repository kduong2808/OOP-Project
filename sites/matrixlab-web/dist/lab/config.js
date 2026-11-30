// Generated from config.json by sites/sync_web.py
const LAB_CONFIG = Object.freeze({
  "tolerance": 1e-09,
  "maxSteps": 4000,
  "sizes": [
    16,
    32,
    64,
    128
  ],
  "seed": 42,
  "presets": [
    {
      "name": "Ma trận đơn vị",
      "size": 8,
      "diagonal": 1,
      "off": 0,
      "solution": "ones"
    },
    {
      "name": "Hệ ba đường chéo",
      "size": 24,
      "diagonal": 4,
      "off": -1,
      "solution": "wave"
    },
    {
      "name": "Nghiệm xen dấu",
      "size": 32,
      "diagonal": 3,
      "off": -1,
      "solution": "alternating"
    },
    {
      "name": "Ma trận Poisson",
      "size": 32,
      "diagonal": 2,
      "off": -1,
      "solution": "random"
    },
    {
      "name": "Vế phải bằng 0",
      "size": 16,
      "diagonal": 4,
      "off": -1,
      "solution": "zero"
    },
    {
      "name": "Hệ thưa 512 ẩn",
      "size": 512,
      "diagonal": 4,
      "off": -1,
      "solution": "random"
    }
  ]
});
if (typeof module !== "undefined") module.exports = LAB_CONFIG;
