/**
 * @schema 2.11
 * @input motif: enum("leaf","oak","maple","fox","gnome","flower","letter","acorn") = "leaf"
 * @input c1: color = #D9822B
 * @input c2: color = #8A3B12
 * @input c3: color = #E9DCC6
 * @input letter: string = "A"
 * @input density: number = 2.4
 */
const W=pencil.width,H=pencil.height,S=Math.min(W,H)*0.86/100,ox=(W-100*S)/2,oy=(H-100*S)/2
const P=(x,y)=>[ox+x*S,oy+y*S]
const I=pencil.input
const out=[]
function hatch(poly,ang,sp,col,w){const a=ang*Math.PI/180,dx=Math.cos(a),dy=Math.sin(a),nx=-dy,ny=dx
let mn=1e9,mx=-1e9;for(const p of poly){const d=p[0]*nx+p[1]*ny;mn=Math.min(mn,d);mx=Math.max(mx,d)}
let g="";for(let d=mn+sp/2;d<mx;d+=sp){const xs=[];for(let i=0;i<poly.length;i++){const p=poly[i],q=poly[(i+1)%poly.length];const dp=p[0]*nx+p[1]*ny-d,dq=q[0]*nx+q[1]*ny-d;if((dp<0)!=(dq<0)){const t=dp/(dp-dq);const x=p[0]+(q[0]-p[0])*t,y=p[1]+(q[1]-p[1])*t;xs.push([x*dx+y*dy,x,y])}}
xs.sort((u,v)=>u[0]-v[0]);for(let k=0;k+1<xs.length;k+=2){const A=P(xs[k][1],xs[k][2]),B=P(xs[k+1][1],xs[k+1][2]);g+="M"+A[0].toFixed(1)+" "+A[1].toFixed(1)+"L"+B[0].toFixed(1)+" "+B[1].toFixed(1)}}
if(g)out.push({type:"path",name:"Fill Stitches",x:0,y:0,width:W,height:H,viewBox:[0,0,W,H],geometry:g,stroke:col,strokeWidth:w||Math.max(1,S*0.9),strokeLinecap:"round"})}
function run(poly,col,closed){let g="";poly.forEach((p,i)=>{const q=P(p[0],p[1]);g+=(i?"L":"M")+q[0].toFixed(1)+" "+q[1].toFixed(1)});if(closed!==false)g+="Z"
out.push({type:"path",name:"Running Stitch",x:0,y:0,width:W,height:H,viewBox:[0,0,W,H],geometry:g,stroke:col,strokeWidth:Math.max(1,S*0.8),strokeDash:[S*2.6,S*1.4],strokeLinecap:"round"})}
const ell=(cx,cy,rx,ry,r,k)=>{const o=[];for(let i=0;i<(k||36);i++){const t=i/(k||36)*Math.PI*2,x=Math.cos(t)*rx,y=Math.sin(t)*ry,c=Math.cos(r||0),s=Math.sin(r||0);o.push([cx+x*c-y*s,cy+x*s+y*c])}return o}
const sp=I.density
if(I.motif==="leaf"){const L=[];for(let i=0;i<=24;i++){const t=i/24;L.push([50+30*Math.sin(Math.PI*t)*(1-0.25*t),6+t*80])}for(let i=23;i>0;i--){const t=i/24;L.push([50-30*Math.sin(Math.PI*t)*(1-0.25*t),6+t*80])}
hatch(L,62,sp,I.c1);run(L,I.c2);run([[50,10],[50,96]],I.c2,false);run([[50,30],[66,22]],I.c2,false);run([[50,46],[34,36]],I.c2,false);run([[50,62],[68,52]],I.c2,false)}
else if(I.motif==="maple"){const lobes=[[0,44,32],[-60,41,28],[60,41,28],[-122,27,22],[122,27,22]];const M=[];for(let d=-180;d<180;d+=2){let r=15;for(const [a,L,w] of lobes){const dd=Math.abs(d-a);if(dd<w){const k=1-dd/w;const tooth=(Math.floor(dd/7)%2?0.9:1);r=Math.max(r,15+(L-15)*Math.pow(k,0.75)*tooth)}}const t=(d-90)*Math.PI/180;M.push([50+Math.cos(t)*r,54+Math.sin(t)*r])}hatch(M,35,sp,I.c1);run(M,I.c2);run([[50,54],[50,98]],I.c2,false);for(const [a,L] of lobes){const t=(a-90)*Math.PI/180;run([[50,54],[50+Math.cos(t)*L*0.78,54+Math.sin(t)*L*0.78]],I.c2,false)}}
else if(I.motif==="oak"){const O=[],n=48,w=(t,ph)=>31*Math.pow(Math.sin(Math.PI*Math.min(1,t*1.04)),0.6)*(0.68+0.32*Math.cos(t*Math.PI*6+ph));for(let i=0;i<=n;i++){const t=i/n;O.push([50+w(t,0),6+t*80])}for(let i=n;i>=0;i--){const t=i/n;O.push([50-w(t,0.5),6+t*80])}hatch(O,62,sp,I.c1);run(O,I.c2);run([[50,8],[50,97]],I.c2,false)}
else if(I.motif==="acorn"){const C=ell(50,62,22,26,0);hatch(C,80,sp,I.c1);const Cap=[[24,44],[30,30],[50,24],[70,30],[76,44]];hatch(Cap,20,sp,I.c2);hatch(Cap,-20,sp*1.6,I.c3);run([[50,24],[52,10]],I.c2,false)}
else if(I.motif==="fox"){const F=[[14,14],[34,36],[66,36],[86,14],[84,52],[50,90],[16,52]];hatch(F,30,sp,I.c1);const Sn=[[30,58],[50,62],[70,58],[50,90]];hatch(Sn,-30,sp*0.9,I.c3);run(F,I.c2);hatch(ell(37,50,4,3),0,1.2,I.c2);hatch(ell(63,50,4,3),0,1.2,I.c2);hatch(ell(50,86,5,4),0,1.2,I.c2)}
else if(I.motif==="gnome"){const Ht=[[50,4],[22,56],[78,56]];hatch(Ht,40,sp,I.c1);run(Ht,I.c2);const B=[[22,60],[78,60],[74,80],[50,97],[26,80]];hatch(B,-75,sp*0.8,I.c3);run(B,I.c2);hatch(ell(50,61,8,7),0,1.4,"#E8A98A")}
else if(I.motif==="flower"){for(let i=0;i<6;i++){const t=i*Math.PI/3;hatch(ell(50+Math.cos(t)*22,50+Math.sin(t)*22,16,9,t),i*60+90,sp,I.c1)}hatch(ell(50,50,11,11),45,sp*0.7,I.c2);run(ell(50,50,46,46,0,48),I.c3)}
else{out.push({type:"text",name:"Letter",content:I.letter,fontFamily:"Hanken Grotesk",fontWeight:"800",fontSize:Math.min(W,H)*0.78,fill:I.c1,textGrowth:"fixed-width",width:W,textAlign:"center",x:0,y:H/2-Math.min(W,H)*0.5});run([[18,92],[82,92]],I.c2,false)}
return out