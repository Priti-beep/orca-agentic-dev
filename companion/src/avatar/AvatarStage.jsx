import { useEffect, useState } from 'react';

const moods = [
  { id:'neutral', label:'Neutral', note:'A calm little hello', pos:'0% 0%' },
  { id:'happy', label:'Happy', note:'That makes me happy!', pos:'50% 0%' },
  { id:'sad', label:'Sad', note:'I’m right here with you.', pos:'100% 0%' },
  { id:'angry', label:'Angry', note:'Okay… that is frustrating.', pos:'0% 50%' },
  { id:'surprised', label:'Surprised', note:'Oh! I didn’t expect that!', pos:'50% 50%' },
  { id:'curious', label:'Curious', note:'Tell me more…', pos:'100% 50%' },
  { id:'shy', label:'Shy', note:'Ehehe…', pos:'0% 100%' },
  { id:'sleepy', label:'Sleepy', note:'Just a little sleepy…', pos:'50% 100%' },
  { id:'playful', label:'Playful', note:'Hehe, got you!', pos:'100% 100%' }
];

export default function AvatarStage({ mood='neutral', speaking=false, listening=false, onMoodChange }) {
  const valid = moods.some(item => item.id === mood) ? mood : 'neutral';
  const [shown, setShown] = useState(valid);
  const [previous, setPrevious] = useState(valid);
  const [settled, setSettled] = useState(true);

  useEffect(() => {
    if (valid === shown) return;
    setPrevious(shown);
    setShown(valid);
    setSettled(false);
    const timer = window.setTimeout(() => setSettled(true), 520);
    return () => window.clearTimeout(timer);
  }, [valid, shown]);

  const current = moods.find(item => item.id === shown) || moods[0];
  const old = moods.find(item => item.id === previous) || moods[0];

  return <div className={`avatar-stage pixel-avatar-stage ${speaking?'is-speaking':''} ${listening?'is-listening':''}`}>
    <div className="pixel-stage-glow"/>
    <div className="pixel-spark spark-one">✦</div><div className="pixel-spark spark-two">✧</div><div className="pixel-spark spark-three">·</div>
    <div className="pixel-character-wrap">
      <div className="pixel-character-frame" aria-label={`ORCA pixel anime avatar, ${current.label} expression`} role="img">
        <div className="pixel-expression previous" style={{backgroundPosition:old.pos,opacity:settled?0:1}}/>
        <div className="pixel-expression current" style={{backgroundPosition:current.pos,opacity:settled?1:0}}/>
        <div className="pixel-hair-overlay" style={{backgroundPosition:current.pos}} aria-hidden="true"/>
        <div className="pixel-blink" aria-hidden="true"><i/><i/></div>
      </div>
      <div className="pixel-name-tag">♡ ORCA · {current.label.toUpperCase()}</div>
    </div>
    <div className="pixel-speech">{listening?'I’m listening…':speaking?'…':current.note}</div>
    <div className="avatar-mood-dots" aria-label="Expression preview">
      {moods.map(item=><button key={item.id} className={item.id===valid?'selected':''} onClick={()=>onMoodChange?.(item.id)} title={item.label} aria-label={`Preview ${item.label} expression`}/>)}
    </div>
    <div className="stage-caption"><span className="live-dot"/> ORCA <span className="caption-divider">/</span> {listening?'LISTENING':speaking?'SPEAKING':current.label.toUpperCase()}</div>
  </div>;
}
