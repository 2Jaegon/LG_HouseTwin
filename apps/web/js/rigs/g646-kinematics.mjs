// G646-only guide-constrained display reconstruction. Numerical virtual axes
// are derived; they are not physical measurements of LG's hidden linkage.
export const boundedDegrees=(d,x)=>Math.min(d.max_deg,Math.max(d.min_deg,Number.isFinite(Number(x))?Number(x):0));
export function doorPose(d,requested){
 const degrees=boundedDegrees(d,requested),p=d.motion_path;
 const base=p?.closed_position_glb_m||[d.pivot_mm[0]*.001,d.pivot_mm[2]*.001,-d.pivot_mm[1]*.001];
 let inward=0,forward=0;
 if(p){
  const t=Math.min(degrees,p.guide_angle_deg);
  inward=p.panel_thickness_mm*Math.sin(Math.min(t,90)*Math.PI/180);
  if(t>90){let u=(t-90)/(p.guide_angle_deg-90);u=u*u*(3-2*u);inward+=(p.inward_end_mm-p.panel_thickness_mm)*u;}
  const[a,b]=p.virtual_arc_coeff_mm;let lo=0,hi=Math.PI/2;
  for(let i=0;i<48;i++){const mid=(lo+hi)/2;if(a*(1-Math.cos(mid))+b*Math.sin(mid)<inward)lo=mid;else hi=mid;}
  const phi=(lo+hi)/2;forward=t===0?0:a*Math.sin(phi)-b*(1-Math.cos(phi));
 }
 return {degrees,yaw:d.sign*degrees*Math.PI/180,position:[base[0]-d.sign*inward*.001,base[1],base[2]+forward*.001],inward_mm:inward,forward_mm:forward};
}
