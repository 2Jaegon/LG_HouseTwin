// Geometry-only Node checks: no browser canvas or decoded pixel claim.
// The live r160 browser performs actual texture decoding and rendering.
globalThis.self??=globalThis;
globalThis.createImageBitmap??=async blob=>{
 const bytes=Buffer.from(await blob.arrayBuffer());
 if(bytes.toString('hex',0,8)!=='89504e470d0a1a0a')throw Error('Expected embedded PNG');
 return {width:bytes.readUInt32BE(16),height:bytes.readUInt32BE(20),close(){}};
};
