import { useEffect, useMemo, useRef, useState } from 'react';
import { AudioLines, AudioWaveform, CircleStop, Mic, Send, Settings2, Volume2, VolumeX, Waves } from 'lucide-react';
import AvatarStage from './avatar/AvatarStage.jsx';

const API_DEFAULT = 'http://127.0.0.1:8010';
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
function readSavedMessages() {
  try { const saved = JSON.parse(localStorage.getItem('orca-companion-history') || 'null'); return Array.isArray(saved) && saved.length ? saved.slice(-80) : initialMessages; }
  catch { return initialMessages; }
}

export default function App() {
  const [api, setApi] = useState(() => localStorage.getItem('orca-companion-api') || API_DEFAULT);
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState(readSavedMessages);
  const [mood, setMood] = useState('calm');
  const [recording, setRecording] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [status, setStatus] = useState('Start the local ORCA companion service to connect.');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const audioRef = useRef(null);
  const bottomRef = useRef(null);
  const micSupported = useMemo(() => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder), []);

  useEffect(() => { localStorage.setItem('orca-companion-history', JSON.stringify(messages.slice(-80))); bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, busy]);
  useEffect(() => () => { stopVoice(); }, []);

  const speak = async (data) => {
    if (!voiceEnabled) return;
    if (data.audio_base64) {
      try {
        const audio = new Audio('data:audio/wav;base64,' + data.audio_base64);
        audioRef.current = audio;
        audio.onplay = () => setSpeaking(true);
        audio.onended = () => setSpeaking(false);
        audio.onerror = () => setSpeaking(false);
        await audio.play();
        return;
      } catch { setSpeaking(false); }
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(data.text);
      const voices = window.speechSynthesis.getVoices();
      const preferred = voices.find(v => /female|samantha|aria|jenny|zira|google.*english/i.test(v.name));
      if (preferred) utterance.voice = preferred;
      utterance.rate = 0.96; utterance.pitch = 1.08;
      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      window.speechSynthesis.speak(utterance);
    }
  };

  const sendMessage = async (raw = draft) => {
    const text = raw.trim();
    if (!text || busy) return;
    setDraft(''); setBusy(true); setStatus('ORCA is thinking locally…');
    const nextMood = inferMood(text); setMood(nextMood);
    const updated = [...messages, { role: 'you', text }];
    setMessages(updated);
    try {
      const response = await fetch(`${api.replace(/\/$/, '')}/api/chat`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mood: nextMood, messages: updated.filter(m => m.role === 'you' || m.role === 'orca').map(m => ({ role: m.role === 'you' ? 'user' : 'assistant', content: m.text })) })
      });
      if (!response.ok) {
        const detail = await response.text();
        throw new Error(`Local ORCA returned ${response.status}: ${detail.slice(0, 180)}`);
      }
      const data = await response.json();
      const answer = data.text || 'I’m here, but I could not form a response.';
      setMessages(prev => [...prev, { role: 'orca', text: answer }]);
      setMood(data.mood || inferMood(answer));
      setStatus(data.audio_base64 ? 'Connected · local AI and local Piper voice ready.' : 'Local AI connected · using the browser’s installed voice.');
      speak(data);
    } catch (error) {
      setMessages(prev => [...prev, { role: 'system', text: error.message + ' Check that Ollama and the ORCA local API are running.' }]);
      setStatus('Local connection issue · check Ollama and the companion API.');
    } finally { setBusy(false); }
  };

  const startRecording = async () => {
    if (!micSupported) { setStatus('This browser does not support microphone recording. Try current Chrome or Edge over localhost/HTTPS.'); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mime = ['audio/webm;codecs=opus','audio/webm','audio/mp4'].find(type => MediaRecorder.isTypeSupported(type));
      const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      chunksRef.current = [];
      recorder.ondataavailable = event => { if (event.data.size) chunksRef.current.push(event.data); };
      recorder.onstop = async () => {
        stream.getTracks().forEach(track => track.stop()); streamRef.current = null;
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        if (!blob.size) { setStatus('No audio was captured. Try again.'); return; }
        setStatus('Transcribing locally with Whisper…');
        const form = new FormData();
        const ext = blob.type.includes('mp4') ? 'm4a' : 'webm';
        form.append('file', blob, 'orca-voice.' + ext);
        try {
          const response = await fetch(`${api.replace(/\/$/, '')}/api/voice/transcribe`, { method: 'POST', body: form });
          if (!response.ok) throw new Error((await response.text()).slice(0, 200));
          const result = await response.json();
          if (result.text?.trim()) { setDraft(result.text.trim()); setStatus('Voice transcribed locally · review or send your message.'); }
          else setStatus('I did not catch that. Please try speaking a little more clearly.');
        } catch (error) { setStatus('Local transcription failed: ' + error.message); }
      };
      recorderRef.current = recorder;
      recorder.start(); setRecording(true); setStatus('Recording locally… tap the microphone again when finished.');
    } catch (error) { setStatus('Microphone permission unavailable: ' + error.message); }
  };

  const stopRecording = () => {
    if (recorderRef.current?.state === 'recording') recorderRef.current.stop();
    setRecording(false);
  };
  const stopVoice = () => {
    if (recorderRef.current?.state === 'recording') recorderRef.current.stop();
    streamRef.current?.getTracks().forEach(track => track.stop());
    streamRef.current = null;
    if (audioRef.current) { audioRef.current.pause(); audioRef.current = null; }
    window.speechSynthesis?.cancel(); setRecording(false); setSpeaking(false);
  };

  return <main className="app-shell">
    <header className="topbar">
      <a className="brand" href="#"><span className="brand-mark">O</span><span><b>ORCA</b><small>PERSONAL COMPANION</small></span></a>
      <div className="top-actions"><span className="connection"><i /> LOCAL SESSION</span><button className="icon-button" title="Settings" onClick={() => setSettingsOpen(v => !v)}><Settings2 size={18}/></button></div>
    </header>
    {settingsOpen && <section className="settings-panel"><label>Local ORCA API endpoint<input value={api} onChange={e => { setApi(e.target.value); localStorage.setItem('orca-companion-api', e.target.value); }} placeholder="http://127.0.0.1:8010"/></label><p>Only the local API address and chat history are saved in this browser. No API keys are used.</p></section>}
    <section className="workspace">
      <section className="character-column">
        <div className="section-kicker">YOUR COMPANION <span>01 / PRESENCE</span></div>
        <AvatarStage mood={mood} speaking={speaking} listening={recording}/>
        <div className="presence-row"><div><b>ORCA</b><span>{recording ? 'Listening to you' : speaking ? 'Speaking with you' : busy ? 'Thinking through it' : 'Here with you'}</span></div><span className="mood-chip">{mood}</span></div>
        <div className="voice-controls">
          <button className={recording ? 'voice-button active' : 'voice-button'} onClick={recording ? stopRecording : startRecording} title="Record voice for local transcription">{recording ? <AudioWaveform/> : <Mic/>}<span>{recording ? 'Stop recording' : 'Talk to ORCA'}</span></button>
          <button className="round-button" onClick={() => setVoiceEnabled(v => !v)} title={voiceEnabled ? 'Mute voice' : 'Enable voice'}>{voiceEnabled ? <Volume2/> : <VolumeX/>}</button>
          {(speaking || recording) && <button className="round-button" onClick={stopVoice} title="Stop voice"><CircleStop/></button>}
        </div>
        <p className="privacy-note"><Waves size={13}/> Whisper transcription and Piper speech run on your local computer when configured.</p>
      </section>
      <section className="chat-column">
        <div className="section-kicker">CONVERSATION <span>02 / CHAT</span></div>
        <div className="chat-panel">
          <div className="chat-header"><div><b>A little space for us.</b><span>Talk, type, or just think out loud.</span></div><AudioLines size={20}/></div>
          <div className="messages">{messages.map((message, index) => <article key={index} className={`message ${message.role}`}><span className="message-author">{message.role === 'you' ? 'YOU' : message.role === 'orca' ? 'ORCA' : 'NOTICE'}</span><p>{message.text}</p></article>)}{busy && <div className="typing"><i/><i/><i/> ORCA is thinking</div>}<div ref={bottomRef}/></div>
          <form className="composer" onSubmit={e => { e.preventDefault(); sendMessage(); }}><input value={draft} onChange={e => setDraft(e.target.value)} placeholder="Say something to ORCA…" aria-label="Message ORCA"/><button type="submit" disabled={!draft.trim() || busy} aria-label="Send message"><Send size={18}/></button></form>
        </div>
        <div className="chat-footer"><span>{status}</span><span>LOCAL AI · LOCAL VOICE</span></div>
      </section>
    </section>
    <footer><span>ORCA COMPANION · EARLY ACCESS</span><span>ONE COMPANION. MANY WAYS TO CONNECT.</span></footer>
  </main>;
}