import { useEffect, useState } from 'react';

const moods = ['neutral','happy','sad','angry','surprised','curious','shy','sleepy','playful'];
const moodCopy = {
  neutral:'A calm little hello', happy:'That makes me happy!', sad:'I’m right here with you.', angry:'Okay… that is frustrating.', surprised:'Oh! I didn’t expect that!', curious:'Tell me more…', shy:'Ehehe…', sleepy:'Just a little sleepy…', playful:'Hehe, got you!'
};

export default function AvatarStage({ mood='neutral', speaking=false, listening=false, onMoodChange }) {
  const [blink,setBlink] = useState(false);
  const [autoMood,setAutoMood] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => { setBlink(true); setTimeout(() => setBlink(false), 150); }, 2800 + Math.random()*1800);
    return () => clearInterval(timer);
  }, []);
  const active = moods.includes(mood) ? mood : 'neutral';
  const eyeClosed = blink || active === 'sleepy' || (active === 'happy' || active === 'playful');
  return <div className={`avatar-stage anime-stage mood-${active} ${speaking?'is-speaking':''} ${listening?'is-listening':''}`}>
    <div className="avatar-glow"/><div className="avatar-stars"><i>✦</i><i>·</i><i>✧</i></div>
    <div className="avatar-art" aria-label={`ORCA anime avatar, ${active} expression`}>
      <svg viewBox="0 0 420 500" role="img">
        <defs>
          <linearGradient id="hair" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#f5c58c"/><stop offset=".48" stopColor="#e7a17f"/><stop offset="1" stopColor="#b86f79"/></linearGradient>
          <linearGradient id="skin" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#fff0d9"/><stop offset="1" stopColor="#f1c8aa"/></linearGradient>
          <linearGradient id="shirt" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#e9a18e"/><stop offset="1" stopColor="#9d6574"/></linearGradient>
        </defs>
        <g className="body-bob">
          <path d="M74 500 Q80 414 155 395 L267 395 Q345 418 354 500Z" fill="url(#shirt)" stroke="#543b53" strokeWidth="5"/>
          <path d="M154 397 Q207 432 268 397 L252 500 L167 500Z" fill="#f1b19c" opacity=".7"/>
          <path d="M135 204 Q111 89 181 37 Q258 -14 333 73 Q387 135 353 315 Q334 405 263 430 L133 385 Q75 326 92 206Z" fill="url(#hair)" stroke="#49384d" strokeWidth="6"/>
          <path d="M112 177 Q88 77 177 29 Q235 -8 288 28 Q211 41 190 123 Q174 201 155 374 Q98 345 112 177Z" fill="#e9a080" stroke="#49384d" strokeWidth="5"/>
          <path d="M285 31 Q370 68 363 214 Q357 334 287 412 Q335 315 317 205 Q307 109 285 31Z" fill="#d98b82" stroke="#49384d" strokeWidth="5"/>
          <path d="M128 147 Q143 80 201 43 Q166 117 183 221 Q195 286 149 345 Q115 282 128 147Z" fill="#f0b18b" stroke="#49384d" strokeWidth="4"/>
          <path d="M176 49 Q222 21 263 39 Q228 92 235 180 Q236 242 199 278 Q209 185 176 49Z" fill="#efb18b" stroke="#49384d" strokeWidth="4"/>
          <path d="M259 39 Q310 57 322 120 Q292 100 278 148 Q269 189 248 226 Q262 135 259 39Z" fill="#e7a080" stroke="#49384d" strokeWidth="4"/>
          <path d="M134 181 Q146 104 204 83 Q260 56 311 111 Q340 148 324 262 Q313 357 243 389 Q167 402 124 327 Q103 263 134 181Z" fill="url(#skin)" stroke="#49384d" strokeWidth="5"/>
          <path d="M129 190 Q120 98 196 44 Q165 121 187 211 Q161 185 152 260 Q142 311 167 366 Q112 321 129 190Z" fill="#efb18c" stroke="#49384d" strokeWidth="4"/>
          <path d="M205 75 Q243 35 278 52 Q247 104 262 193 Q233 165 221 213 Q225 139 205 75Z" fill="#f2bf91" stroke="#49384d" strokeWidth="4"/>
          <path d="M274 78 Q332 115 321 205 Q312 281 278 337 Q299 237 274 78Z" fill="#e9a181" stroke="#49384d" strokeWidth="4"/>
          <path d="M151 145 Q164 124 187 137" fill="none" stroke="#49384d" strokeWidth="5" strokeLinecap="round"/>
          <path d="M242 133 Q269 113 296 135" fill="none" stroke="#49384d" strokeWidth="5" strokeLinecap="round"/>
          <g className={eyeClosed?'eyes closed':'eyes'}>
            <path d="M151 203 Q174 166 203 197 Q198 241 172 246 Q149 239 151 203Z" fill="#fff3df" stroke="#49384d" strokeWidth="4"/>
            <path d="M237 197 Q268 163 300 196 Q299 237 270 244 Q243 238 237 197Z" fill="#fff3df" stroke="#49384d" strokeWidth="4"/>
            <ellipse className="pupil left-pupil" cx="180" cy="211" rx="13" ry="24" fill="#a85c66"/><ellipse className="pupil" cx="274" cy="210" rx="13" ry="24" fill="#a85c66"/>
            <ellipse cx="176" cy="203" rx="5" ry="8" fill="#fff4d9"/><ellipse cx="270" cy="202" rx="5" ry="8" fill="#fff4d9"/>
            <path d="M147 198 Q174 164 207 193" fill="none" stroke="#49384d" strokeWidth="8" strokeLinecap="round"/>
            <path d="M235 191 Q270 161 304 190" fill="none" stroke="#49384d" strokeWidth="8" strokeLinecap="round"/>
          </g>
          <path className="brow brow-left" d="M151 167 Q174 155 199 169" fill="none" stroke="#49384d" strokeWidth="6" strokeLinecap="round"/>
          <path className="brow brow-right" d="M244 166 Q273 153 299 168" fill="none" stroke="#49384d" strokeWidth="6" strokeLinecap="round"/>
          <path d="M219 242 Q226 249 220 254" fill="none" stroke="#d58c83" strokeWidth="3" strokeLinecap="round"/>
          <ellipse className="blush" cx="151" cy="256" rx="24" ry="9" fill="#ec8f91" opacity=".4"/><ellipse className="blush" cx="294" cy="254" rx="24" ry="9" fill="#ec8f91" opacity=".4"/>
          <path className="mouth" d="M193 285 Q219 298 246 283 Q222 319 199 299Z" fill="#b85f6d" stroke="#704657" strokeWidth="3"/>
          <path d="M107 231 Q86 273 111 328 Q120 354 145 373" fill="none" stroke="#49384d" strokeWidth="5"/>
          <path d="M322 251 Q359 248 365 281 Q365 311 337 320" fill="url(#skin)" stroke="#49384d" strokeWidth="5"/>
          <path d="M120 94 Q133 35 183 15 M292 24 Q361 54 372 133" fill="none" stroke="#ffd9aa" strokeWidth="9" opacity=".6" strokeLinecap="round"/>
        </g>
      </svg>
    </div>
    <div className="avatar-speech">{listening ? 'I’m listening…' : speaking ? '…' : moodCopy[active]}</div>
    <div className="avatar-mood-dots">{moods.map((item,i)=><button key={item} className={item===active?'selected':''} onClick={()=>onMoodChange?.(item)} title={item} aria-label={`Preview ${item} expression`}/>)}</div>
    <div className="stage-caption"><span className="live-dot"/> ORCA <span className="caption-divider">/</span> {listening?'LISTENING':speaking?'SPEAKING':active.toUpperCase()}</div>
  </div>;
}
