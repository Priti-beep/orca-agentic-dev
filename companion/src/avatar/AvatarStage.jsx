import { useEffect, useState } from 'react';
import { Sparkles } from 'lucide-react';

export const moods = [
 {id:'neutral',label:'Neutral',note:'I’m right here.'},
 {id:'happy',label:'Happy',note:'That makes me happy!'},
 {id:'sad',label:'Sad',note:'I’m here with you.'},
 {id:'angry',label:'Angry',note:'That sounds frustrating!'},
 {id:'surprised',label:'Surprised',note:'Oh! I didn’t expect that!'},
 {id:'curious',label:'Curious',note:'Tell me more…'},
 {id:'shy',label:'Shy',note:'Ehehe…'},
 {id:'sleepy',label:'Sleepy',note:'Just a little sleepy…'},
 {id:'playful',label:'Playful',note:'Hehe, got you!'}
];

export default function AvatarStage({mood='neutral',speaking=false,listening=false}){
 const active=moods.find(m=>m.id===mood)||moods[0];
 const [phase,setPhase]=useState(0);
 useEffect(()=>{
  setPhase(0);
  const timer=window.setInterval(()=>setPhase(p=>(p+1)%8),260);
  return ()=>window.clearInterval(timer);
 },[mood]);
 return <section className={`orca-stage mood-${mood} ${speaking?'is-speaking':''} ${listening?'is-listening':''} face-phase-${phase}`}>
  <div className="room-scene"><div className="window-glow"/><div className="window-grid"/><div className="room-lamp"/><div className="room-plant">✿</div><div className="room-bokeh b1"/><div className="room-bokeh b2"/><div className="room-bokeh b3"/></div>
  <div className="stage-status"><span>♡ ORCA · {active.id}</span><small>{listening?'LISTENING':speaking?'SPEAKING':'PRESENT WITH YOU'}</small></div>
  <div className="anime-portrait">
   <div className="portrait-sprite" style={{'--sprite-x':(moods.findIndex(m=>m.id===mood)%3)*50+'%','--sprite-y':Math.floor(moods.findIndex(m=>m.id===mood)/3)*50+'%'}}/>
   <svg className="face-animation" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
    <g className="animated-eyes">
     <path className="lid lid-left" d="M38 45 Q43 41 48 45" />
     <path className="lid lid-right" d="M58 46 Q64 42 69 46" />
     <path className="eye-glint glint-left" d="M42 44 l1.5 2 M45 44 l1 2" />
     <path className="eye-glint glint-right" d="M62 45 l1.5 2 M65 45 l1 2" />
    </g>
    <g className="animated-mouth">
     <path className="mouth-line" d="M49 72 Q54 75 59 72"/>
     <ellipse className="mouth-open" cx="54" cy="73" rx="3.2" ry="1.2"/>
    </g>
    <path className="cheek-blush blush-left" d="M32 60 q5 -2 8 0" />
    <path className="cheek-blush blush-right" d="M65 60 q5 -2 8 0" />
   </svg>
   <i className="hair-strand strand-a"/><i className="hair-strand strand-b"/>
   <div className="portrait-shine"/>
  </div>
  <div className="stage-message"><b>{listening?'I’m listening…':speaking?'…':active.note}</b><Sparkles size={14}/></div>
  <div className="stage-bottom-label"><span className="online-dot"/> ORCA <span>/</span> {active.label.toUpperCase()}</div>
  <div className="stage-frame-progress"><i style={{transform:`scaleX(${(phase+1)/8})`}}/></div>
 </section>
}
