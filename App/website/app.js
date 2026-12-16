// ===== SHARED SCRIPT for the child screens: speech, saving to the server, gentle sounds and confetti =====
const APP = (() => {
  const lang = document.documentElement.lang;
  const csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  const calm = document.body.classList.contains("calm");

  // Send JSON to the server with the form-protection token; returns the JSON reply
  async function post(url, data) {
    const reply = await fetch(url, { method: "POST", body: JSON.stringify(data),
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf } });
    if (!reply.ok) throw new Error(`Saving failed (${reply.status}) for ${url}`);
    return reply.json();
  }

  // Speech: Arabic uses recorded words (data/Arabic_Audio), because many devices have no Arabic voice;
  // English, or a word without a recording, uses the device's own voice of the right language.
  let playing = null;
  function deviceVoice(text) {
    if (!("speechSynthesis" in window)) return;
    const utterance = new SpeechSynthesisUtterance(text);
    const code = lang === "ar" ? "ar" : "en";
    utterance.lang = lang === "ar" ? "ar-SA" : "en-US";
    utterance.voice = speechSynthesis.getVoices().find(v => v.lang.toLowerCase().startsWith(code)) || null;
    utterance.rate = 0.7;                        // clearly slower than normal: easier to follow and calmer
    speechSynthesis.cancel();
    speechSynthesis.speak(utterance);
  }
  function say(text, recordings = []) {
    if (playing) playing.pause();
    if ("speechSynthesis" in window) speechSynthesis.cancel();
    if (lang !== "ar" || !recordings.length) return deviceVoice(text);
    let i = 0;
    const next = () => {
      if (i >= recordings.length) return;
      playing = new Audio(recordings[i++]);
      playing.onended = next;
      playing.onerror = () => deviceVoice(text);
      playing.play().catch(() => deviceVoice(text));
    };
    next();
  }

  // A soft two-note chime for a right answer (quiet, no harsh "wrong" sound at all)
  let audio = null;
  function chime(up = false) {
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      const notes = up ? [523, 659, 784] : [523, 659];
      notes.forEach((f, i) => {
        const osc = audio.createOscillator(), gain = audio.createGain(), at = audio.currentTime + i * 0.13;
        osc.type = "sine"; osc.frequency.value = f;
        gain.gain.setValueAtTime(0.0001, at);
        gain.gain.exponentialRampToValueAtTime(0.08, at + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.35);
        osc.connect(gain).connect(audio.destination); osc.start(at); osc.stop(at + 0.4);
      });
    } catch (error) { console.warn("Sound is not available on this device:", error); }
  }

  // Confetti for a level-up (never in calm mode)
  function confetti() {
    if (calm || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const canvas = document.createElement("canvas");
    canvas.id = "confetti"; canvas.width = innerWidth; canvas.height = innerHeight;
    document.body.append(canvas);
    const ctx = canvas.getContext("2d"), colors = ["#f5b93a", "#5b43b0", "#2a7a57", "#2f6db0", "#ef7d6b"];
    const bits = Array.from({ length: 70 }, () => ({ x: Math.random() * innerWidth, y: -20 - Math.random() * innerHeight / 2,
      s: 6 + Math.random() * 6, v: 2 + Math.random() * 3, r: Math.random() * 6, c: colors[Math.floor(Math.random() * 5)] }));
    let frame = 0;
    (function draw() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      bits.forEach(b => { b.y += b.v; b.r += 0.1; ctx.save(); ctx.translate(b.x + Math.sin(b.r) * 10, b.y); ctx.rotate(b.r);
                          ctx.fillStyle = b.c; ctx.fillRect(-b.s / 2, -b.s / 4, b.s, b.s / 2); ctx.restore(); });
      if (frame++ < 170) requestAnimationFrame(draw); else canvas.remove();
    })();
  }

  // A right answer: a small burst of stars from the card itself (short, soft, never full-screen)
  function celebrate(element, count = 12) {
    element.classList.add("got-it");
    if (calm || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const box = element.getBoundingClientRect(), shapes = ["⭐", "✨", "💫"];
    for (let i = 0; i < count; i++) {
      const star = document.createElement("span"), angle = (Math.PI * 2 * i) / count, reach = 90 + Math.random() * 60;
      star.className = "burst"; star.textContent = shapes[i % shapes.length];
      star.style.left = `${box.left + box.width / 2}px`; star.style.top = `${box.top + box.height / 2}px`;
      star.style.setProperty("--dx", `${Math.cos(angle) * reach}px`); star.style.setProperty("--dy", `${Math.sin(angle) * reach}px`);
      document.body.append(star);
      setTimeout(() => star.remove(), 1000);
    }
  }

  // A wrong answer: no shaking, no red, no sound; the right picture glows gently with a pointing hand
  function guide(element) {
    element.classList.add("look-here");
  }

  function replay(element, name) {                 // restart a CSS animation (pop, shake)
    element.classList.remove(name); void element.offsetWidth; element.classList.add(name);
  }

  return { lang, post, say, chime, confetti, celebrate, guide, replay };
})();
