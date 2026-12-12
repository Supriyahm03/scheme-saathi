import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Custom Speech Recognition + Speech Synthesis hook.
 * Implements Section 6 First-Question Audio Fix:
 * - Waits cleanly for speechSynthesis voices (with timeout fallback so it never hangs)
 * - Selects best Kannada (kn-IN) or English (en-IN / en-US) voice
 * - Never cancels the initial speech accidentally on re-render
 * - Prevents duplicate speech & overlapping audio
 */
export function useSpeech(language = "en") {
  const [voiceState, setVoiceState] = useState("waiting"); // waiting | listening | processing | speaking
  const [isMuted, setIsMuted] = useState(false);
  const [speechSupported] = useState(
    () => typeof window !== "undefined" && "speechSynthesis" in window
  );
  const [sttSupported] = useState(
    () =>
      typeof window !== "undefined" &&
      Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)
  );
  const [lastSpokenText, setLastSpokenText] = useState("");
  const [speechError, setSpeechError] = useState("");

  const recognitionRef = useRef(null);
  const voicesRef = useRef([]);
  const activeSpeakIdRef = useRef(0);
  const lastSpokenRef = useRef({ text: "", lang: "en" });

  // Load voices reliably across Chrome, Edge, Safari, and Android WebView
  const loadVoices = useCallback(() => {
    if (!speechSupported) return [];
    const list = window.speechSynthesis.getVoices();
    if (list && list.length > 0) {
      voicesRef.current = list;
    }
    return list;
  }, [speechSupported]);

  useEffect(() => {
    if (!speechSupported) return;
    loadVoices();
    const handler = () => loadVoices();
    window.speechSynthesis.addEventListener?.("voiceschanged", handler);
    return () => {
      window.speechSynthesis.removeEventListener?.("voiceschanged", handler);
    };
  }, [speechSupported, loadVoices]);

  const waitForVoices = useCallback(
    () =>
      new Promise((resolve) => {
        if (!speechSupported) return resolve([]);
        const current = loadVoices();
        if (current.length > 0) return resolve(current);

        let settled = false;
        const done = () => {
          if (settled) return;
          settled = true;
          resolve(loadVoices());
        };
        const timer = setTimeout(done, 450);
        const onChange = () => {
          clearTimeout(timer);
          window.speechSynthesis.removeEventListener?.("voiceschanged", onChange);
          done();
        };
        window.speechSynthesis.addEventListener?.("voiceschanged", onChange);
      }),
    [speechSupported, loadVoices]
  );

  const pickVoice = useCallback((voices, langCode) => {
    if (!voices || voices.length === 0) return null;
    if (langCode === "kn") {
      return (
        voices.find((v) => v.lang.toLowerCase().startsWith("kn")) ||
        voices.find((v) => v.name.toLowerCase().includes("kannada")) ||
        null
      );
    }
    return (
      voices.find((v) => v.lang.toLowerCase() === "en-in") ||
      voices.find((v) => v.lang.toLowerCase().startsWith("en-")) ||
      voices[0]
    );
  }, []);

  const stopSpeaking = useCallback(() => {
    activeSpeakIdRef.current += 1;
    if (speechSupported) {
      window.speechSynthesis.cancel();
    }
    setVoiceState((prev) => (prev === "speaking" ? "waiting" : prev));
  }, [speechSupported]);

  const speak = useCallback(
    async (text, overrideLang = null, { onEnd = null } = {}) => {
      const clean = (text || "").trim();
      if (!clean) return;
      const targetLang = overrideLang || language;
      lastSpokenRef.current = { text: clean, lang: targetLang };
      setLastSpokenText(clean);
      setSpeechError("");

      if (!speechSupported) {
        setSpeechError("Text-to-speech is not supported in this browser; please read the prompt on screen.");
        onEnd?.();
        return;
      }

      // Stop any ongoing speech cleanly before starting new utterance
      const speakId = ++activeSpeakIdRef.current;
      try {
        window.speechSynthesis.cancel();
        // Resume in case Chrome paused synthesis queue
        if (window.speechSynthesis.paused) {
          window.speechSynthesis.resume();
        }
      } catch {
        // ignore browser quirks
      }

      const voices = await waitForVoices();
      if (speakId !== activeSpeakIdRef.current) return;

      const utterance = new SpeechSynthesisUtterance(clean);
      utterance.lang = targetLang === "kn" ? "kn-IN" : "en-IN";
      utterance.rate = 0.96;
      utterance.pitch = 1.0;

      const chosen = pickVoice(voices, targetLang);
      if (chosen) {
        utterance.voice = chosen;
      }

      setVoiceState("speaking");

      utterance.onend = () => {
        if (speakId === activeSpeakIdRef.current) {
          setVoiceState("waiting");
          onEnd?.();
        }
      };
      utterance.onerror = (evt) => {
        if (speakId === activeSpeakIdRef.current) {
          setVoiceState("waiting");
          if (evt?.error !== "interrupted" && evt?.error !== "canceled") {
            setSpeechError("Audio playback could not start automatically. Tap 'Repeat Question' to hear it.");
          }
          onEnd?.();
        }
      };

      try {
        window.speechSynthesis.speak(utterance);
      } catch {
        setVoiceState("waiting");
        setSpeechError("Unable to play voice output. Please tap 'Repeat Question'.");
      }
    },
    [language, speechSupported, waitForVoices, pickVoice]
  );

  const repeatLast = useCallback(() => {
    if (lastSpokenRef.current.text) {
      speak(lastSpokenRef.current.text, lastSpokenRef.current.lang);
    }
  }, [speak]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    setVoiceState((prev) => (prev === "listening" ? "waiting" : prev));
  }, []);

  const startListening = useCallback(
    (onTranscript, overrideLang = null) => {
      setSpeechError("");
      if (isMuted) {
        setSpeechError("Microphone is muted. Unmute to speak or type your answer below.");
        return;
      }
      if (!sttSupported) {
        setSpeechError("Voice recognition is unavailable in this browser. Please type your answer below.");
        return;
      }

      // Stop TTS so assistant doesn't hear itself
      stopSpeaking();
      stopListening();

      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      const rec = new SpeechRec();
      const targetLang = overrideLang || language;
      rec.lang = targetLang === "kn" ? "kn-IN" : "en-IN";
      rec.interimResults = false;
      rec.maxAlternatives = 1;

      rec.onstart = () => setVoiceState("listening");
      rec.onresult = (event) => {
        const transcript = event.results?.[0]?.[0]?.transcript || "";
        setVoiceState("processing");
        if (transcript.trim()) {
          onTranscript(transcript.trim());
        } else {
          setVoiceState("waiting");
        }
      };
      rec.onerror = (event) => {
        setVoiceState("waiting");
        if (event.error === "not-allowed") {
          setSpeechError("Microphone permission denied. Allow microphone access or type your answer below.");
        } else if (event.error === "no-speech") {
          setSpeechError("No speech heard. Please try again or type your answer below.");
        } else if (event.error !== "aborted") {
          setSpeechError("Voice capture interrupted. Please tap the microphone again or type below.");
        }
      };
      rec.onend = () => {
        recognitionRef.current = null;
        setVoiceState((prev) => (prev === "listening" ? "waiting" : prev));
      };

      recognitionRef.current = rec;
      try {
        rec.start();
      } catch {
        setVoiceState("waiting");
        setSpeechError("Could not start microphone. Please try again or type below.");
      }
    },
    [isMuted, sttSupported, language, stopSpeaking, stopListening]
  );

  const toggleMute = useCallback(() => {
    setIsMuted((prev) => {
      if (!prev) stopListening();
      return !prev;
    });
  }, [stopListening]);

  return {
    voiceState,
    setVoiceState,
    isMuted,
    toggleMute,
    speechSupported,
    sttSupported,
    lastSpokenText,
    speechError,
    setSpeechError,
    speak,
    stopSpeaking,
    repeatLast,
    startListening,
    stopListening,
  };
}
