import React, { useRef, useState } from "react";
import { Mic, MicOff, RotateCcw, Send, Sparkles, Volume2, VolumeX } from "lucide-react";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { api } from "../services/api";

export default function AssistantPage() {
  const { language, setLanguage, t, setProfile, ensureSession } = useApp();
  const { voiceState, setVoiceState, isMuted, toggleMute, speechError, speak, stopSpeaking, repeatLast, startListening } =
    useSpeech(language);

  const [sessionKey, setSessionKey] = useState("");
  const [inputText, setInputText] = useState("");
  const [messages, setMessages] = useState(() => [
    {
      sender: "assistant",
      text:
        language === "kn"
          ? "ನಮಸ್ಕಾರ! ನಾನು ಸ್ಕೀಮ್‌ಸಾಥಿ AI ಸಹಾಯಕ. ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು, ದಾಖಲೆಗಳು, ಅರ್ಹತೆ ಅಥವಾ ಈ ವೆಬ್‌ಸೈಟ್ ಬಳಸುವ ಬಗ್ಗೆ ಏನನ್ನಾದರೂ ಕೇಳಿ!"
          : "Hello! I'm your friendly SchemeSaathi AI Assistant. Say Hi, or ask me anything about Central/Karnataka schemes, required documents, eligibility, or how to use SchemeSaathi!",
      language,
    },
  ]);

  const endRef = useRef(null);

  const quickPrompts =
    language === "kn"
      ? ["ನಮಸ್ಕಾರ!", "PM-KISAN ಎಂದರೇನು?", "ಇದಕ್ಕೆ ಬೇಕಾದ ದಾಖಲೆಗಳೇನು?", "ಗೃಹ ಲಕ್ಷ್ಮಿ ಯೋಜನೆ", "ಲಾಗಿನ್ ಇಲ್ಲದೆ ಬಳಸಬಹುದೇ?"]
      : ["Hi!", "What is PM-KISAN?", "What are its documents?", "Tell me about Gruha Lakshmi", "Can I use this without login?"];

  const sendMessage = async (textOverride = null) => {
    const clean = (textOverride ?? inputText).trim();
    if (!clean) return;
    setInputText("");
    stopSpeaking();

    await ensureSession(language);
    setMessages((prev) => [...prev, { sender: "user", text: clean, language }]);
    setVoiceState("processing");

    try {
      const res = await api.sendChat({
        session_key: sessionKey || undefined,
        message: clean,
        language,
        mode: "assistant",
      });
      setSessionKey(res.session_key);
      if (res.language && res.language !== language) {
        setLanguage(res.language);
      }
      if (res.profile) setProfile(res.profile);

      setMessages((prev) => [...prev, { sender: "assistant", text: res.reply, language: res.language }]);
      setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
      await speak(res.reply, res.language);
    } catch {
      setVoiceState("waiting");
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-extrabold text-primary-900">
              <Sparkles className="h-6 w-6 text-secondary-700" />
              {t.nav.assistant}
            </h1>
            <p className="text-xs text-slate-500">
              Context-aware Kannada & English assistant grounded in verified scheme records.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-bold text-slate-700">
              {t.voice.states[voiceState] || t.voice.states.waiting}
            </span>
            <button
              type="button"
              onClick={repeatLast}
              className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-semibold hover:bg-slate-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              {t.voice.repeatQuestion}
            </button>
            <button
              type="button"
              onClick={stopSpeaking}
              className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-semibold hover:bg-slate-50"
            >
              <VolumeX className="h-3.5 w-3.5" />
              {t.voice.stopSpeaking}
            </button>
          </div>
        </div>

        {/* Quick prompts */}
        <div className="mt-3 flex flex-wrap gap-2">
          {quickPrompts.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => sendMessage(p)}
              className="rounded-full border border-primary-200 bg-primary-50 px-3 py-1 text-xs font-semibold text-primary-800 hover:bg-primary-100"
            >
              {p}
            </button>
          ))}
        </div>

        {/* Transcript */}
        <div className="mt-4 h-[380px] overflow-y-auto rounded-2xl border bg-slate-50 p-4 space-y-3">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.sender === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[82%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.sender === "user"
                    ? "bg-primary-700 text-white"
                    : "bg-white text-slate-800 border border-slate-200 shadow-sm"
                }`}
              >
                {m.text}
              </div>
            </div>
          ))}
          <div ref={endRef} />
        </div>

        {speechError && (
          <div className="mt-3 rounded-xl bg-amber-50 p-2.5 text-xs text-amber-900">{speechError}</div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => startListening((txt) => sendMessage(txt), language)}
            className={`flex items-center gap-2 rounded-xl px-4 py-3 text-sm font-bold text-white ${
              voiceState === "listening" ? "bg-red-600 animate-pulse" : "bg-secondary-700 hover:bg-secondary-800"
            }`}
          >
            <Mic className="h-5 w-5" />
            {voiceState === "listening" ? t.voice.states.listening : language === "kn" ? "ಮಾತನಾಡಿ" : "Speak"}
          </button>

          <button
            type="button"
            onClick={toggleMute}
            className="flex items-center gap-1 rounded-xl border px-3 py-3 text-xs font-semibold"
          >
            {isMuted ? <MicOff className="h-4 w-4 text-red-600" /> : <Volume2 className="h-4 w-4 text-primary-700" />}
            {isMuted ? t.voice.unmuteMic : t.voice.muteMic}
          </button>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="flex flex-1 gap-2 min-w-[240px]"
          >
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder={t.voice.typePlaceholder}
              className="flex-1 rounded-xl border border-slate-300 px-4 py-3 text-sm"
            />
            <button
              type="submit"
              className="flex items-center gap-1.5 rounded-xl bg-primary-700 px-5 py-3 text-sm font-bold text-white hover:bg-primary-800"
            >
              <Send className="h-4 w-4" />
              {t.voice.send}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
