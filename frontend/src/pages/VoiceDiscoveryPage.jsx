import React, { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  Edit3,
  Loader2,
  Mic,
  MicOff,
  Play,
  RotateCcw,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { api } from "../services/api";

export default function VoiceDiscoveryPage() {
  const { language, setLanguage, t, profile, setProfile, setEligibility, ensureSession } = useApp();
  const location = useLocation();
  const navigate = useNavigate();

  const {
    voiceState,
    setVoiceState,
    isMuted,
    toggleMute,
    speechError,
    speak,
    stopSpeaking,
    repeatLast,
    startListening,
  } = useSpeech(language);

  const [started, setStarted] = useState(false);
  const [sessionKey, setSessionKey] = useState("");
  const [messages, setMessages] = useState([]);
  const [currentPrompt, setCurrentPrompt] = useState("");
  const [inputText, setInputText] = useState("");
  const [awaitingConfirmation, setAwaitingConfirmation] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [redirecting, setRedirecting] = useState(false);
  const [sampleCases, setSampleCases] = useState([]);
  const [editForm, setEditForm] = useState({});

  const autoStartedRef = useRef(false);
  const chatEndRef = useRef(null);

  useEffect(() => {
    api.listSampleCases().then((res) => setSampleCases(res.cases || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (profile) {
      setEditForm({
        full_name: profile.full_name || "",
        age: profile.age ?? "",
        occupation: profile.occupation || "",
        gender: profile.gender || "",
        disability_status: profile.disability_status || "",
        disability_percentage: profile.disability_percentage ?? "",
        annual_family_income: profile.annual_family_income ?? "",
        pin_code: profile.pin_code || "",
        address: profile.address || "",
        state: profile.state || "",
        district: profile.district || "",
        residence_type: profile.residence_type || "",
        ration_card_type: profile.ration_card_type || "",
      });
    }
  }, [profile]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleStartRegistration = async (overrideLang = language) => {
    await ensureSession(overrideLang);
    setStarted(true);
    setVoiceState("processing");
    try {
      const res = await api.startVoiceRegistration(overrideLang, sessionKey || undefined);
      setSessionKey(res.session_key);
      if (res.profile) setProfile(res.profile);
      const q = res.first_question;
      setCurrentPrompt(q);
      setMessages([{ sender: "assistant", text: q, language: res.language }]);
      setAwaitingConfirmation(false);
      // CRITICAL FIRST-QUESTION AUDIO FIX: display AND speak cleanly!
      await speak(q, res.language);
    } catch (err) {
      setVoiceState("waiting");
    }
  };

  useEffect(() => {
    if (location.state?.autoStartVoice && !autoStartedRef.current) {
      autoStartedRef.current = true;
      handleStartRegistration(language);
    }
  }, [location.state]);

  const handleSendAnswer = async (textToSend) => {
    const clean = (textToSend || inputText).trim();
    if (!clean) return;
    setInputText("");
    stopSpeaking();

    setMessages((prev) => [...prev, { sender: "user", text: clean, language }]);
    setVoiceState("processing");

    try {
      const res = await api.sendChat({
        session_key: sessionKey || undefined,
        message: clean,
        language,
        mode: "registration",
      });
      setSessionKey(res.session_key);
      if (res.language && res.language !== language) {
        setLanguage(res.language);
      }
      if (res.profile) setProfile(res.profile);

      const reply = res.reply;
      setCurrentPrompt(reply);
      setMessages((prev) => [...prev, { sender: "assistant", text: reply, language: res.language }]);
      setAwaitingConfirmation(Boolean(res.awaiting_confirmation));

      if (res.intent === "profile_confirmed") {
        await speak(reply, res.language);
        await handleConfirmAndRedirect();
        return;
      }

      await speak(reply, res.language);
    } catch (err) {
      setVoiceState("waiting");
    }
  };

  const handleConfirmAndRedirect = async () => {
    setRedirecting(true);
    try {
      const res = await api.confirmProfile(editMode ? editForm : {});
      if (res.profile) setProfile(res.profile);
      if (res.eligibility) setEligibility(res.eligibility);
      setTimeout(() => {
        navigate("/results");
      }, 900);
    } catch {
      setRedirecting(false);
    }
  };

  const handleRepeatDetails = async () => {
    try {
      const res = await api.getReadback(language);
      setCurrentPrompt(res.readback_text);
      setMessages((prev) => [...prev, { sender: "assistant", text: res.readback_text, language: res.language }]);
      await speak(res.readback_text, res.language);
    } catch {
      // ignore
    }
  };

  const handleSaveEdits = async (e) => {
    e.preventDefault();
    const payload = {
      ...editForm,
      age: editForm.age === "" ? null : Number(editForm.age),
      annual_family_income: editForm.annual_family_income === "" ? null : Number(editForm.annual_family_income),
      disability_percentage: editForm.disability_percentage === "" ? null : Number(editForm.disability_percentage),
    };
    const res = await api.updateProfile(payload);
    if (res.profile) setProfile(res.profile);
    setEditMode(false);
    setAwaitingConfirmation(true);
    await handleRepeatDetails();
  };

  const handleLoadSample = async (caseId) => {
    await ensureSession(language);
    const res = await api.loadSampleCase(caseId);
    if (res.profile) {
      setProfile(res.profile);
      if (res.profile.selected_language) setLanguage(res.profile.selected_language);
    }
    setStarted(true);
    setAwaitingConfirmation(true);
    const readback = await api.getReadback(res.profile?.selected_language || language);
    setCurrentPrompt(readback.readback_text);
    setMessages([{ sender: "assistant", text: readback.readback_text, language: readback.language }]);
    await speak(readback.readback_text, readback.language);
  };

  if (redirecting) {
    return (
      <div className="flex min-h-[70vh] flex-col items-center justify-center px-4 text-center">
        <div className="rounded-3xl bg-white p-10 shadow-xl border border-slate-200 max-w-md w-full">
          <Loader2 className="mx-auto h-14 w-14 animate-spin text-secondary-700" />
          <h2 className="mt-5 text-2xl font-extrabold text-primary-900">{t.voice.findingMessage}</h2>
          <p className="mt-2 text-sm text-slate-600">
            {language === "kn"
              ? "30 ದೃಢೀಕೃತ ಕೇಂದ್ರ ಮತ್ತು ಕರ್ನಾಟಕ ಯೋಜನೆಗಳನ್ನು ಪರಿಶೀಲಿಸಲಾಗುತ್ತಿದೆ..."
              : "Checking 30 verified Central & Karnataka schemes against your confirmed profile..."}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Voice & Conversational Flow */}
        <div className="lg:col-span-7 space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
              <div>
                <h1 className="text-2xl font-extrabold text-primary-900">{t.nav.discover}</h1>
                <p className="text-xs text-slate-500">
                  {language === "kn"
                    ? "ಲಾಗಿನ್ ಅಗತ್ಯವಿಲ್ಲ • ಧ್ವನಿ ಅಥವಾ ಟೈಪ್ ಮೂಲಕ ಉತ್ತರಿಸಿ"
                    : "No login required • Answer by voice or typing"}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
                    voiceState === "listening"
                      ? "bg-red-100 text-red-700"
                      : voiceState === "speaking"
                      ? "bg-secondary-100 text-secondary-800"
                      : voiceState === "processing"
                      ? "bg-amber-100 text-amber-800"
                      : "bg-slate-100 text-slate-700"
                  }`}
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {t.voice.states[voiceState] || t.voice.states.waiting}
                </span>
              </div>
            </div>

            {!started ? (
              <div className="py-8 text-center">
                <p className="mx-auto max-w-md text-sm text-slate-600">
                  {language === "kn"
                    ? "ಪ್ರಾರಂಭಿಸಲು ಕೆಳಗಿನ ಬಟನ್ ಒತ್ತಿ. ಸಹಾಯಕರು ತಮ್ಮನ್ನು ಪರಿಚಯಿಸಿಕೊಂಡು ನಿಮ್ಮ ಹೆಸರನ್ನು ಕೇಳುತ್ತಾರೆ."
                    : "Tap Start below. SchemeSaathi will greet you aloud, ask for your name first, and guide you step by step."}
                </p>
                <button
                  type="button"
                  onClick={() => handleStartRegistration(language)}
                  className="mt-5 inline-flex items-center gap-3 rounded-2xl bg-secondary-700 px-8 py-4 text-lg font-extrabold text-white shadow-lg hover:bg-secondary-800"
                >
                  <Play className="h-6 w-6" />
                  {t.voice.startBtn}
                </button>
              </div>
            ) : (
              <>
                {/* Prominent Current Spoken Question Banner */}
                {currentPrompt && (
                  <div className="mt-4 rounded-2xl border-2 border-primary-200 bg-primary-50 p-4">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold uppercase tracking-wider text-primary-700">
                        SchemeSaathi
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        <button
                          type="button"
                          onClick={repeatLast}
                          className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-bold text-primary-800 border border-primary-200 hover:bg-primary-100"
                        >
                          <RotateCcw className="h-3.5 w-3.5" />
                          {t.voice.repeatQuestion}
                        </button>
                        <button
                          type="button"
                          onClick={stopSpeaking}
                          className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-bold text-slate-700 border border-slate-200 hover:bg-slate-100"
                        >
                          <VolumeX className="h-3.5 w-3.5" />
                          {t.voice.stopSpeaking}
                        </button>
                      </div>
                    </div>
                    <p className="mt-2 text-base font-semibold text-primary-950">{currentPrompt}</p>
                  </div>
                )}

                {/* Conversation Transcript */}
                <div className="mt-4 max-h-72 space-y-2.5 overflow-y-auto rounded-xl bg-slate-50 p-3 border">
                  {messages.map((m, idx) => (
                    <div key={idx} className={`flex ${m.sender === "user" ? "justify-end" : "justify-start"}`}>
                      <div
                        className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm ${
                          m.sender === "user"
                            ? "bg-primary-700 text-white"
                            : "bg-white text-slate-800 border border-slate-200 shadow-sm"
                        }`}
                      >
                        {m.text}
                      </div>
                    </div>
                  ))}
                  <div ref={chatEndRef} />
                </div>

                {speechError && (
                  <div className="mt-3 rounded-xl bg-amber-50 p-2.5 text-xs text-amber-900 border border-amber-200">
                    {speechError}
                  </div>
                )}

                {/* Voice + Manual Controls */}
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => startListening((txt) => handleSendAnswer(txt), language)}
                    className={`flex items-center gap-2 rounded-xl px-5 py-3 text-sm font-extrabold text-white shadow ${
                      voiceState === "listening"
                        ? "bg-red-600 animate-pulse"
                        : "bg-secondary-700 hover:bg-secondary-800"
                    }`}
                  >
                    <Mic className="h-5 w-5" />
                    {voiceState === "listening"
                      ? t.voice.states.listening
                      : language === "kn"
                      ? "ಮಾತನಾಡಿ"
                      : "Tap & Speak"}
                  </button>

                  <button
                    type="button"
                    onClick={toggleMute}
                    className="flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-3 text-xs font-bold text-slate-700 hover:bg-slate-50"
                  >
                    {isMuted ? <MicOff className="h-4 w-4 text-red-600" /> : <Volume2 className="h-4 w-4 text-primary-700" />}
                    {isMuted ? t.voice.unmuteMic : t.voice.muteMic}
                  </button>
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSendAnswer();
                  }}
                  className="mt-3 flex gap-2"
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
              </>
            )}
          </div>

          {/* Fictional Demo Sample Cases (Section 30) */}
          {sampleCases.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {language === "kn" ? "ಮಾದರಿ ಪ್ರೊಫೈಲ್ ಪರೀಕ್ಷೆ (Demo Data)" : "Quick Fictional Demo Profiles (Section 30)"}
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {sampleCases.map((c) => (
                  <button
                    key={c.case_id}
                    type="button"
                    onClick={() => handleLoadSample(c.case_id)}
                    className="rounded-lg border border-primary-200 bg-primary-50 px-3 py-1.5 text-xs font-semibold text-primary-800 hover:bg-primary-100"
                  >
                    {language === "kn" ? c.title_kn : c.title_en}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right: Auto-Filled Smart Citizen Profile & Confirmation */}
        <div className="lg:col-span-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h2 className="text-lg font-extrabold text-primary-900">{t.voice.confirmTitle}</h2>
                <div className="text-xs text-slate-500">
                  Completion: <strong>{profile?.completion_percentage || 0}%</strong>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setEditMode(!editMode)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                <Edit3 className="h-3.5 w-3.5" />
                {t.voice.editBtn}
              </button>
            </div>

            {editMode ? (
              <form onSubmit={handleSaveEdits} className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div className="col-span-2">
                  <label className="text-xs font-semibold text-slate-600">Full Name</label>
                  <input
                    value={editForm.full_name || ""}
                    onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Age</label>
                  <input
                    type="number"
                    value={editForm.age ?? ""}
                    onChange={(e) => setEditForm({ ...editForm, age: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Gender</label>
                  <select
                    value={editForm.gender || ""}
                    onChange={(e) => setEditForm({ ...editForm, gender: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  >
                    <option value="">Select</option>
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Transgender">Transgender</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Occupation</label>
                  <input
                    value={editForm.occupation || ""}
                    onChange={(e) => setEditForm({ ...editForm, occupation: e.target.value })}
                    placeholder="Farmer / Student / Artisan..."
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Annual Family Income (₹)</label>
                  <input
                    type="number"
                    value={editForm.annual_family_income ?? ""}
                    onChange={(e) => setEditForm({ ...editForm, annual_family_income: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">State</label>
                  <input
                    value={editForm.state || ""}
                    onChange={(e) => setEditForm({ ...editForm, state: e.target.value })}
                    placeholder="Karnataka"
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">District</label>
                  <input
                    value={editForm.district || ""}
                    onChange={(e) => setEditForm({ ...editForm, district: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">PIN Code</label>
                  <input
                    value={editForm.pin_code || ""}
                    onChange={(e) => setEditForm({ ...editForm, pin_code: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Area</label>
                  <select
                    value={editForm.residence_type || ""}
                    onChange={(e) => setEditForm({ ...editForm, residence_type: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  >
                    <option value="">Select</option>
                    <option value="Rural">Rural</option>
                    <option value="Urban">Urban</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Ration Card</label>
                  <select
                    value={editForm.ration_card_type || ""}
                    onChange={(e) => setEditForm({ ...editForm, ration_card_type: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  >
                    <option value="">Select</option>
                    <option value="BPL">BPL</option>
                    <option value="AAY">AAY</option>
                    <option value="APL">APL</option>
                    <option value="None">None</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Disability</label>
                  <select
                    value={editForm.disability_status || ""}
                    onChange={(e) => setEditForm({ ...editForm, disability_status: e.target.value })}
                    className="mt-0.5 w-full rounded-lg border px-3 py-2"
                  >
                    <option value="">Select</option>
                    <option value="None">None</option>
                    <option value="Yes">Yes</option>
                    <option value="Prefer not to disclose">Prefer not to disclose</option>
                  </select>
                </div>
                <div className="col-span-2 flex gap-2 pt-2">
                  <button
                    type="submit"
                    className="flex-1 rounded-xl bg-primary-700 py-2.5 font-bold text-white"
                  >
                    Save & Read Back
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditMode(false)}
                    className="rounded-xl border px-4 py-2.5 font-semibold"
                  >
                    {t.common.cancel}
                  </button>
                </div>
              </form>
            ) : (
              <div className="mt-4 space-y-2 text-sm">
                {[
                  ["Full Name", profile?.full_name],
                  ["Age", profile?.age],
                  ["Occupation", profile?.occupation],
                  ["Gender", profile?.gender],
                  ["State / District", [profile?.district, profile?.state].filter(Boolean).join(", ")],
                  ["Area", profile?.residence_type],
                  ["PIN Code", profile?.pin_code],
                  ["Address", profile?.address],
                  ["Annual Family Income", profile?.annual_family_income != null ? `₹${Number(profile.annual_family_income).toLocaleString("en-IN")}` : null],
                  ["Ration Card", profile?.ration_card_type],
                  ["Disability Status", profile?.disability_status],
                ].map(([label, value]) => (
                  <div key={label} className="flex justify-between rounded-lg bg-slate-50 px-3 py-2 border border-slate-100">
                    <span className="text-slate-500">{label}</span>
                    <span className="font-semibold text-slate-900">{value || "—"}</span>
                  </div>
                ))}

                <div className="pt-3 space-y-2">
                  <button
                    type="button"
                    onClick={handleRepeatDetails}
                    className="flex w-full items-center justify-center gap-2 rounded-xl border border-primary-300 bg-primary-50 py-2.5 text-sm font-bold text-primary-800 hover:bg-primary-100"
                  >
                    <Volume2 className="h-4 w-4" />
                    {t.voice.repeatDetailsBtn}
                  </button>

                  <button
                    type="button"
                    onClick={handleConfirmAndRedirect}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-secondary-700 py-3.5 text-base font-extrabold text-white shadow-md hover:bg-secondary-800"
                  >
                    <CheckCircle2 className="h-5 w-5" />
                    {t.voice.confirmBtn}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
