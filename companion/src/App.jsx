import { useEffect, useMemo, useRef, useState } from 'react';
import { AudioLines, AudioWaveform, CircleStop, Mic, MicOff, Send, Settings2, Volume2, VolumeX, Waves } from 'lucide-react';
import AvatarStage from './avatar/AvatarStage.jsx';

const API_DEFAULT = 'http://127.0.0.1:8000';
const initialMessages = [{ role: 'orca', text: 'Hey. I’m here. What’s on your mind?' }];
const moodWords = {
  happy: ['happy','great','wonderful','excited','awesome','thank you','love this'],
  sad: ['sad','upset','lonely','miss','hurt','empty','sorry'],
  curious: ['why','how','what if','curious','wonder','explain'],
  surprised: ['wow','really','seriously','unbelievable','surprised'],
  thoughtful: ['think','consider','maybe','complicated','decision'],
};
function inferMood(text) {
  const lower = text.toLowerCase();
  for (const [mood, words] of Object.entries(moodWords)) if (words.some(word => lower.includes(word))) return mood;
  return 'calm';
}
function getSpeechRecognition() {
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

export default function App() {
  const [api, setApi] = useState(() => localStorage.getItem('orca-companion-api') || API_DEFAULT);
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState(initialMessages);
  const [mood, setMood] = useState('calm');
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [status, setStatus] = useState('Connect your local ORCA service to start a conversation.');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const recognitionRef = useRef(null);
  const bottomRef = useRef(null);
  const speechSupported = useMemo(() => Boolean(getSpeechRecognition()), []);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, busy]);
  useEffect(() => () => { window.speechSynthesis?.cancel(); recognitionRef.current?.stop(); }, []);

  const speak = (text) => {
    if (!voiceEnabled || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices();
    const preferred = voices.find(v => /female|samantha|aria|jenny|zira|google.*english/i.test(v.name));
    if (preferred) utterance.voice = preferred;
    utterance.rate = 0.96; utterance.pitch = 1.08;
    utterance.onstart = () => setSpeaking(true);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utterance);
  };

  const sendMessage = async (raw = draft) => {
    const text = raw.trim();
    if (!text || busy) return;
    setDraft(''); setBusy(true); setStatus('ORCA is thinking…');
    setMessages(prev => [...prev, { role: 'you', text }]);
    const nextMood = inferMood(text); setMood(nextMood);
    try {
      const response = await fetch(`${api.replace(/\/$/, '')}/api/agent/atlas/respond`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, context: 'You are ORCA, a personal companion. Reply warmly and naturally. Stay in character. Conversation mood: ' + nextMood })
      });
      if (!response.ok) {
        const detail = await response.text();
        throw new Error(`ORCA service returned ${response.status}: ${detail.slice(0, 180)}`);
      }
      const data = await response.json();
      const answer = data.text || data.response || 'I’m here, but I could not form a response.';
      setMessages(prev => [...prev, { role: 'orca', text: answer }]);
      setMood(inferMood(answer));
      setStatus('Connected · ORCA is ready.');
      speak(answer);
    } catch (error) {
      setMessages(prev => [...prev, { role: 'system', text: error.message + ' Check the API URL and make sure the local backend is running.' }]);
      setStatus('Connection issue · check your local backend.');
    } finally { setBusy(false); }
  };

  const startListening = () => {
    const Recognition = getSpeechRecognition();
    if (!Recognition) { setStatus('Speech recognition is not available in this browser. Try Chrome or Edge.'); return; }
    const recognition = new Recognition();
    recognition.lang = 'en-IN'; recognition.interimResults = true; recognition.continuous = false;
    recognition.onstart = () => { setListening(true); setStatus('Listening… speak naturally.'); };
    recognition.onresult = event => {
      const transcript = Array.from(event.results).map(result => result[0].transcript).join('');
      setDraft(transcript);
      if (event.results[event.results.length - 1].isFinal) { setListening(false); sendMessage(transcript); }
    };
    recognition.onerror = event => { setListening(false); setStatus('Microphone: ' + event.error); };
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    recognition.start();
  };

  const stopVoice = () => { recognitionRef.current?.stop(); window.speechSynthesis?.cancel(); setListening(false); setSpeaking(false); };

  return <main className="app-shell">
    <header className="topbar">
      <a className="brand" href="#"><span className="brand-mark">O</span><span><b>ORCA</b><small>PERSONAL COMPANION</small></span></a>
      <div className="top-actions"><span className="connection"><i /> LOCAL SESSION</span><button className="icon-button" title="Settings" onClick={() => setSettingsOpen(v => !v)}><Settings2 size={18}/></button></div>
    </header>
    {settingsOpen && <section className="settings-panel"><label>ORCA API endpoint<input value={api} onChange={e => { setApi(e.target.value); localStorage.setItem('orca-companion-api', e.target.value); }} placeholder="http://127.0.0.1:8000"/></label><p>Only the API address is saved in this browser. Never paste API keys here.</p></section>}
    <section className="workspace">
      <section className="character-column">
        <div className="section-kicker">YOUR COMPANION <span>01 / PRESENCE</span></div>
        <AvatarStage mood={mood} speaking={speaking} listening={listening}/>
        <div className="presence-row"><div><b>ORCA</b><span>{listening ? 'Listening to you' : speaking ? 'Speaking with you' : busy ? 'Thinking through it' : 'Here with you'}</span></div><span className="mood-chip">{mood}</span></div>
        <div className="voice-controls">
          <button className={listening ? 'voice-button active' : 'voice-button'} onClick={listening ? stopVoice : startListening} title={speechSupported ? 'Speak to ORCA' : 'Speech recognition unavailable'}>{listening ? <AudioWaveform/> : <Mic/>}<span>{listening ? 'Listening…' : 'Talk to ORCA'}</span></button>
          <button className="round-button" onClick={() => setVoiceEnabled(v => !v)} title={voiceEnabled ? 'Mute voice' : 'Enable voice'}>{voiceEnabled ? <Volume2/> : <VolumeX/>}</button>
          {(speaking || listening) && <button className="round-button" onClick={stopVoice} title="Stop voice"><CircleStop/></button>}
        </div>
        <p className="privacy-note"><Waves size={13}/> Uses voices installed in your browser. Voice availability varies by device.</p>
      </section>
      <section className="chat-column">
        <div className="section-kicker">CONVERSATION <span>02 / CHAT</span></div>
        <div className="chat-panel">
          <div className="chat-header"><div><b>A little space for us.</b><span>Talk, type, or just think out loud.</span></div><AudioLines size={20}/></div>
          <div className="messages">{messages.map((message, index) => <article key={index} className={`message ${message.role}`}><span className="message-author">{message.role === 'you' ? 'YOU' : message.role === 'orca' ? 'ORCA' : 'NOTICE'}</span><p>{message.text}</p></article>)}{busy && <div className="typing"><i/><i/><i/> ORCA is thinking</div>}<div ref={bottomRef}/></div>
          <form className="composer" onSubmit={e => { e.preventDefault(); sendMessage(); }}><input value={draft} onChange={e => setDraft(e.target.value)} placeholder="Say something to ORCA…" aria-label="Message ORCA"/><button type="submit" disabled={!draft.trim() || busy} aria-label="Send message"><Send size={18}/></button></form>
        </div>
        <div className="chat-footer"><span>{status}</span><span>PRIVATE · LOCAL BROWSER UI</span></div>
      </section>
    </section>
    <footer><span>ORCA COMPANION · EARLY ACCESS</span><span>ONE COMPANION. MANY WAYS TO CONNECT.</span></footer>
  </main>;
}