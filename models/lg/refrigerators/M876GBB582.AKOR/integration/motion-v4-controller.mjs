// Per-SKU photo-guided display revision; original controller remains preserved.
import {createM876Controller as createOriginal} from './m876-controller.mjs';
import {createReferencePoseController} from '../../../../../tools/modeling/installation/reference-pose.mjs';
export function createM876Controller(root,spec){return createReferencePoseController(root,spec,createOriginal);}
