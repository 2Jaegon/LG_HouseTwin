// Six-model photo-guided display revision; original controller remains preserved.
import {createFridgeController as createOriginal} from './selected-controller.mjs';
import {createDisplayRevision} from '../../../../../tools/modeling/installation/reconstruct_g646_pose.mjs';
export function createFridgeController(root,spec){return createDisplayRevision(root,spec,createOriginal);}
