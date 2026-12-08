// Per-SKU photo-guided display revision; original controller remains preserved.
import {createG646Controller as createOriginal} from './g646-controller.mjs';
import {createReferencePoseController} from '../../../../../tools/modeling/installation/reference-pose.mjs';
export function createG646Controller(root,spec){return createReferencePoseController(root,spec,createOriginal);}
