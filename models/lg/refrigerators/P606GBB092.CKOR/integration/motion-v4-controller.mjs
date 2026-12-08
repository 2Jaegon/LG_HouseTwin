// Per-SKU photo-guided display revision; original controller remains preserved.
import {createP606Controller as createOriginal} from './p606-controller.mjs';
import {createReferencePoseController} from '../../../../../tools/modeling/installation/reference-pose.mjs';
export function createP606Controller(root,spec){return createReferencePoseController(root,spec,createOriginal);}
