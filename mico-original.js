/* ===== Mico из приложения: прямой перенос ui/blob.py (paintEvent, _face, _overlays) и ui/shapes.py (сердце) на canvas ===== */

/* Источник: прежний публичный сайт ad9c23a:index.html.
   В исходном рендерере сохранены рисование формы, освещение, сердце, мимика,
   виземы, наложения и объёмный поворот. Обёртка ниже создаёт отдельное состояние
   для каждого canvas и приостанавливает невидимые экземпляры. */
window.MicoOriginal=(function(){
"use strict";
function create(canvas, opt){
 opt=opt||{};

var PI=Math.PI,sin=Math.sin,cos=Math.cos,abs=Math.abs,min=Math.min,max=Math.max;

function hex(h){h=h.replace("#","");return[parseInt(h.substr(0,2),16),parseInt(h.substr(2,2),16),parseInt(h.substr(4,2),16)]}

function mix(a,b,k){return[a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k,a[2]+(b[2]-a[2])*k]}

function rgba(c,a){return"rgba("+(c[0]|0)+","+(c[1]|0)+","+(c[2]|0)+","+a+")"}

function smooth(x){x=max(0,min(1,x));return x*x*(3-2*x)}

function backOut(x){x=max(0,min(1,x));return 1+2.70158*Math.pow(x-1,3)+1.70158*Math.pow(x-1,2)}

function pebble(a,wob,t,k){var r=1+(.085+.025*k*sin(t*.35))*sin(2*a+.9+.55*k*sin(t*.23))+(.055+.02*k*sin(t*.41+1))*sin(3*a+2.1+.6*k*sin(t*.31+2))+.025*sin(5*a+.3*k*sin(t*.5));

 return r+wob*(.012*sin(3*a+t*2)+.01*sin(4*a-t*1.6))}

/* сердце из ui/shapes.py: 96 точек, сглажено по контуру */

var HEART=(function(){var n=96,raw=[],out=[],i,k;for(i=0;i<n;i++){var t=2*PI*i/n+PI/2,x=16*Math.pow(sin(t),3),y=13*cos(t)-5*cos(2*t)-2*cos(3*t)-cos(4*t);raw.push([x/17,-(y+2.5)/17])}

 for(i=0;i<n;i++){var sx=0,sy=0,ws=0;for(k=-15;k<=15;k++){var w=Math.exp(-k*k/50),p=raw[(i+k+n)%n];sx+=p[0]*w;sy+=p[1]*w;ws+=w}out.push([sx/ws,sy/ws])}return out})();

var VIS=[[.12,0],[.12,0],[.08,.075],[.12,.115],[.17,.07],[.07,.045],[.15,.135],[.11,.03],[.19,.1],[.09,.09]];

var TILT={curious:7,sad:-4,worried:-3,thinking:4,proud:-6,playful:5,confused:6};

var S={color:hex(/^#[0-9a-f]{6}$/i.test(opt.color||"")?opt.color:"#FFCFA3"),from:null,mood:opt.mood||"idle",until:0,next:opt.mood||"idle",heart:0,dance:0,danceOn:false,talk:0,talking:false,mw:.12,mh:0,tmw:.12,tmh:0,vt:0,

 jh:0,jv:0,sq:0,sqv:0,spin:-9,appear:-9,blinkAt:1.5,blinkS:-9,tilt:0,bl:0,br:0,mx:.5,my:.5,last:0};
 /* The yearbook layers small radius-relative gestures onto the original character.
    Outside its eight chapters this layer converges to identity and stays asleep. */
 var Y0={x:0,y:0,sx:1,sy:1,tilt:0,gx:0,gy:0,gaze:0,wob:1},Y={scene:-1,start:0,motion:Object.assign({},Y0),face:null,previous:null,faceAt:-9};
 function yearFrame(t,dt,nativeMood){
  var active=Y.scene>=0&&window.MICO_YEAR_MOTION;
  var sample=active?window.MICO_YEAR_MOTION.sample(Y.scene,t-Y.start):Y0;
  var k=1-Math.exp(-dt*11);
  Object.keys(Y0).forEach(function(key){Y.motion[key]+=(sample[key]-Y.motion[key])*k});
  var md=active?sample.mood:nativeMood;
  if(!active){Y.face=null;Y.previous=null;return md}
  if(Y.face!==md){Y.previous=Y.face||md;Y.face=md;Y.faceAt=t}
  return md;
 }
 function yearFaceMix(t){return Y.previous&&Y.face&&Y.previous!==Y.face?smooth((t-Y.faceAt)/.22):1}


var cv=canvas,c=cv.getContext("2d");
 if(!c)throw new Error("Mico canvas is unavailable");
 var enabled=true,inView=false,raf=0,frames=0,drawing=false,baseMood=opt.mood||"idle",
     ambient=opt.ambient!==false,nextAmbient=performance.now()/1000+3.4,ambientCount=0;
 S.gmx=S.mx;S.gmy=S.my;S.blinkAt=performance.now()/1000+1.5;

function now(){return performance.now()/1000}

function qe(x,y,w,h,start,span){c.beginPath();c.ellipse(x+w/2,y+h/2,w/2,h/2,0,-start*PI/180,-(start+span)*PI/180,true)}

function mood(){var m=S.mood;if(S.until&&now()>S.until){S.mood=S.next;S.until=0;m=S.mood}return m}

function draw(){

 var t=now(),dt=min(.05,max(.001,t-(S.last||t)));S.last=t;
 var kg=1-Math.exp(-dt*8);S.mx+=(S.gmx-S.mx)*kg;S.my+=(S.gmy-S.my)*kg;
 // The old landing page reacted spontaneously in idle mode every ~4.2 s.
 // Keep that behavior without a separate always-running timer.
 if(ambient&&baseMood==="idle"&&S.mood==="idle"&&t>=nextAmbient){
  var r0=Math.random(),reaction=ambientCount++===0?"curious":r0<.33?"curious":r0<.62?"happy":r0<.82?"excited":"love";
  S.mood=reaction;S.next="idle";S.until=t+(reaction==="love"?2.3:1.65);
  if(reaction==="excited")S.sqv+=.34;
  nextAmbient=t+4.2+Math.random()*1.1;
 }

 if(S.hidden)return;                                   /* Mico не виден — не рисуем, бережём батарею телефона */

 var r=cv.getBoundingClientRect(),dpr=min(innerWidth<900?1.5:2,devicePixelRatio||1),W=Math.round(r.width*dpr),H=Math.round(r.height*dpr);if(!W)return;

 if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H}

 var w=W,h=H,cx=w/2,R=w*.28,cy0=h*.54,md=yearFrame(t,dt,mood()),ym=Y.motion;

 /* физика: прыжок и пружинка */

 S.jv-=2200*dt*(w/600);S.jh=max(0,S.jh+S.jv*dt);if(S.jh===0&&S.jv<0){if(S.jv<-300)S.sqv+=1.2;S.jv=0}

 S.sqv+=(-S.sq*120-S.sqv*10)*dt;S.sq+=S.sqv*dt;

 S.heart+=((md==="love"?1:0)-S.heart)*min(1,dt*5);S.dance+=((S.danceOn?1:0)-S.dance)*min(1,dt*3);

 /* речь: рот по слогам (виземы из приложения) */

 S.talk+=((S.talking?1:0)-S.talk)*min(1,dt*6);

 if(S.talking&&t>S.vt){var v=VIS[(Math.random()*VIS.length)|0];S.tmw=v[0];S.tmh=v[1];S.vt=t+.07+Math.random()*.08}

 if(!S.talking){S.tmh=0;S.tmw=.12}S.mw+=(S.tmw-S.mw)*min(1,dt*18);S.mh+=(S.tmh-S.mh)*min(1,dt*18);

 var ta=S.talk,speed=md==="sleepy"?.6:1,breath=1+.03*sin(t*1.6*speed),sx=breath*(1+S.sq*.12),sy=breath*(1-S.sq*.12);

 sy*=1+.25*S.mh*ta;var cy=cy0-S.jh;cy-=R*.025*sin(t*1.9)*(1+ta);cx+=R*ym.x;cy+=R*ym.y;sx*=ym.sx;sy*=ym.sy;

 var dk=S.dance,dsway=0;if(dk>.001){var beat=t*2*PI*2;cy-=R*.1*abs(sin(beat))*dk;sx*=1+.04*cos(beat)*dk;sy*=1-.03*cos(beat)*dk;dsway=6*sin(beat/2)*dk;if(dk>.5&&md==="idle")md="happy"}

 var op=1,au=(t-S.appear)/.9;if(au>=0&&au<=1){var pop=max(.05,backOut(min(1,au/.8)));sx*=pop;sy*=pop;op=min(1,au*2.4)}

 if(md==="proud"){sx*=.97;sy*=1.05}

 var wob=(md==="thinking"?2.5:1+1.2*ta)*ym.wob,sc=1,ss=0,turn=0,side=0,su=(t-S.spin)/1.2;

 if(su>=0&&su<=1){var yaw=2*PI*(su*su*(3-2*su));sc=cos(yaw);ss=sin(yaw);side=abs(ss);sx*=1-.1*side;turn=7*ss}

 var shake=md==="laugh"?sin(t*28)*3:md==="scared"?sin(t*40)*1.2:0;

 var sway=sin(t*.7)*1.8+ta*(sin(t*2.3)*3+sin(t*3.7+1)*1.5)+dsway+ym.tilt;

 S.tilt+=((TILT[md]||0)-S.tilt)*min(1,dt*4);

 var col=S.color;if(S.from&&su>=0&&su<=1)col=su<.5?S.from:mix(S.from,S.color,smooth((su-.5)*2));

 var body=side>.001?mix(col,[255,170,195],.45*side):col;

 c.clearRect(0,0,w,h);c.globalAlpha=op;

 c.fillStyle="rgba(120,70,40,"+(max(8,34-S.jh*.4/dpr)/255)+")";c.beginPath();c.ellipse(cx,cy0+R*1.18,R*.85*sx*(1-S.jh/(300*dpr)),R*.13,0,0,2*PI);c.fill();

 c.save();c.translate(cx,cy);c.rotate((max(-7,min(7,S.tilt+sway))+shake+turn)*PI/180);c.translate(-cx,-cy);

 var p=new Path2D(),N=96,hk=S.heart;

 for(var i=0;i<N;i++){var a=2*PI*i/N,rr=pebble(a,wob,t,.5+.5*ta),bx=cos(a)*rr*1.05,by=sin(a)*rr*.98;

  if(hk>.001){bx+=(HEART[i][0]*1.42-bx)*hk;by+=(HEART[i][1]*1.3-by)*hk}var x=cx+bx*R*sx,y=cy+by*R*sy;i?p.lineTo(x,y):p.moveTo(x,y)}p.closePath();

 var glow=mix(body,[255,255,255],.55);c.lineJoin="round";[[.34,12],[.2,20],[.1,28]].forEach(function(g){c.strokeStyle=rgba(glow,g[1]/255);c.lineWidth=R*g[0];c.stroke(p)});

 var pink=[255,160,150],gr=c.createRadialGradient(cx-R*.15,cy-R*.2,0,cx-R*.15,cy-R*.2,R*1.3);

 gr.addColorStop(0,rgba(mix(body,[255,250,240],.35),1));gr.addColorStop(.55,rgba(body,1));gr.addColorStop(.85,rgba(mix(body,pink,.35),1));gr.addColorStop(1,rgba(mix(body,pink,.6),1));

 c.fillStyle=gr;c.fill(p);c.save();c.clip(p);

 var g1=c.createRadialGradient(cx-R*.45,cy-R*.6,0,cx-R*.45,cy-R*.6,R*.6);g1.addColorStop(0,"rgba(255,255,255,.51)");g1.addColorStop(1,"rgba(255,255,255,0)");c.fillStyle=g1;c.fillRect(0,0,w,h);

 var g2=c.createRadialGradient(cx+R*.85,cy+R*.6,0,cx+R*.85,cy+R*.6,R*.65);g2.addColorStop(0,"rgba(255,217,184,.31)");g2.addColorStop(1,"rgba(255,217,184,0)");c.fillStyle=g2;c.fillRect(0,0,w,h);

 if(side>.02){var pa=min(1,side*1.3),sh=sc*R*.45;c.fillStyle="rgba(255,248,250,"+(.47*pa)+")";c.fillRect(0,0,w,h);

  [[-.5,-.1,1.05,[255,165,200]],[.6,.15,.95,[150,200,255]],[0,.55,.8,[255,215,170]]].forEach(function(q){var g3=c.createRadialGradient(cx+q[0]*R+sh,cy+q[1]*R,0,cx+q[0]*R+sh,cy+q[1]*R,R*q[2]);g3.addColorStop(0,rgba(q[3],.67*pa));g3.addColorStop(1,rgba(q[3],0));c.fillStyle=g3;c.fillRect(0,0,w,h)})}

 c.strokeStyle="rgba(255,255,255,.37)";c.lineWidth=R*.08;c.stroke(p);c.restore();

 var fx=cx-R*.12*(1-hk),fy=cy-R*.16*(1-hk)-R*.04*hk;

 if(sc>.04){c.save();var alpha=op*min(1,(sc-.04)/.45),fm=yearFaceMix(t);c.translate(fx+ss*R*.75,fy);c.scale(sc,1);c.translate(-fx,-fy);
  if(fm<1){c.globalAlpha=alpha*(1-fm);face(fx,fy,R,col,Y.previous,t,dpr)}
  c.globalAlpha=alpha*fm;face(fx,fy,R,col,md,t,dpr);c.restore()}

 c.restore();var om=yearFaceMix(t);if(om<1){c.globalAlpha=op*(1-om);overlays(cx,cy,R,Y.previous,t)}c.globalAlpha=op*om;overlays(cx,cy,R,md,t);c.globalAlpha=1;}

function face(fx,fy,R,col,md,t,dpr){

 var light=(max.apply(null,col)+min.apply(null,col))/2>110,ink=light?"#2a1d1d":"#ffffff",shine=light?"#ffffff":"rgb(40,30,20)",lw=max(1.6,R*.03);

 /* взгляд на курсор + микросаккады; в раздумье — вверх */

 var lx,ly;if(md==="thinking"){lx=R*.04*sin(t*2);ly=-R*.05}else if(md==="curious"){lx=R*.03;ly=-R*.01}

 else{var rc=cv.getBoundingClientRect(),vx=(S.mx*innerWidth-rc.left)*dpr-fx,vy=(S.my*innerHeight-rc.top)*dpr-fy,d=Math.hypot(vx,vy)||1,k=min(d/(200*dpr),1)*R*.045/d;lx=vx*k;ly=vy*k}

 lx+=(Y.motion.gx*R-lx)*Y.motion.gaze;ly+=(Y.motion.gy*R-ly)*Y.motion.gaze;
 lx+=(sin(t*1.3)+.5*sin(t*3.1+1))*R*.006;ly+=(cos(t*1.7)+.5*sin(t*2.7))*R*.005;

 if(t>S.blinkAt){S.blinkS=t;S.blinkAt=t+2.5+Math.random()*4}var bu=(t-S.blinkS)/.16,lid=bu>=0&&bu<=1?max(.08,1-sin(PI*bu)):1;

 c.fillStyle="rgba(255,120,120,"+((md==="shy"||md==="proud"?160:/happy|love|laugh|excited/.test(md)?105:55)/255)+")";

 [-1,1].forEach(function(s){c.beginPath();c.ellipse(fx+s*R*.52,fy+R*.22,R*.12,R*.075,0,0,2*PI);c.fill()});

 c.lineCap="round";

 [-1,1].forEach(function(s){var ex=fx+s*R*.38+lx,ey=fy+ly+(md==="shy"?R*.05:0)-(md==="confused"&&s===1?R*.02:0),ew=R*.075,eh=R*.105,sq=md==="curious"&&s===-1;

  c.strokeStyle=ink;c.fillStyle=ink;c.lineWidth=lw;

  if(md==="sleepy"||(md==="playful"&&s===1)){c.beginPath();c.moveTo(ex-ew,ey);c.lineTo(ex+ew,ey);c.stroke()}

  else if(/^(happy|laugh|love|proud|playful)$/.test(md)){qe(ex-ew*1.15,ey-eh*.5,ew*2.3,eh*1.5,0,180);c.stroke()}

  else if(sq){c.beginPath();c.ellipse(ex,ey+eh*.2,ew*1.05,eh*.4,0,0,2*PI);c.fill()}

  else{var big=md==="surprised"?1.35:md==="scared"?1.3:md==="excited"?1.15:1,q=md==="angry"?.75:1;

   c.beginPath();c.ellipse(ex,ey,ew*big,max(.5,eh*big*q*lid),0,0,2*PI);c.fill();

   c.fillStyle=shine;c.beginPath();c.ellipse(ex+ew*.3,ey-eh*.3*q*lid,ew*.32*big,max(.3,ew*.32*big*lid),0,0,2*PI);c.fill();

   if(md==="sad"&&s===1){var f=(t*.8)%1;c.fillStyle="rgba(120,180,255,"+((170*(1-f)+60)/255)+")";c.beginPath();c.ellipse(ex+ew*.4,ey+eh*1.3+f*R*.3,ew*.4,ew*.55,0,0,2*PI);c.fill()}}

  var by=ey-R*.2-ly*.5,so=R*.01,si=-R*.005,cu=R*.045;

  if(md==="sad"){so=R*.03;si=-R*.05;cu=R*.012}else if(md==="worried"){so=R*.04;si=-R*.07;cu=R*.01}else if(md==="surprised"||md==="excited"){by-=R*.05;cu=R*.06}

  else if(md==="scared"){by-=R*.07;cu=R*.06}else if(md==="angry"){so=-R*.02;si=R*.05;cu=R*.01}else if(md==="shy"){by+=R*.02;cu=R*.02}

  else if(md==="confused"&&s===1)by-=R*.07;else if(md==="thinking"||md==="curious"){if(s===1)by-=R*.06;else if(sq){by+=R*.03;cu=R*.01}}

  var bl=R*.09;c.strokeStyle=ink;c.lineWidth=max(1.4,R*.024);c.beginPath();c.moveTo(ex+s*bl,by+so);c.quadraticCurveTo(ex,by-cu,ex-s*bl,by+si);c.stroke()});

 var my=fy+R*.22;c.strokeStyle=ink;c.fillStyle=ink;c.lineWidth=lw;

 if(S.heart<.5&&!/^(laugh|scared|sleepy)$/.test(md)&&S.mh>.012){var hw=R*S.mw,hh=R*S.mh;if(/happy|love|proud|playful|excited/.test(md))hw*=1.12;

  c.save();c.translate(fx,my+R*.05);c.beginPath();c.moveTo(-hw,-hh*.12);c.quadraticCurveTo(0,-hh*.38,hw,-hh*.12);c.bezierCurveTo(hw*.95,hh,-hw*.95,hh,-hw,-hh*.12);c.fill();c.restore()}

 else if(/^(happy|love|proud|playful)$/.test(md)){qe(fx-R*.17,my-R*.07,R*.34,R*.2,200,140);c.stroke()}

 else if(md==="laugh"||md==="excited"){var bg=md==="laugh"?1+.2*sin(t*18):1,ww=md==="laugh"?.13:.14;qe(fx-R*ww*bg,my-R*.03,R*ww*2*bg,R*.2*bg,180,180);c.closePath();c.fill()}

 else if(md==="sad"){c.beginPath();c.moveTo(fx-R*.14,my+R*.1);c.quadraticCurveTo(fx,my-R*.06,fx+R*.14,my+R*.1);c.stroke()}

 else if(md==="surprised"){c.beginPath();c.ellipse(fx,my+R*.05,R*.04,R*.058,0,0,2*PI);c.fill()}

 else if(md==="curious"||md==="thinking"){c.beginPath();c.moveTo(fx-R*.05,my+R*.05);c.lineTo(fx+R*.09,my+R*.03);c.stroke()}

 else if(md==="sleepy"){var rz=R*(.03+.012*sin(t*1.2));c.beginPath();c.ellipse(fx,my+R*.05,rz,rz*1.2,0,0,2*PI);c.stroke()}

 else if(md==="shy"){qe(fx-R*.06,my-R*.02,R*.12,R*.08,200,140);c.stroke()}

 else{qe(fx-R*.1,my-R*.04,R*.2,R*.12,210,120);c.stroke()}}

function overlays(cx,cy,R,md,t){

 if(S.dance>.5){c.font=Math.max(8,R*.24|0)+"px 'Segoe UI Symbol',sans-serif";for(var k=0;k<2;k++){var ph=(t*.5+k*.5)%1;c.fillStyle="rgba(255,173,122,"+sin(PI*ph)*.9+")";c.fillText(k?"♪":"♫",cx+R*(.95+.3*k),cy-R*(.3+1.1*ph))}}

 if(md==="thinking"){for(var i=0;i<3;i++){var b=max(0,sin(t*6-i*.9))*R*.12;c.fillStyle="rgba(200,190,185,.85)";c.beginPath();c.arc(cx+R*.45+i*R*.22,cy-R*.98-b,R*.07,0,2*PI);c.fill()}}

 else if(md==="sleepy"){for(var z=0;z<3;z++){var q=(t*.3+z/3)%1;c.fillStyle="rgba(205,190,175,"+Math.pow(sin(PI*q),1.4)*.92+")";c.font="bold "+(R*(.2+.12*z)|0)+"px sans-serif";c.fillText("z",cx+R*(.3+.35*q),cy-R*(1+.9*q)-z*R*.05)}}

 else if(md==="surprised"){c.fillStyle="rgb(230,90,60)";c.font="bold "+(R*.45|0)+"px sans-serif";c.fillText("!",cx-R*.12,cy-R)}

 if(md==="proud"){c.font=(R*.22|0)+"px 'Segoe UI Symbol',sans-serif";for(var s=0;s<3;s++){var f=(t*.7+s/3)%1,an=-PI*.15-s*.55,rd=R*(1.05+.15*f);c.fillStyle="rgba(255,205,90,"+sin(f*PI)+")";c.fillText("✦",cx+cos(an)*rd,cy-R*.2+sin(an)*rd)}}}

// One scheduled animation frame at a time. A hidden tab, hidden canvas, or
// non-intersecting canvas immediately stops the loop; the last drawing remains.
function stop(){if(raf)cancelAnimationFrame(raf);raf=0;drawing=false;S.hidden=true}
function frame(){
 raf=0;
 if(!enabled||!inView||document.hidden||cv.hidden){stop();return}
 S.hidden=false;draw();frames++;
 if(!raf)raf=requestAnimationFrame(frame)
}
function start(){
 if(!enabled||!inView||document.hidden||cv.hidden||drawing)return;
 S.hidden=false;S.last=now();drawing=true;frame()
}
function reconcile(){if(enabled&&inView&&!document.hidden&&!cv.hidden)start();else stop()}
function checkView(){var r=cv.getBoundingClientRect();inView=r.width>0&&r.height>0&&r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth;reconcile()}
function pointer(e){
 if(!enabled||!inView)return;
 S.gmx=e.clientX/Math.max(1,innerWidth);S.gmy=e.clientY/Math.max(1,innerHeight)
}
addEventListener("pointermove",pointer,{passive:true});
addEventListener("pointerdown",pointer,{passive:true});
addEventListener("resize",checkView,{passive:true});
if("IntersectionObserver" in window){
 var watcher=new IntersectionObserver(function(entries){
   inView=entries[0].isIntersecting;reconcile()
 });
 watcher.observe(cv)
}else addEventListener("scroll",checkView,{passive:true});
document.addEventListener("visibilitychange",reconcile);
S.appear=opt.appear?now():-9;
checkView();
return {
 start:start,
 resize:checkView,
 setEnabled:function(on){enabled=!!on;if(enabled)checkView();else stop()},
 get visible(){return enabled&&inView},
 set visible(on){inView=!!on;reconcile()},
 setMood:function(m,secs,then){
   if(m==="talk"){S.talking=true;m="happy"}else S.talking=false;
   if(!secs)baseMood=m;
   S.mood=m;S.next=then||baseMood;S.until=secs?now()+secs:0;
   if(!secs&&m==="idle")nextAmbient=now()+3.4;
 },
 pet:function(){if(!enabled)return;S.talking=false;S.mood="happy";S.next=baseMood;S.until=now()+1.6;S.sqv+=.24},
 dance:function(on){S.danceOn=!!on},
 jump:function(){if(enabled&&S.jh===0)S.jv=2200*.27*(cv.width/600)},
 yearScene:function(i){if(i===Y.scene)return;Y.scene=i;Y.start=now();if(i<0){Y.face=null;Y.previous=null}},
 spin:function(hexc){
   if(!enabled||!/^#[0-9a-f]{6}$/i.test(hexc))return;
   // Preserve the earlier color animation even when a user switches quickly.
   // Determine the current interpolated color before starting a new smooth turn.
   var su=(now()-S.spin)/1.2;var current=S.from&&su>=0&&su<=1
       ?su<.5?S.from:mix(S.from,S.color,smooth((su-.5)*2)):S.color;
   S.from=current.slice();S.color=hex(hexc);S.spin=now();
   S.talking=false;S.mood="happy";S.next=baseMood;S.until=now()+1.6
 },
 color:function(){return S.color.slice()},
 getStats:function(){return {frames:frames,visible:enabled&&inView,running:drawing,mood:mood(),turning:now()-S.spin>=0&&now()-S.spin<=1.2,color:S.color.slice()}}
};
}
return {create:create};
})();
