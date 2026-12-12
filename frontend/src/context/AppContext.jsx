import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import { TRANSLATIONS } from "../translations/translations";

const AppContext = createContext(null);

function detectBrowserLanguage() {
  const saved = sessionStorage.getItem("ss_language");
  if (saved === "en" || saved === "kn") return { lang: saved, auto: false };
  const navLang = (navigator.language || navigator.userLanguage || "en").toLowerCase();
  if (navLang.startsWith("kn")) return { lang: "kn", auto: true };
  return { lang: "en", auto: true };
}

export function AppProvider({ children }) {
  const initial = detectBrowserLanguage();
  const [language, setLanguageState] = useState(initial.lang);
  const [wasAutoDetected, setWasAutoDetected] = useState(initial.auto);
  const [profile, setProfile] = useState(null);
  const [sessionType, setSessionType] = useState(() =>
    localStorage.getItem("ss_citizen_token") ? "citizen" : "guest"
  );
  const [mobileMasked, setMobileMasked] = useState(() => localStorage.getItem("ss_mobile_masked") || "");
  const [eligibility, setEligibility] = useState(null);
  const [otpModalOpen, setOtpModalOpen] = useState(false);
  const [ready, setReady] = useState(false);

  const t = TRANSLATIONS[language] || TRANSLATIONS.en;

  const setLanguage = useCallback((newLang) => {
    if (newLang !== "en" && newLang !== "kn") return;
    setLanguageState(newLang);
    setWasAutoDetected(false);
    sessionStorage.setItem("ss_language", newLang);
    if (localStorage.getItem("ss_citizen_token") || sessionStorage.getItem("ss_guest_token")) {
      api.updateProfile({ selected_language: newLang }).then((res) => {
        if (res.profile) setProfile(res.profile);
      }).catch(() => {});
    }
  }, []);

  const ensureSession = useCallback(async (preferredLang = language) => {
    const existingToken =
      localStorage.getItem("ss_citizen_token") || sessionStorage.getItem("ss_guest_token");
    if (existingToken) {
      try {
        const res = await api.getProfile();
        setProfile(res.profile);
        setSessionType(res.profile?.is_authenticated ? "citizen" : "guest");
        return res.profile;
      } catch {
        sessionStorage.removeItem("ss_guest_token");
        localStorage.removeItem("ss_citizen_token");
      }
    }
    const guestRes = await api.createGuestSession(preferredLang);
    sessionStorage.setItem("ss_guest_token", guestRes.token);
    setSessionType("guest");
    setProfile(guestRes.profile);
    return guestRes.profile;
  }, [language]);

  useEffect(() => {
    ensureSession(initial.lang).finally(() => setReady(true));
  }, []);

  const completeOtpLogin = useCallback((authResponse) => {
    localStorage.setItem("ss_citizen_token", authResponse.token);
    localStorage.setItem("ss_mobile_masked", authResponse.mobile_masked || "");
    setSessionType("citizen");
    setMobileMasked(authResponse.mobile_masked || "");
    if (authResponse.profile) {
      setProfile(authResponse.profile);
      if (authResponse.profile.selected_language) {
        setLanguageState(authResponse.profile.selected_language);
      }
    }
    setOtpModalOpen(false);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    localStorage.removeItem("ss_citizen_token");
    localStorage.removeItem("ss_mobile_masked");
    sessionStorage.removeItem("ss_guest_token");
    setMobileMasked("");
    setEligibility(null);
    await ensureSession(language);
  }, [ensureSession, language]);

  const deleteAccount = useCallback(async () => {
    await api.deleteAccount();
    localStorage.removeItem("ss_citizen_token");
    localStorage.removeItem("ss_mobile_masked");
    sessionStorage.removeItem("ss_guest_token");
    setMobileMasked("");
    setEligibility(null);
    await ensureSession(language);
  }, [ensureSession, language]);

  return (
    <AppContext.Provider
      value={{
        language,
        setLanguage,
        wasAutoDetected,
        t,
        profile,
        setProfile,
        sessionType,
        mobileMasked,
        eligibility,
        setEligibility,
        otpModalOpen,
        setOtpModalOpen,
        ensureSession,
        completeOtpLogin,
        logout,
        deleteAccount,
        ready,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
