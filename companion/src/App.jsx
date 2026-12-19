import { useEffect, useRef, useState } from 'react';
import { AudioWaveform, CircleStop, Mic, Send, Settings2, Volume2, VolumeX, Waves, Sparkles } from 'lucide-react';
import AvatarStage from './avatar/AvatarStage.jsx';

const moods = ['neutral','happy','sad','angry','surprised','curious','shy','sleepy','playful'];
const moodWords = { happy:['happy','great','wonderful','excited','awesome','thank you','love this'], sad:['sad','upset','lonely','miss','hurt','empty','sorry'], curious:['why','how','what if','curious','wonder','explain'], surprised:['wow','really','seriously','unbelievable'], angry:['angry','furious','annoyed','frustrated'], shy:['shy','embarrassed','blush'], sleepy:['sleepy','tired','good night'], playful:['haha','lol','tease','joke'] };
function inferMood(text) { const lower=text.toLowerCase(); for(const [mood,words] of Object.entries(moodWords)) if(words.some(w=>lower.includes(w))) return mood; return 'neutral'; }
const replies = { happy:'Hehe, your happiness is contagious. Tell me everything! 💗', sad:'I’m here with you. You don’t have to pretend everything is okay.', curious:'That’s an interesting thought. Let’s explore it together.', surprised:'Wait, really?! Tell me what happened!', angry:'That sounds frustrating. Want to talk through it?', shy:'Ehehe… you’re making me blush.', sleepy:'A soft, quiet moment sounds nice. Take a breath.', playful:'Hehe! I knew you had that mischievous side.', neutral:'I’m listening. Tell me a little more.' };
const initial=[{role:'orca',text:'Hey! I’m ORCA. Pick an expression below, or tell me what’s on your mind. 💗'}];
function loadMessages(){try{return JSON.parse(localStorage.getItem('orca-browser-messages'))||initial}catch{return initial}}
export default function App(){
 const [draft,setDraft]=useState(''),[messages,setMessages]=useState(loadMessages),[mood,setMood]=useState('neutral'),[recording,setRecording]=useState(false),[speaking,setSpeaking]=useState(false),[voiceEnabled,setVoiceEnabled]=useState(false),[settingsOpen,setSettingsOpen]=useState(false),[demoMode,setDemoMode]=useState(true);
 const bottom=useRef(null),recorder=useRef(null),stream=useRef(null);
 useEffect(()=>{localStorage.setItem('orca-browser-messages',JSON.stringify(messages.slice(-80)));bottom.current?.scrollIntoView({behavior:'smooth'});},[messages]);
 const send=()=>{const text=draft.trim();if(!text)return;const next=inferMood(text);setMood(next);setMessages(old=>[...old,{role:'you',text},{role:'orca',text:replies[next]}]);setDraft('');};
 const speak=()=>{if(!voiceEnabled||!('speechSynthesis'in window))return;const last=messages.filter(m=>m.role==='orca').at(-1);if(!last)return;const u=new SpeechSynthesisUtterance(last.text);u.onstart=()=>setSpeaking(true);u.onend=()=>setSpeaking(false);speechSynthesis.speak(u);};
 const toggleMic=async()=>{if(recording){recorder.current?.stop();setRecording(false);return;}if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)return;try{const s=await navigator.mediaDevices.getUserMedia({audio:true});stream.current=s;const r=new MediaRecorder(s);recorder.current=r;r.onstop=()=>{s.getTracks().forEach(t=>t.stop());stream.current=null;setMessages(old=>[...old,{role:'system',text:'Microphone preview captured. Voice transcription will be connected when you choose the backend.'}]);};r.start();setRecording(true);}catch{setMessages(old=>[...old,{role:'system',text:'Microphone permission was not available.'}]);}};
 const stopVoice=()=>{if(recorder.current?.state==='recording')recorder.current.stop();speechSynthesis?.cancel?.();setRecording(false);setSpeaking(false);};
 return <main className="app-shell">
  <header className="topbar"><a className="brand" href="#"><span className="brand-mark">O</span><span><b>ORCA</b><small>PERSONAL COMPANION</small></span></a><div className="top-actions"><span className="connection"><i/> FRONTEND PREVIEW</span><button className="icon-button" title="Settings" onClick={()=>setSettingsOpen(v=>!v)}><Settings2 size={18}/></button></div></header>
  {settingsOpen&&<section className="settings-panel"><b>Frontend preview</b><p>Chat replies and mood detection are local demo behavior. No backend or external AI service is connected.</p><label className="toggle-row"><input type="checkbox" checked={voiceEnabled} onChange={e=>setVoiceEnabled(e.target.checked)}/> Enable browser text-to-speech</label></section>}
  <section className="workspace">
   <section className="character-column"><div className="section-kicker">YOUR COMPANION <span>01 / PRESENCE</span></div>
    <AvatarStage mood={mood} speaking={speaking} listening={recording} onMoodChange={setMood}/>
    <div className="presence-row"><div><b>ORCA</b><span>{recording?'Listening':speaking?'Speaking':'Here with you'}</span></div><span className="mood-chip">{mood}</span></div>
    <div className="voice-controls"><button className={recording?'voice-button active':'voice-button'} onClick={toggleMic}>{recording?<AudioWaveform/>:<Mic/>}<span>{recording?'Stop preview':'Microphone preview'}</span></button><button className="round-button" onClick={()=>setVoiceEnabled(v=>!v)} title="Toggle voice"><Volume2/></button>{(recording||speaking)&&<button className="round-button" onClick={stopVoice} title="Stop"><CircleStop/></button>}</div>
    <p className="privacy-note"><Waves size={13}/> Frontend-only preview · no backend calls or API keys.</p>
   </section>
   <section className="chat-column"><div className="section-kicker">CONVERSATION <span>02 / CHAT</span></div><div className="chat-panel"><div className="chat-header"><div><b>A little space for us.</b><span>Try a message or preview any expression.</span></div><Sparkles size={20}/></div>
    <div className="messages">{messages.map((m,i)=><article key={i} className={`message ${m.role}`}><span className="message-author">{m.role==='you'?'YOU':m.role==='orca'?'ORCA':'NOTICE'}</span><p>{m.text}</p></article>)}<div ref={bottom}/></div>
    <form className="composer" onSubmit={e=>{e.preventDefault();send();}}><input value={draft} onChange={e=>setDraft(e.target.value)} placeholder="Say something to ORCA…" aria-label="Message ORCA"/><button type="submit" disabled={!draft.trim()} aria-label="Send"><Send size={18}/></button></form>
   </div><div className="chat-footer"><span>Local demo responses · mood detection preview</span><span>BACKEND NOT CONNECTED</span></div></section>
  </section><footer><span>ORCA COMPANION · AVATAR MOTION PREVIEW</span><span>NINE EXPRESSIONS · ONE CHARACTER</span></footer>
 </main>;
}
