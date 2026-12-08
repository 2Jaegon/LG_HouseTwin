// Per-SKU photo-guided display revision; original controller remains preserved.
import {createFridgeController as createOriginal} from './selected-controller.mjs';
import {createReferencePoseController} from '../../../../../tools/modeling/installation/reference-pose.mjs';
export function createFridgeController(root,spec){return createReferencePoseController(root,spec,createOriginal);}
