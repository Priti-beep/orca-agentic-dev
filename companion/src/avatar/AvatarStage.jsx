import { useEffect, useState } from 'react';
import { Sparkles } from 'lucide-react';

export const moods = [
 {id:'neutral',label:'Neutral',note:'I’m right here.'},
 {id:'happy',label:'Happy',note:'That makes me happy!'},
 {id:'sad',label:'Sad',note:'I’m here with you.'},
 {id:'angry',label:'Angry',note:'That sounds frustrating.'},
 {id:'surprised',label:'Surprised',note:'Oh! I didn’t expect that!'},
 {id:'curious',label:'Curious',note:'Tell me more…'},
 {id:'shy',label:'Shy',note:'Ehehe…'},
 {id:'sleepy',label:'Sleepy',note:'Just a little sleepy…'},
 {id:'playful',label:'Playful',note:'Hehe, got you!'}
];

export default function AvatarStage({mood='neutral',speaking=false,listening=false,onMoodChange}){
 const active=moods.find(m=>m.id===mood)||moods[0];
 const [frame,setFrame]=useState(0);
 useEffect(()=>{
   setFrame(0);
   const id=window.setInterval(()=>setFrame(v=>(v+1)%6),180);
   return ()=>window.clearInterval(id);
 },[mood]);
 return <section className={`orca-stage mood-${mood} ${speaking?'is-speaking':''} ${listening?'is-listening':''}`}>
  <div className="room-scene"><div className="window-glow"/><div className="window-grid"/><div className="room-lamp"/><div className="room-plant">✿</div><div className="room-bokeh b1"/><div className="room-bokeh b2"/><div className="room-bokeh b3"/></div>
  <div className="stage-status"><span>♡ ORCA · {active.id}</span><small>{listening?'LISTENING':speaking?'SPEAKING':'PRESENT WITH YOU'}</small></div>
  <div className={`anime-portrait frame-${frame}`}>
   <div className="portrait-sprite" style={{'--sprite-x':(moods.findIndex(m=>m.id===mood)%3)*50+'%','--sprite-y':Math.floor(moods.findIndex(m=>m.id===mood)/3)*50+'%'}}/>
   <i className="hair-strand strand-a"/><i className="hair-strand strand-b"/>
   <i className="eye-blink eye-left"/><i className="eye-blink eye-right"/>
   <div className="portrait-shine"/>
  </div>
  <div className="stage-message"><b>{listening?'I’m listening…':speaking?'…':active.note}</b><Sparkles size={14}/></div>
  <div className="stage-bottom-label"><span className="online-dot"/> ORCA <span>/</span> {active.label.toUpperCase()}</div>
  <div className="stage-frame-progress"><i style={{transform:`scaleX(${(frame+1)/6})`}}/></div>
 </section>
}
